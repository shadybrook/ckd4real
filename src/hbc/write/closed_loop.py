"""Closed-loop write test from the simulation-plan code listing.

Binary neurons, smooth spatial patterns, a projection-rule weight matrix, and
an orthogonal delta-rule write. Electrode currents are not Brian2 nanoamperes
and are not clinical stimulation parameters. The delta rule stands in for
plasticity: no electrode in this model sets a synapse by itself.
"""

from __future__ import annotations

import numpy as np


def smooth_pattern(rng: np.random.Generator, pos: np.ndarray, length_scale: float) -> np.ndarray:
    """Spatially smooth +1/-1 pattern: Gaussian blobs, split at the median."""
    n_blobs = 48
    centers = rng.random((n_blobs, 2))
    amplitudes = rng.standard_normal(n_blobs)
    distance = np.linalg.norm(pos[:, None, :] - centers[None, :, :], axis=2)
    field = (np.exp(-((distance / length_scale) ** 2)) * amplitudes).sum(axis=1)
    return np.where(field >= np.median(field), 1.0, -1.0)


def settle(weights: np.ndarray, state: np.ndarray, steps: int = 20) -> np.ndarray:
    state = state.copy()
    for _ in range(steps):
        state = np.where(weights @ state >= 0, 1.0, -1.0)
    return state


def recall_ok(
    rng: np.random.Generator,
    weights: np.ndarray,
    pattern: np.ndarray,
    corrupt: float = 0.3,
) -> bool:
    """Cue with a fraction of signs flipped. Success is overlap above 0.9."""
    state = pattern.copy()
    n_neurons = len(pattern)
    flip = rng.choice(n_neurons, int(corrupt * n_neurons), replace=False)
    state[flip] *= -1
    overlap = float(pattern @ settle(weights, state) / n_neurons)
    return overlap > 0.9


def projection_weights(patterns: np.ndarray) -> np.ndarray:
    """Projection rule. patterns is (n_patterns, n_neurons)."""
    weights = patterns.T @ np.linalg.pinv(patterns.T)
    np.fill_diagonal(weights, 0.0)
    return weights


def electrode_layout(n_electrodes: int) -> np.ndarray:
    side = int(np.ceil(np.sqrt(n_electrodes)))
    grid = (np.arange(side) + 0.5) / side
    coords = np.array([(x_pos, y_pos) for x_pos in grid for y_pos in grid], dtype=float)
    return coords[:n_electrodes]


def reach(positions: np.ndarray, electrodes: np.ndarray, radius: float) -> np.ndarray:
    """Gaussian falloff from each electrode onto each neuron. Shape (neurons, electrodes)."""
    distance = np.linalg.norm(positions[:, None, :] - electrodes[None, :, :], axis=2)
    return np.exp(-((distance / radius) ** 2))


def closed_loop_state(
    rng: np.random.Generator,
    weights: np.ndarray,
    reach_matrix: np.ndarray,
    target: np.ndarray,
    amp: float = 2.0,
    noise: float = 0.3,
    rec_frac: float = 0.3,
    n_iter: int = 12,
    gain: float = 0.5,
    read_noise: float = 0.1,
    delay: int = 0,
    blank_prob: float = 0.0,
    artifact: float = 0.0,
) -> np.ndarray:
    """Drive the network toward target with electrode feedback.

    read_noise, delay, blank_prob, and artifact are the realism knobs. The
    function signature in the source listing defaults read_noise to 0.1; the
    other three default to off.
    """
    n_neurons, n_electrodes = reach_matrix.shape
    coverage = reach_matrix / (reach_matrix.sum(axis=0, keepdims=True) + 1e-9)
    target_local = coverage.T @ target
    command = np.zeros(n_electrodes)
    state = rng.choice(np.array([-1.0, 1.0]), n_neurons)
    recorded = rng.random(n_neurons) < rec_frac
    read_weights = reach_matrix * recorded[:, None]
    read_weights = read_weights / (read_weights.sum(axis=0, keepdims=True) + 1e-9)
    history: list[np.ndarray] = []
    last_obs = np.zeros(n_electrodes)
    for _ in range(n_iter):
        history.append(read_weights.T @ state)
        if len(history) > delay:
            seen = history[-1 - delay]
        else:
            seen = np.zeros(n_electrodes)
        observed = seen + read_noise * rng.standard_normal(n_electrodes)
        observed = observed + artifact * np.tanh(command)
        if rng.random() < blank_prob:
            observed = last_obs
        last_obs = observed
        command = np.clip(command + gain * (target_local - observed), -1.5, 1.5)
        drive = reach_matrix @ command
        drive = amp * drive / (np.abs(drive).max() + 1e-9)
        for _inner in range(2):
            field = weights @ state + drive + noise * rng.standard_normal(n_neurons)
            state = np.where(field >= 0, 1.0, -1.0)
    return state


