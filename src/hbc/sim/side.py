"""Side runs that are not the main write test.

Both functions return simulations. STDP here is a short clamped pairing, not a
clinical stimulation protocol. The three-stage network is not the Blue Brain CA1 model.
"""

from __future__ import annotations

import numpy as np

from hbc.sim.network import CA3Sim, cosine, make_patterns


def _lif_namespace():
    from brian2 import ms, mV, nS, pF

    capacitance = 200 * pF
    leak = 10 * nS
    return {
        "g_leak": leak,
        "E_leak": -65 * mV,
        "C": capacitance,
        "tau_e": 5 * ms,
        "tau_i": 10 * ms,
        "v_thresh": -50 * mV,
        "v_reset": -65 * mV,
    }, """
    dv/dt = (g_leak*(E_leak - v) + I_e - I_i + I_ext) / C : volt (unless refractory)
    dI_e/dt = -I_e / tau_e : amp
    dI_i/dt = -I_i / tau_i : amp
    I_ext : amp
    """


def run_stdp(n: int = 1000, rng_seed: int = 0, clamp_ms: float = 200.0) -> dict:
    """Clamp one pattern and let spike-timing plasticity change excitatory weights.

    Pre-before-post increases the weight. The comparison is the mean weight on
    synapses inside the clamped pattern versus synapses outside it.
    """
    from brian2 import NeuronGroup, SpikeMonitor, Synapses, ms, nA, seed, start_scope

    seed(int(rng_seed))
    start_scope()
    namespace, eqs = _lif_namespace()
    n_exc = int(round(0.8 * n))
    neurons = NeuronGroup(
        n,
        eqs,
        threshold="v > v_thresh",
        reset="v = v_reset",
        refractory=3 * ms,
        method="euler",
        namespace=namespace,
    )
    neurons.v = namespace["E_leak"]
    exc = neurons[:n_exc]
    rng = np.random.default_rng(rng_seed)
    pattern = make_patterns(n_exc, 1, 0.15, rng)[0]
    synapses = Synapses(
        exc,
        exc,
        """
        w : amp
        dapre/dt = -apre / (20*ms) : amp (event-driven)
        dapost/dt = -apost / (20*ms) : amp (event-driven)
        """,
        on_pre="""
        I_e_post += w
        apre += 0.004*nA
        w = clip(w + apost, 0*nA, 0.05*nA)
        """,
        on_post="""
        apost += -0.0025*nA
        w = clip(w + apre, 0*nA, 0.05*nA)
        """,
        namespace={"nA": nA, "ms": ms},
    )
    synapses.connect(p=0.1)
    synapses.w = 0.002 * nA
    member = np.zeros(n_exc, dtype=bool)
    member[pattern] = True
    inside = member[np.asarray(synapses.i)] & member[np.asarray(synapses.j)]
    before = np.asarray(synapses.w / nA, dtype=float)
    neurons.I_ext = 0 * nA
    neurons.I_ext[pattern] = 0.35 * nA
    monitor = SpikeMonitor(neurons)
    from brian2 import Network

    net = Network(neurons, synapses, monitor)
    net.run(clamp_ms * ms)
    after = np.asarray(synapses.w / nA, dtype=float)
    return {
        "n_neurons": n,
        "n_synapses": int(len(synapses)),
        "pattern_size": int(len(pattern)),
        "clamp_ms": clamp_ms,
        "inside_before_nA": float(before[inside].mean()) if inside.any() else None,
        "inside_after_nA": float(after[inside].mean()) if inside.any() else None,
        "outside_before_nA": float(before[~inside].mean()) if (~inside).any() else None,
        "outside_after_nA": float(after[~inside].mean()) if (~inside).any() else None,
        "inside_delta_nA": float((after - before)[inside].mean()) if inside.any() else None,
        "outside_delta_nA": float((after - before)[~inside].mean()) if (~inside).any() else None,
        "spikes": int(len(monitor.t)),
        "source": "simulation",
    }


