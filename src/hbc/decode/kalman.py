"""Discrete Kalman filter from binned spikes to hand velocity.

The state is horizontal velocity, vertical velocity, and a constant bias.
This is a sanity check on motor cortex, where decoding is expected to beat a
shuffle. It is not a memory decoder.
"""

from __future__ import annotations

import numpy as np

from hbc.data.binning import bin_times


def _interp_velocity(times, velocity, centers):
    velocity = np.asarray(velocity, dtype=float)
    times = np.asarray(times, dtype=float)
    out = np.zeros((len(centers), velocity.shape[1]), dtype=float)
    for dim in range(velocity.shape[1]):
        out[:, dim] = np.interp(centers, times, velocity[:, dim], left=np.nan, right=np.nan)
    return out


def trial_design(spike_times, onsets, velocity_times, velocity, window: float, bin_size: float):
    sequences = []
    kinematics = []
    for onset in np.asarray(onsets, dtype=float):
        n_bins = int(np.floor(window / bin_size + 1e-9))
        edges = onset + np.arange(n_bins + 1) * bin_size
        centers = 0.5 * (edges[:-1] + edges[1:])
        kin = _interp_velocity(velocity_times, velocity, centers)
        if not np.isfinite(kin).all():
            continue
        counts = np.column_stack(
            [bin_times(times, onset, onset + n_bins * bin_size, bin_size) for times in spike_times]
        )
        if counts.shape[0] != n_bins:
            continue
        sequences.append(counts)
        kinematics.append(kin)
    if not sequences:
        return None, None
    return np.stack(sequences), np.stack(kinematics)


def _fit_observation(states, spikes):
    # states (T, 3), spikes (T, units)
    gram = states.T @ states + 1e-6 * np.eye(states.shape[1])
    h_t = np.linalg.solve(gram, states.T @ spikes)
    residual = spikes - states @ h_t
    r_mat = np.cov(residual.T)
    if r_mat.ndim == 0:
        r_mat = np.array([[float(r_mat)]])
    r_mat = r_mat + 1e-3 * np.eye(r_mat.shape[0])
    return h_t.T, r_mat


def _fit_transition(states):
    a_mat = np.eye(3)
    delta = states[1:, :2] - states[:-1, :2]
    q_mat = np.eye(3) * 1e-5
    if len(delta) > 2:
        cov = np.cov(delta.T)
        if cov.ndim == 0:
            cov = np.array([[float(cov)]])
        q_mat[:2, :2] = cov + 1e-6 * np.eye(2)
    return a_mat, q_mat


def _filter(spikes, a_mat, h_mat, q_mat, r_mat):
    n_state = a_mat.shape[0]
    x_hat = np.zeros(n_state)
    p_mat = np.eye(n_state)
    decoded = []
    identity = np.eye(n_state)
    for sample in spikes:
        x_hat = a_mat @ x_hat
        p_mat = a_mat @ p_mat @ a_mat.T + q_mat
        innovation_cov = h_mat @ p_mat @ h_mat.T + r_mat
        gain = np.linalg.solve(innovation_cov.T, (p_mat @ h_mat.T).T).T
        x_hat = x_hat + gain @ (sample - h_mat @ x_hat)
        p_mat = (identity - gain @ h_mat) @ p_mat
        decoded.append(x_hat[:2].copy())
    return np.asarray(decoded)


def _correlation(predicted, true) -> float:
    scores = []
    for dim in range(true.shape[1]):
        a = predicted[:, dim]
        b = true[:, dim]
        if np.std(a) < 1e-8 or np.std(b) < 1e-8:
            scores.append(0.0)
        else:
            scores.append(float(np.corrcoef(a, b)[0, 1]))
    return float(np.mean(scores))


def kalman_correlation(sequences, kinematics, seed: int = 0, test_fraction: float = 0.3) -> dict:
    rng = np.random.default_rng(seed)
    n_trials = sequences.shape[0]
    order = rng.permutation(n_trials)
    n_test = max(1, int(round(n_trials * test_fraction)))
    test = order[:n_test]
    train = order[n_test:]
    train_spikes = sequences[train].reshape(-1, sequences.shape[-1])
    train_vel = kinematics[train].reshape(-1, kinematics.shape[-1])
    bias = np.ones((len(train_vel), 1))
    states = np.concatenate([train_vel, bias], axis=1)
    h_mat, r_mat = _fit_observation(states, train_spikes)
    a_mat, q_mat = _fit_transition(states)
    decoded = [_filter(sequences[i], a_mat, h_mat, q_mat, r_mat) for i in test]
    predicted = np.concatenate(decoded)
    truth = np.concatenate([kinematics[i] for i in test])
    true_r = _correlation(predicted, truth)
    null = []
    for _ in range(20):
        shifted = kinematics[rng.permutation(n_trials)]
        decoded_null = [_filter(sequences[i], a_mat, h_mat, q_mat, r_mat) for i in test]
        # Retrain on shuffled velocity pairing, then score on the true test kinematics.
        shuffled_vel = shifted[train].reshape(-1, kinematics.shape[-1])
        shuffled_states = np.concatenate([shuffled_vel, np.ones((len(shuffled_vel), 1))], axis=1)
        h_s, r_s = _fit_observation(shuffled_states, train_spikes)
        a_s, q_s = _fit_transition(shuffled_states)
        pred_s = np.concatenate([_filter(sequences[i], a_s, h_s, q_s, r_s) for i in test])
        null.append(_correlation(pred_s, truth))
    null = np.asarray(null)
    p_value = float((np.sum(null >= true_r) + 1) / (len(null) + 1))
    return {
        "correlation": true_r,
        "shuffled_correlation_mean": float(null.mean()),
        "p_value": p_value,
        "n_perm": int(len(null)),
        "n_train_trials": int(len(train)),
        "n_test_trials": int(len(test)),
        "source": "real_recording",
    }
