"""Spike binning aligned to task events.

Event onsets are stored as MNE Annotations so the alignment path goes through
MNE. Counts themselves are histograms of the spike times in those windows.
"""

from __future__ import annotations

import numpy as np
import mne


def annotations_from_events(onsets, durations, descriptions) -> mne.Annotations:
    onsets = np.asarray(onsets, dtype=float)
    durations = np.asarray(durations, dtype=float)
    if onsets.ndim != 1:
        raise ValueError("onsets must be one-dimensional")
    if len(durations) != len(onsets):
        raise ValueError("durations and onsets must have the same length")
    if np.any(onsets < 0):
        raise ValueError("MNE annotation onsets must be non-negative")
    if len(descriptions) != len(onsets):
        raise ValueError("descriptions and onsets must have the same length")
    return mne.Annotations(
        onset=onsets,
        duration=durations,
        description=[str(item) for item in descriptions],
    )


def bin_times(times, t0: float, t1: float, bin_size: float) -> np.ndarray:
    """Histogram of spike times on [t0, t1) with the given bin width."""
    times = np.asarray(times, dtype=float)
    if bin_size <= 0:
        raise ValueError("bin_size must be positive")
    if t1 <= t0:
        return np.zeros(0, dtype=int)
    n_bins = int(np.floor((t1 - t0) / bin_size + 1e-9))
    if n_bins < 1:
        n_bins = 1
    edges = t0 + np.arange(n_bins + 1) * bin_size
    if times.size == 0:
        return np.zeros(n_bins, dtype=int)
    counts, _ = np.histogram(times, bins=edges)
    return counts.astype(int)


def trial_tensor(spike_times, onsets, window: float, bin_size: float) -> np.ndarray:
    """Return counts shaped (trials, bins, units), aligned to each onset.

    ``spike_times`` is a sequence of spike-time arrays, one per unit, in seconds.
    """
    onsets = np.asarray(onsets, dtype=float)
    durations = np.full(onsets.shape, window, dtype=float)
    descriptions = [f"trial-{i}" for i in range(len(onsets))]
    ann = annotations_from_events(onsets, durations, descriptions)
    n_trials = len(ann.onset)
    n_units = len(spike_times)
    sample = bin_times(np.array([]), 0.0, window, bin_size)
    n_bins = len(sample)
    out = np.zeros((n_trials, n_bins, n_units), dtype=int)
    for trial, start in enumerate(np.asarray(ann.onset, dtype=float)):
        stop = start + window
        for unit, times in enumerate(spike_times):
            out[trial, :, unit] = bin_times(times, start, stop, bin_size)
    return out


def trial_counts(spike_times, onsets, window: float, bin_size: float) -> np.ndarray:
    """Sum bins inside the window. Shape (trials, units)."""
    tensor = trial_tensor(spike_times, onsets, window, bin_size)
    return tensor.sum(axis=1)