def orthogonal_write(
    weights: np.ndarray,
    patterns: np.ndarray,
    states: list[np.ndarray],
    lr: float = 0.5,
) -> np.ndarray:
    """Delta-rule update projected off the subspace of the old memories."""
    updated = weights.copy()
    if not states:
        return updated
    basis, _ = np.linalg.qr(patterns.T)
    for state in states:
        perpendicular = state - basis @ (basis.T @ state)
        error = state - updated @ state
        updated = updated + lr * np.outer(error, perpendicular) / (perpendicular @ perpendicular + 1e-9)
        np.fill_diagonal(updated, 0.0)
    return updated


def write_trial(
    rng: np.random.Generator,
    positions: np.ndarray,
    reach_matrix: np.ndarray,
    length_scale: float = 0.30,
    n_old: int = 6,
    n_pairings: int = 20,
    gate: float = 0.3,
    **loop_kwargs,
) -> dict:
    patterns = np.array([smooth_pattern(rng, positions, length_scale) for _ in range(n_old)])
    base = projection_weights(patterns)
    new_pattern = smooth_pattern(rng, positions, length_scale)
    wrong_pattern = smooth_pattern(rng, positions, length_scale)

    def collect(target: np.ndarray) -> tuple[list[np.ndarray], float]:
        accepted = []
        fidelity = []
        for _ in range(n_pairings):
            state = closed_loop_state(rng, base, reach_matrix, target, **loop_kwargs)
            overlap = float(target @ state / len(target))
            fidelity.append(abs(overlap))
            if abs(overlap) > gate:
                accepted.append(state * np.sign(overlap))
        return accepted, float(np.mean(fidelity))

    learned_new, fidelity = collect(new_pattern)
    learned_wrong, _ = collect(wrong_pattern)
    weights_new = orthogonal_write(base, patterns, learned_new)
    weights_control = orthogonal_write(base, patterns, learned_wrong)
    old_kept = [recall_ok(rng, weights_new, pattern) for pattern in patterns]
    return {
        "new_recalled": float(recall_ok(rng, weights_new, new_pattern)),
        "old_kept": float(np.mean(old_kept)),
        "control_recalls_new": float(recall_ok(rng, weights_control, new_pattern)),
        "fidelity": fidelity,
        "source": "simulation",
    }


def sweep(
    label: str,
    rng: np.random.Generator,
    positions: np.ndarray,
    reach_matrix: np.ndarray,
    trials: int = 100,
    length_scale: float = 0.30,
    **loop_kwargs,
) -> dict:
    rows = [
        write_trial(rng, positions, reach_matrix, length_scale=length_scale, **loop_kwargs)
        for _ in range(trials)
    ]
    new = np.array([row["new_recalled"] for row in rows])
    old = np.array([row["old_kept"] for row in rows])
    control = np.array([row["control_recalls_new"] for row in rows])
    fidelity = np.array([row["fidelity"] for row in rows])
    summary = {
        "label": label,
        "trials": trials,
        "new_recall": float(new.mean()),
        "new_recall_se": float(new.std(ddof=0) / np.sqrt(trials)),
        "old_kept": float(old.mean()),
        "control_recalls_new": float(control.mean()),
        "fidelity": float(fidelity.mean()),
        "read_noise": loop_kwargs.get("read_noise", 0.1),
        "delay": loop_kwargs.get("delay", 0),
        "blank_prob": loop_kwargs.get("blank_prob", 0.0),
        "artifact": loop_kwargs.get("artifact", 0.0),
        "source": "simulation",
        "model": "binary projection network, orthogonal delta-rule write",
    }
    print(
        f"{label:34s} new {summary['new_recall']:.2f} (+/-{summary['new_recall_se']:.2f})"
        f" | old {summary['old_kept']:.2f} | ctrl {summary['control_recalls_new']:.2f}"
        f" | fid {summary['fidelity']:.2f}",
        flush=True,
    )
    return summary


def default_sweep(trials: int = 100, seed: int = 12, n_neurons: int = 400, n_electrodes: int = 64) -> list[dict]:
    """Shared positions and one random stream, as in the code listing.

    The listing draws positions before the sweeps and then keeps going, so
    later conditions do not repeat the baseline's random numbers.
    """
    rng = np.random.default_rng(seed)
    positions = rng.random((n_neurons, 2))
    reach_matrix = reach(positions, electrode_layout(n_electrodes), radius=0.1)
    conditions = [("baseline (ideal loop)", {})]
    conditions += [(f"readout noise {level}", {"read_noise": level}) for level in (0.3, 0.6, 1.0)]
    conditions += [(f"delay {delay} cycles", {"delay": delay}) for delay in (1, 2, 4)]
    conditions += [(f"blanking prob {blank}", {"blank_prob": blank}) for blank in (0.3, 0.6)]
    conditions += [(f"stim artifact {level}", {"artifact": level}) for level in (0.5, 1.0, 2.0)]
    return [
        sweep(label, rng, positions, reach_matrix, trials=trials, **kwargs) for label, kwargs in conditions
    ]
