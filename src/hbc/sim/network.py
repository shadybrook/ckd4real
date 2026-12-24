"""Leaky integrate-and-fire CA3 circuit with Hebbian attractor patterns.

Currents are model nanoamperes inside Brian2. They are not clinical
stimulation parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from hbc.limits import source_banner


def cosine(rates: np.ndarray, members: np.ndarray, n_exc: int) -> float:
    mask = np.zeros(n_exc, dtype=float)
    mask[np.asarray(members, dtype=int)] = 1.0
    denom = np.linalg.norm(rates[:n_exc]) * np.linalg.norm(mask)
    if denom <= 0:
        return 0.0
    return float(np.dot(rates[:n_exc], mask) / denom)


def make_patterns(n_exc: int, n_patterns: int, frac: float, rng: np.random.Generator) -> list[np.ndarray]:
    size = max(4, int(round(frac * n_exc)))
    size = min(size, n_exc // 2)
    patterns = []
    for _ in range(n_patterns):
        patterns.append(np.sort(rng.choice(n_exc, size=size, replace=False)))
    return patterns


@dataclass
class RecallScore:
    overlaps: dict
    rates_hz: np.ndarray
    source: str = "simulation"
    note: str = field(default_factory=lambda: source_banner("simulation"))


class CA3Sim:
    def __init__(
        self,
        n: int = 1000,
        seed: int = 0,
        p_ee: float = 0.1,
        p_ei: float = 0.1,
        p_ie: float = 0.1,
        p_ii: float = 0.1,
        pattern_frac: float = 0.2,
        depol_mV: float = 30.0,
        assumed_rate_hz: float = 30.0,
        inhib_scale: float = 1.0,
        bg_rate_hz: float = 80.0,
        dt_ms: float = 0.5,
        record_spikes: bool = True,
        use_background: bool = True,
    ):
        self.n = int(n)
        self.n_exc = int(round(0.8 * n))
        self.n_inh = self.n - self.n_exc
        self.seed = int(seed)
        self.pattern_frac = float(pattern_frac)
        self.record_spikes = record_spikes
        self.params = {
            "p_ee": p_ee,
            "p_ei": p_ei,
            "p_ie": p_ie,
            "p_ii": p_ii,
            "depol_mV": depol_mV,
            "assumed_rate_hz": assumed_rate_hz,
            "inhib_scale": inhib_scale,
            "bg_rate_hz": bg_rate_hz,
            "dt_ms": dt_ms,
            "use_background": use_background,
        }
        self.patterns: list[np.ndarray] = []
        self.last_window_ms = (0.0, 0.0)
        self._build()

    def _build(self) -> None:
        from brian2 import (
            Hz,
            Network,
            NeuronGroup,
            PoissonGroup,
            SpikeMonitor,
            Synapses,
            defaultclock,
            ms,
            mV,
            nA,
            nS,
            pF,
            prefs,
            seed,
            start_scope,
        )

        prefs.codegen.target = "cython"
        seed(self.seed)
        start_scope()
        defaultclock.dt = self.params["dt_ms"] * ms
        capacitance = 200 * pF
        leak = 10 * nS
        e_leak = -65 * mV
        v_thresh = -50 * mV
        v_reset = -65 * mV
        tau_e = 5 * ms
        tau_i = 10 * ms
        eqs = """
        dv/dt = (g_leak*(E_leak - v) + I_e - I_i + I_ext) / C : volt (unless refractory)
        dI_e/dt = -I_e / tau_e : amp
        dI_i/dt = -I_i / tau_i : amp
        I_ext : amp
        spike_count : integer
        """
        namespace = {
            "g_leak": leak,
            "E_leak": e_leak,
            "C": capacitance,
            "tau_e": tau_e,
            "tau_i": tau_i,
        }
        neurons = NeuronGroup(
            self.n,
            eqs,
            threshold="v > v_thresh",
            reset="v = v_reset; spike_count += 1",
            refractory=3 * ms,
            method="euler",
            namespace={**namespace, "v_thresh": v_thresh, "v_reset": v_reset},
        )
        neurons.v = e_leak
        exc = neurons[: self.n_exc]
        inh = neurons[self.n_exc :]
        ee = Synapses(exc, exc, "w : amp", on_pre="I_e += w")
        ei = Synapses(exc, inh, "w : amp", on_pre="I_e += w")
        ie = Synapses(inh, exc, "w : amp", on_pre="I_i += w")
        ii = Synapses(inh, inh, "w : amp", on_pre="I_i += w")
        ee.connect(p=self.params["p_ee"])
        ei.connect(p=self.params["p_ei"])
        ie.connect(p=self.params["p_ie"])
        ii.connect(p=self.params["p_ii"])
        pattern_size = max(4, int(round(self.pattern_frac * self.n_exc)))
        n_pot = max(4.0, (pattern_size - 1) * self.params["p_ee"])
        # A 400-neuron sweep sustained a cued pattern near 140 Hz and left other
        # neurons near 0 Hz when each pattern cell had about 19 potentiated
        # inputs of 80 pA. Keep that product, then let depol_mV and inhib_scale
        # move it for the fit.
        product_nA = 1.52 * (self.params["depol_mV"] / 35.0)
        w_pot = product_nA / n_pot
        w_base = w_pot * 0.02
        n_i_inputs = max(1.0, self.n_inh * self.params["p_ie"])
        inhib_current_nA = 0.15 * self.params["inhib_scale"]
        w_ie = inhib_current_nA / (n_i_inputs * 40.0 * 0.01)
        w_ei = w_pot * 0.5
        w_ii = w_ie
        ee.w = w_base * nA
        ei.w = w_ei * nA
        ie.w = w_ie * nA
        ii.w = w_ii * nA
        objects = [neurons, ee, ei, ie, ii]
        if self.params["use_background"] and self.params["bg_rate_hz"] > 0:
            background = PoissonGroup(self.n, rates=self.params["bg_rate_hz"] * Hz)
            # ~40 pA mean drive, under the 150 pA rheobase (10 nS * 15 mV).
            w_ext = (0.04 / (self.params["bg_rate_hz"] * 0.005)) * nA
            external = Synapses(background, neurons, on_pre="I_e += w_ext", namespace={"w_ext": w_ext})
            external.connect(j="i")
            objects.extend([background, external])
        monitor = SpikeMonitor(neurons) if self.record_spikes else None
        if monitor is not None:
            objects.append(monitor)
        net = Network(objects)
        self.neurons = neurons
        self.exc = exc
        self.ee = ee
        self.ei = ei
        self.ie = ie
        self.ii = ii
        self.net = net
        self.monitor = monitor
        self.w_pot_nA = float(w_pot)
        self.w_base_nA = float(w_base)
        self.n_synapses = int(len(ee) + len(ei) + len(ie) + len(ii))
        self._units = {"nA": nA, "ms": ms}

    def store_patterns(self, n_patterns: int = 3, seed: int | None = None) -> list[np.ndarray]:
        rng = np.random.default_rng(self.seed if seed is None else seed)
        self.patterns = make_patterns(self.n_exc, n_patterns, self.pattern_frac, rng)
        self.imprint(self.patterns)
        self.net.store("base")
        return self.patterns

    def set_background_weights(self, w_ei_nA: float, w_ie_nA: float, w_ii_nA: float | None = None) -> None:
        nA = self._units["nA"]
        self.ei.w = w_ei_nA * nA
        self.ie.w = w_ie_nA * nA
        self.ii.w = (w_ie_nA if w_ii_nA is None else w_ii_nA) * nA

    def imprint(self, patterns: list[np.ndarray]) -> None:
        nA = self._units["nA"]
        weights = np.full(len(self.ee), self.w_base_nA)
        sources = np.asarray(self.ee.i)
        targets = np.asarray(self.ee.j)
        member = np.zeros(self.n_exc, dtype=bool)
        for pattern in patterns:
            member[:] = False
            member[np.asarray(pattern, dtype=int)] = True
            both = member[sources] & member[targets]
            weights[both] = np.maximum(weights[both], self.w_pot_nA)
        self.ee.w = weights * nA

    def reset(self) -> None:
        self.net.restore("base")

    def set_current_nA(self, current: np.ndarray) -> None:
        nA = self._units["nA"]
        values = np.zeros(self.n)
        values[: len(current)] = current
        self.neurons.I_ext = values * nA

    def run_ms(self, duration_ms: float) -> None:
        self.net.run(duration_ms * self._units["ms"])

    @property
    def time_ms(self) -> float:
        return float(self.net.t / self._units["ms"])

    def spikes_in(self, t0_ms: float, t1_ms: float) -> tuple[np.ndarray, np.ndarray]:
        if self.monitor is None:
            raise RuntimeError("this network was built without a spike monitor")
        times = np.asarray(self.monitor.t / self._units["ms"], dtype=float)
        neurons = np.asarray(self.monitor.i, dtype=int)
        mask = (times >= t0_ms) & (times < t1_ms)
        return times[mask], neurons[mask]

    def rates_hz(self, t0_ms: float, t1_ms: float) -> np.ndarray:
        duration_s = max((t1_ms - t0_ms) / 1000.0, 1e-6)
        if self.monitor is None:
            counts = np.asarray(self.neurons.spike_count, dtype=float)
            return counts / duration_s
        _, neurons = self.spikes_in(t0_ms, t1_ms)
        counts = np.bincount(neurons, minlength=self.n).astype(float)
        return counts / duration_s

    def recall(
        self,
        pattern: np.ndarray,
        cue_fraction: float = 0.5,
        cue_nA: float = 0.5,
        cue_ms: float = 80.0,
        settle_ms: float = 220.0,
        measure_ms: float = 120.0,
    ) -> RecallScore:
        self.reset()
        n_cue = max(1, int(round(cue_fraction * len(pattern))))
        current = np.zeros(self.n)
        current[np.asarray(pattern[:n_cue], dtype=int)] = cue_nA
        self.set_current_nA(current)
        self.run_ms(cue_ms)
        self.set_current_nA(np.zeros(self.n))
        self.run_ms(settle_ms)
        t1 = self.time_ms
        t0 = t1 - measure_ms
        rates = self.rates_hz(t0, t1)
        self.last_window_ms = (t0, t1)
        overlaps = {
            f"pattern_{index}": cosine(rates, members, self.n_exc) for index, members in enumerate(self.patterns)
        }
        return RecallScore(overlaps=overlaps, rates_hz=rates)

    def hebbian_update(self, rates_hz: np.ndarray, threshold_hz: float = 15.0, step_nA: float = 0.01) -> int:
        """Potentiate co-active excitatory pairs. Returns how many synapses changed."""
        nA = self._units["nA"]
        active = rates_hz[: self.n_exc] >= threshold_hz
        sources = np.asarray(self.ee.i)
        targets = np.asarray(self.ee.j)
        both = active[sources] & active[targets]
        weights = np.asarray(self.ee.w / nA, dtype=float)
        weights[both] = np.minimum(weights[both] + step_nA, self.w_pot_nA * 1.5)
        self.ee.w = weights * nA
        return int(both.sum())

    def profile_run(self, duration_ms: float) -> dict:
        import resource
        import time

        self.reset()
        start = time.perf_counter()
        self.run_ms(duration_ms)
        elapsed = time.perf_counter() - start
        rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        spikes = int(np.asarray(self.neurons.spike_count).sum())
        return {
            "n_neurons": self.n,
            "n_synapses": self.n_synapses,
            "duration_ms": duration_ms,
            "elapsed_sec": elapsed,
            "rss_mb": rss_kb / 1024.0,
            "spike_count": spikes,
            "record_spikes": self.record_spikes,
            "source": "simulation",
            "note": source_banner("simulation"),
        }