def run_trisynaptic(seed: int = 1) -> dict:
    """1,000-neuron dentate, CA3, and CA1 stack.

    Counts are 100 dentate, 800 CA3 (including inhibition), and 100 CA1.
    A partial dentate cue is the only injected current. CA3 and CA1 are scored
    after that current ends.
    """
    from brian2 import Network, NeuronGroup, SpikeMonitor, Synapses, ms, nA

    ca3 = CA3Sim(
        n=800,
        seed=seed,
        p_ee=0.1,
        depol_mV=28,
        bg_rate_hz=15,
        pattern_frac=0.12,
    )
    ca3.store_patterns(2, seed=seed)
    namespace, eqs = _lif_namespace()
    n_dg = 100
    n_ca1 = 100
    dg = NeuronGroup(
        n_dg,
        eqs,
        threshold="v > v_thresh",
        reset="v = v_reset",
        refractory=3 * ms,
        method="euler",
        namespace=namespace,
    )
    ca1 = NeuronGroup(
        n_ca1,
        eqs,
        threshold="v > v_thresh",
        reset="v = v_reset",
        refractory=3 * ms,
        method="euler",
        namespace=namespace,
    )
    dg.v = namespace["E_leak"]
    ca1.v = namespace["E_leak"]
    mossy = Synapses(dg, ca3.exc, "w : amp", on_pre="I_e += w")
    schaffer = Synapses(ca3.exc, ca1, "w : amp", on_pre="I_e += w")
    rng = np.random.default_rng(seed + 3)
    dg_patterns = [np.arange(0, 30), np.arange(30, 60)]
    ca1_patterns = [np.arange(0, 30), np.arange(30, 60)]
    mossy_i = []
    mossy_j = []
    schaffer_i = []
    schaffer_j = []
    for dg_members, ca3_members, ca1_members in zip(dg_patterns, ca3.patterns, ca1_patterns):
        for cell in dg_members:
            targets = rng.choice(ca3_members, size=min(6, len(ca3_members)), replace=False)
            mossy_i.extend([int(cell)] * len(targets))
            mossy_j.extend(int(item) for item in targets)
        for cell in ca3_members:
            targets = rng.choice(ca1_members, size=3, replace=False)
            schaffer_i.extend([int(cell)] * len(targets))
            schaffer_j.extend(int(item) for item in targets)
    mossy.connect(i=mossy_i, j=mossy_j)
    schaffer.connect(i=schaffer_i, j=schaffer_j)
    mossy.w = 0.22 * nA
    schaffer.w = 0.1 * nA
    dg_mon = SpikeMonitor(dg)
    ca1_mon = SpikeMonitor(ca1)
    ca3.net.add(dg, ca1, mossy, schaffer, dg_mon, ca1_mon)
    ca3.net.store("base")

    def rates_from(monitor, n_cells: int, t0_ms: float, t1_ms: float) -> np.ndarray:
        times = np.asarray(monitor.t / ms, dtype=float)
        ids = np.asarray(monitor.i, dtype=int)
        keep = (times >= t0_ms) & (times < t1_ms)
        counts = np.bincount(ids[keep], minlength=n_cells).astype(float)
        return counts / max((t1_ms - t0_ms) / 1000.0, 1e-6)

    scores = []
    for index, dg_members in enumerate(dg_patterns):
        ca3.reset()
        cue = dg_members[: max(1, int(round(0.7 * len(dg_members))))]
        current = np.zeros(n_dg)
        current[cue] = 0.8
        dg.I_ext = current * nA
        ca3.run_ms(80)
        dg.I_ext = 0 * nA
        ca3.run_ms(200)
        t1 = ca3.time_ms
        t0 = t1 - 100
        ca3_rates = ca3.rates_hz(t0, t1)
        ca1_rates = rates_from(ca1_mon, n_ca1, t0, t1)
        scores.append(
            {
                "cue": index,
                "ca3_overlap": cosine(ca3_rates, ca3.patterns[index], ca3.n_exc),
                "ca3_other": cosine(ca3_rates, ca3.patterns[1 - index], ca3.n_exc),
                "ca1_overlap": cosine(ca1_rates, ca1_patterns[index], n_ca1),
                "ca1_other": cosine(ca1_rates, ca1_patterns[1 - index], n_ca1),
                "ca3_pattern_hz": float(ca3_rates[ca3.patterns[index]].mean()),
                "ca1_pattern_hz": float(ca1_rates[ca1_patterns[index]].mean()),
            }
        )
    return {
        "n_dg": n_dg,
        "n_ca3": ca3.n,
        "n_ca1": n_ca1,
        "n_total": n_dg + ca3.n + n_ca1,
        "mossy_synapses": int(len(mossy)),
        "schaffer_synapses": int(len(schaffer)),
        "cues": scores,
        "source": "simulation",
    }
