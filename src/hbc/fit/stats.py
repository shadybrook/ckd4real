"""Firing-rate, ISI, correlation, and sparsity summaries."""

from __future__ import annotations

import numpy as np

from hbc.data.binning import bin_times


def _isi_cv(times: np.ndarray, t0: float, t1: float) -> float | None:
    inside = times[(times >= t0) & (times < t1)]
    if len(inside) < 4:
        return None
    intervals = np.diff(inside)
    if intervals.mean() <= 0:
        return None
    return float(intervals.std() / intervals.mean())


def window_stats(spike_times, onsets, window: float = 0.5, max_pairs: int = 300, seed: int = 0) -> dict:
    """Statistics inside task windows.

    ISIs are kept only when both spikes fall in the same window, so the gaps
    between trials are not treated as intervals. Correlations use one count
    per trial.
    """
    onsets = np.asarray(onsets, dtype=float)
    rates = []
    cvs = []
    for times in spike_times:
        times = np.asarray(times, dtype=float)
        counted = 0
        for onset in onsets:
            counted += np.sum((times >= onset) & (times < onset + window))
            cv = _isi_cv(times, onset, onset + window)
            if cv is not None:
                cvs.append(cv)
        rates.append(counted / (len(onsets) * window))
    rates = np.asarray(rates, dtype=float)
    counts = np.column_stack(
        [np.array([bin_times(np.asarray(times), onset, onset + window, window).sum() for onset in onsets]) for times in spike_times]
    )
    rng = np.random.default_rng(seed)
    n_units = counts.shape[1]
    correlations = []
    if n_units >= 2 and len(onsets) >= 4:
        pairs = min(max_pairs, n_units * (n_units - 1) // 2)
        for _ in range(pairs):
            left, right = rng.choice(n_units, size=2, replace=False)
            a = counts[:, left]
            b = counts[:, right]
            if np.std(a) < 1e-8 or np.std(b) < 1e-8:
                continue
            correlations.append(float(np.corrcoef(a, b)[0, 1]))
    # Treves-Rolls sparsity across neurons, averaged over trials. 1 is dense.
    sparsity = []
    for row in counts:
        total = row.sum()
        square = np.square(row).sum()
        if square > 0 and len(row):
            sparsity.append(float((total * total) / (len(row) * square)))
    return {
        "n_units": int(n_units),
        "n_trials": int(len(onsets)),
        "median_rate_hz": float(np.median(rates)) if len(rates) else 0.0,
        "mean_rate_hz": float(np.mean(rates)) if len(rates) else 0.0,
        "mean_isi_cv": float(np.mean(cvs)) if cvs else None,
        "n_isi": len(cvs),
        "mean_pairwise_corr": float(np.mean(correlations)) if correlations else None,
        "n_pairs": len(correlations),
        "mean_sparsity": float(np.mean(sparsity)) if sparsity else None,
        "source": "real_recording",
    }


def rate_vector_stats(spike_lists, duration_s: float) -> dict:
    """Same fields from one continuous simulated interval."""
    rates = np.array([len(times) / duration_s for times in spike_lists], dtype=float)
    cvs = []
    for times in spike_lists:
        times = np.asarray(times, dtype=float)
        if len(times) < 4:
            continue
        intervals = np.diff(np.sort(times))
        if intervals.mean() > 0:
            cvs.append(float(intervals.std() / intervals.mean()))
    return {
        "median_rate_hz": float(np.median(rates)) if len(rates) else 0.0,
        "mean_rate_hz": float(np.mean(rates)) if len(rates) else 0.0,
        "mean_isi_cv": float(np.mean(cvs)) if cvs else None,
        "mean_sparsity": None,
        "source": "simulation",
    }


def distance(model: dict, real: dict) -> float:
    total = 0.0
    used = 0
    for key in ("median_rate_hz", "mean_isi_cv", "mean_pairwise_corr", "mean_sparsity"):
        if model.get(key) is None or real.get(key) is None:
            continue
        scale = abs(real[key]) + 1e-3
        total += abs(model[key] - real[key]) / scale
        used += 1
    if used == 0:
        return float("inf")
    return float(total / used)
