"""Virtual electrodes over a simulated population.

A neuron contributes only if it lies inside the recording radius. Spikes are
then dropped at random and a small amount of count noise is added.
"""

from __future__ import annotations

import numpy as np

from hbc.electrodes.geometry import (
    coverage_summary,
    load_config,
    neurons_near_electrodes,
    place_array,
    place_neurons,
)


def build_recording(n_neurons: int, seed: int, config: dict | None = None):
    config = config or load_config()
    hypo = config["hypothetical_hippocampal_array"]
    electrodes, stim = place_array(config)
    rng = np.random.default_rng(seed)
    sigma = float(hypo["neuron_anchor_sigma_um"]) * 1e-6
    radius = float(hypo["recording_radius_um"]) * 1e-6
    neurons = place_neurons(n_neurons, electrodes, sigma, rng)
    neighbors = neurons_near_electrodes(neurons, electrodes, radius)
    summary = coverage_summary(neighbors, len(electrodes))
    summary["recording_radius_um"] = hypo["recording_radius_um"]
    summary["spike_miss_probability"] = hypo["spike_miss_probability"]
    return {
        "electrodes": electrodes,
        "stim_capable": stim,
        "neurons": neurons,
        "neighbors": neighbors,
        "by_electrode": _invert(neighbors, len(electrodes)),
        "summary": summary,
        "miss_probability": float(hypo["spike_miss_probability"]),
        "count_noise_std": float(hypo["count_noise_std"]),
        "source": "simulation",
    }


def _invert(neighbors: list[np.ndarray], n_electrodes: int) -> list[np.ndarray]:
    buckets = [[] for _ in range(n_electrodes)]
    for neuron, electrodes in enumerate(neighbors):
        for electrode in electrodes:
            buckets[int(electrode)].append(neuron)
    return [np.asarray(bucket, dtype=int) for bucket in buckets]


def counts_from_spikes(
    times_ms: np.ndarray,
    neurons: np.ndarray,
    neighbors: list[np.ndarray],
    n_electrodes: int,
    t0_ms: float,
    t1_ms: float,
    bin_ms: float,
    rng: np.random.Generator,
    miss_probability: float,
    count_noise_std: float,
) -> np.ndarray:
    n_bins = max(1, int(np.floor((t1_ms - t0_ms) / bin_ms + 1e-9)))
    counts = np.zeros((n_bins, n_electrodes), dtype=float)
    if len(neurons):
        keep = rng.random(len(neurons)) >= miss_probability
        times_ms = np.asarray(times_ms)[keep]
        neurons = np.asarray(neurons)[keep]
        for time, neuron in zip(times_ms, neurons):
            if time < t0_ms or time >= t1_ms:
                continue
            index = int((time - t0_ms) / bin_ms)
            if index < 0 or index >= n_bins:
                continue
            for electrode in neighbors[int(neuron)]:
                counts[index, int(electrode)] += 1.0
    if count_noise_std > 0:
        counts = np.clip(counts + rng.normal(0.0, count_noise_std, counts.shape), 0.0, None)
    return counts
