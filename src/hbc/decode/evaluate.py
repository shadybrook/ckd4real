"""Cross-validation, permutation tests, and neuron-count curves."""

from __future__ import annotations

import numpy as np

from hbc.decode.models import cv_accuracy, gru_cv_accuracy


def chance(labels) -> float:
    labels = np.asarray(labels)
    _, counts = np.unique(labels, return_counts=True)
    return float(counts.max() / counts.sum())


def permutation_pvalue(score_fn, labels, observed: float, n_perm: int, seed: int) -> float:
    rng = np.random.default_rng(seed)
    labels = np.asarray(labels)
    beats = 0
    for _ in range(n_perm):
        shuffled = rng.permutation(labels)
        score = score_fn(shuffled)
        if score is None:
            continue
        if score >= observed - 1e-12:
            beats += 1
    return float((beats + 1) / (n_perm + 1))


def subsample_curve(X, labels, sizes, repeats: int, seed: int, kind: str = "logreg") -> list[dict]:
    rng = np.random.default_rng(seed)
    labels = np.asarray(labels)
    n_features = X.shape[1]
    rows = []
    for size in sizes:
        size = int(size)
        if size < 1 or size > n_features:
            continue
        scores = []
        for _ in range(repeats):
            columns = rng.choice(n_features, size=size, replace=False)
            score = cv_accuracy(X[:, columns], labels, kind, seed=int(rng.integers(0, 10_000)))
            if score is not None:
                scores.append(score)
        if not scores:
            continue
        rows.append(
            {
                "n_neurons": size,
                "mean_accuracy": float(np.mean(scores)),
                "std_accuracy": float(np.std(scores)),
                "repeats": len(scores),
                "chance": chance(labels),
            }
        )
    return rows


def trial_curve(X, labels, sizes, repeats: int, seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    labels = np.asarray(labels)
    classes, counts = np.unique(labels, return_counts=True)
    rows = []
    for size in sizes:
        size = int(size)
        if size > len(labels) or size < len(classes) * 2:
            continue
        scores = []
        for _ in range(repeats):
            chosen = []
            per_class = max(2, size // len(classes))
            for label, count in zip(classes, counts):
                pool = np.flatnonzero(labels == label)
                take = min(len(pool), per_class)
                if take < 2:
                    chosen = []
                    break
                chosen.append(rng.choice(pool, size=take, replace=False))
            if not chosen:
                continue
            idx = np.concatenate(chosen)
            rng.shuffle(idx)
            score = cv_accuracy(X[idx], labels[idx], "logreg", seed=int(rng.integers(0, 10_000)))
            if score is not None:
                scores.append(score)
        if scores:
            rows.append(
                {
                    "n_trials": int(per_class * len(classes)),
                    "mean_accuracy": float(np.mean(scores)),
                    "std_accuracy": float(np.std(scores)),
                    "chance": chance(labels),
                }
            )
    return rows


def neurons_to_beat_chance(X, labels, sizes, seed: int, n_perm: int = 50) -> dict | None:
    """Smallest neuron count whose CV accuracy beats a label shuffle."""
    labels = np.asarray(labels)
    rng = np.random.default_rng(seed)
    for size in sizes:
        size = int(size)
        if size > X.shape[1]:
            continue
        columns = rng.choice(X.shape[1], size=size, replace=False)
        block = X[:, columns]

        def score_fn(y, block=block):
            return cv_accuracy(block, y, "logreg", seed=seed)

        observed = score_fn(labels)
        if observed is None:
            continue
        p_value = permutation_pvalue(score_fn, labels, observed, n_perm, seed + size)
        if observed > chance(labels) and p_value < 0.05:
            return {
                "n_neurons": size,
                "accuracy": observed,
                "chance": chance(labels),
                "p_value": p_value,
                "n_perm": n_perm,
            }
    return None


def sequence_accuracy(sequences, labels, seed: int = 0) -> float | None:
    return gru_cv_accuracy(sequences, labels, seed=seed)
