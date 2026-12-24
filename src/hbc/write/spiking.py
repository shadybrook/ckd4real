"""Write tests inside the Brian2 CA3 network.

Currents are model nanoamperes. They are not clinical stimulation settings.
A result here is from the simulation.
"""

from __future__ import annotations

import numpy as np

from hbc.sim.network import CA3Sim, cosine
from hbc.sim.virtual import build_recording, counts_from_spikes


def _touching(pattern: np.ndarray, by_electrode: list[np.ndarray], stim_mask: np.ndarray):
    electrodes = []
    neurons = []
    pattern = np.asarray(pattern, dtype=int)
    for index, members in enumerate(by_electrode):
        if not stim_mask[index] or len(members) == 0:
            continue
        hit = np.intersect1d(members, pattern, assume_unique=False)
        if len(hit):
            electrodes.append(index)
            neurons.append(hit)
    if not neurons:
        return np.zeros(0, dtype=int), np.zeros(0, dtype=int)
    return np.asarray(electrodes, dtype=int), np.unique(np.concatenate(neurons))


def _neurons_of(electrodes: np.ndarray, by_electrode: list[np.ndarray]) -> np.ndarray:
    chunks = [by_electrode[int(index)] for index in electrodes if len(by_electrode[int(index)])]
    if not chunks:
        return np.zeros(0, dtype=int)
    return np.unique(np.concatenate(chunks))


def _overlaps(sim: CA3Sim, rates: np.ndarray) -> dict:
    return {
        f"pattern_{index}": cosine(rates, members, sim.n_exc) for index, members in enumerate(sim.patterns)
    }


def _settle(sim: CA3Sim, current: np.ndarray, stim_ms: float = 80.0, settle_ms: float = 180.0, measure_ms: float = 100.0):
    sim.reset()
    sim.set_current_nA(current)
    sim.run_ms(stim_ms)
    sim.set_current_nA(np.zeros(sim.n))
    sim.run_ms(settle_ms)
    t1 = sim.time_ms
    t0 = t1 - measure_ms
    rates = sim.rates_hz(t0, t1)
    return rates, _overlaps(sim, rates), (t0, t1)


def _score(overlaps: dict, target: int, rates: np.ndarray, n_exc: int) -> dict:
    own = overlaps[f"pattern_{target}"]
    others = [value for key, value in overlaps.items() if key != f"pattern_{target}"]
    mean_rate = float(rates[:n_exc].mean())
    return {
        "settle_overlap": own,
        "best_other": max(others) if others else 0.0,
        "margin": own - (max(others) if others else 0.0),
        "mean_rate_hz": mean_rate,
        "runaway": mean_rate > 80.0,
    }


def _learn_decoder(sim: CA3Sim, recording: dict, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Electrode counts from cued recalls, and the least-squares map to pattern identity."""
    rng = np.random.default_rng(seed)
    rows = []
    targets = []
    for index, pattern in enumerate(sim.patterns):
        for _ in range(3):
            sim.recall(pattern, cue_fraction=0.6, cue_nA=0.8, cue_ms=80, settle_ms=160, measure_ms=80)
            t0, t1 = sim.last_window_ms
            times, neurons = sim.spikes_in(t0, t1)
            counts = counts_from_spikes(
                times,
                neurons,
                recording["neighbors"],
                len(recording["electrodes"]),
                t0,
                t1,
                t1 - t0,
                rng,
                recording["miss_probability"],
                recording["count_noise_std"],
            )
            rows.append(counts.sum(axis=0))
            targets.append(index)
    samples = np.vstack(rows)
    n_patterns = len(sim.patterns)
    one_hot = np.eye(n_patterns)[np.asarray(targets)]
    mapping, _, _, _ = np.linalg.lstsq(samples, one_hot, rcond=None)
    return samples, mapping


def run_spiking_writes(n: int = 1000, seed: int = 0, p_ee: float | None = None, repeats: int = 2) -> dict:
    if n < 700:
        connectivity = dict(p_ee=0.4, p_ei=0.4, p_ie=0.4, p_ii=0.4, depol_mV=25.0)
    else:
        connectivity = dict(p_ee=0.1 if p_ee is None else p_ee, p_ei=0.1, p_ie=0.1, p_ii=0.1, depol_mV=28.0)
    sim = CA3Sim(
        n=n,
        seed=seed,
        pattern_frac=0.15,
        bg_rate_hz=20,
        **connectivity,
    )
    p_ee = connectivity["p_ee"]
    sim.store_patterns(3, seed=seed)
    sim.net.store("imprinted")
    recording = build_recording(sim.n, seed=seed + 1)
    samples, mapping = _learn_decoder(sim, recording, seed + 2)
    # Class means in electrode space, one row per pattern, in pattern order.
    means = []
    for index in range(len(sim.patterns)):
        block = samples[index * 3 : (index + 1) * 3]
        means.append(block.mean(axis=0))
    means = np.vstack(means)
    conditions = []
    target = 0
    pattern = sim.patterns[target]
    electrodes, neurons = _touching(pattern, recording["by_electrode"], recording["stim_capable"])
    rng = np.random.default_rng(seed + 3)

    def add(name: str, current_fn):
        margins = []
        details = []
        for _ in range(repeats):
            current = current_fn()
            rates, overlaps, _window = _settle(sim, current)
            scored = _score(overlaps, target, rates, sim.n_exc)
            # Cue the target and another memory after a small Hebbian step.
            changed = sim.hebbian_update(rates, threshold_hz=20.0, step_nA=0.005)
            sim.net.store("base")
            cued = sim.recall(pattern, cue_fraction=0.4, cue_nA=0.8)
            other = sim.recall(sim.patterns[1], cue_fraction=0.4, cue_nA=0.8)
            sim.net.restore("imprinted")
            sim.net.store("base")
            scored["retrieval_overlap"] = cued.overlaps["pattern_0"]
            scored["other_overlap_after"] = other.overlaps["pattern_1"]
            scored["synapses_potentiated"] = changed
            scored["n_stimulated"] = int(np.count_nonzero(current[: sim.n_exc]))
            details.append(scored)
            margins.append(scored["margin"])
        conditions.append(
            {
                "strategy": name,
                "margin_mean": float(np.mean(margins)),
                "settle_overlap_mean": float(np.mean([row["settle_overlap"] for row in details])),
                "best_other_mean": float(np.mean([row["best_other"] for row in details])),
                "retrieval_mean": float(np.mean([row["retrieval_overlap"] for row in details])),
                "other_after_mean": float(np.mean([row["other_overlap_after"] for row in details])),
                "runaway_fraction": float(np.mean([row["runaway"] for row in details])),
                "mean_rate_hz": float(np.mean([row["mean_rate_hz"] for row in details])),
                "n_stimulated_mean": float(np.mean([row["n_stimulated"] for row in details])),
                "source": "simulation",
            }
        )

    def direct_current():
        current = np.zeros(sim.n)
        current[neurons] = 0.8
        return current

    def random_current():
        current = np.zeros(sim.n)
        if len(electrodes) == 0:
            return current
        pool = np.flatnonzero(recording["stim_capable"])
        picked = rng.choice(pool, size=min(len(electrodes), len(pool)), replace=False)
        current[_neurons_of(picked, recording["by_electrode"])] = 0.8
        return current

    def shuffled_current():
        current = np.zeros(sim.n)
        fake = rng.choice(sim.n_exc, size=len(pattern), replace=False)
        _elecs, hits = _touching(fake, recording["by_electrode"], recording["stim_capable"])
        current[hits] = 0.8
        return current

    def dropout_current(fraction: float):
        current = np.zeros(sim.n)
        keep = max(1, int(round(len(electrodes) * fraction))) if len(electrodes) else 0
        chosen = electrodes[:keep]
        hits = []
        for electrode in chosen:
            hit = np.intersect1d(recording["by_electrode"][int(electrode)], pattern)
            if len(hit):
                hits.append(hit)
        if hits:
            current[np.unique(np.concatenate(hits))] = 0.8
        return current

    def inversion_current():
        # Minimum-norm electrode command for the target column of the decoder.
        # mapping is (electrodes, patterns). command @ mapping ~= one-hot target.
        command = np.eye(len(sim.patterns))[target] @ np.linalg.pinv(mapping)
        command = np.clip(command, 0, None)
        if command.max() > 0:
            command = command / command.max()
        chosen = np.flatnonzero((command > 0.5) & recording["stim_capable"])
        current = np.zeros(sim.n)
        current[_neurons_of(chosen, recording["by_electrode"])] = 0.8
        return current

    def closed_loop_current():
        # One corrective pulse from the residual between the target template
        # and a spontaneous electrode sample, then the settle is scored.
        sim.reset()
        sim.run_ms(40)
        times, neurons_now = sim.spikes_in(0, sim.time_ms)
        rng_local = np.random.default_rng(seed + 9)
        observed = counts_from_spikes(
            times,
            neurons_now,
            recording["neighbors"],
            len(recording["electrodes"]),
            0,
            sim.time_ms,
            sim.time_ms,
            rng_local,
            recording["miss_probability"],
            0.0,
        ).sum(axis=0)
        residual = means[target] - observed
        order = np.argsort(residual)[::-1]
        chosen = [index for index in order if recording["stim_capable"][index] and residual[index] > 0][:40]
        current = np.zeros(sim.n)
        current[_neurons_of(np.asarray(chosen, dtype=int), recording["by_electrode"])] = 0.8
        return current

    # Baseline retrieval of the non-target, before any write.
    baseline_other = sim.recall(sim.patterns[1], cue_fraction=0.4, cue_nA=0.8).overlaps["pattern_1"]
    add("direct", direct_current)
    add("random", random_current)
    add("shuffled_target", shuffled_current)
    add("dropout_half", lambda: dropout_current(0.5))
    add("dropout_quarter", lambda: dropout_current(0.25))
    add("decoder_inversion", inversion_current)
    add("closed_loop", closed_loop_current)
    direct = next(row for row in conditions if row["strategy"] == "direct")
    shuffled = next(row for row in conditions if row["strategy"] == "shuffled_target")
    writes = direct["settle_overlap_mean"] > shuffled["settle_overlap_mean"] + 0.05
    return {
        "n_neurons": n,
        "n_synapses": sim.n_synapses,
        "p_ee": p_ee,
        "coverage": recording["summary"],
        "n_direct_electrodes": int(len(electrodes)),
        "n_direct_neurons": int(len(neurons)),
        "baseline_other_overlap": float(baseline_other),
        "conditions": conditions,
        "direct_beats_shuffled": bool(writes),
        "source": "simulation",
    }
