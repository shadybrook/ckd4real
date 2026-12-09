"""Hippocampal write-test simulator, version 2.

Same network, electrodes and closed loop as `closed_loop_write.py` (the section 11
script of the plan), refactored so each idealisation can be swapped for a more
realistic one and measured:

* every trial gets its own seeded generator, so runs are reproducible and parallel;
* the learning gate can use the true network state (oracle) or only what the
  electrodes record in a quiet read window after stimulation (observed);
* the weight update can be the plan's oracle orthogonal rule, a local delta rule
  (each synapse sees only pre activity, post activity and post recurrent input),
  plain Hebbian, or always-on plasticity that learns from every cycle;
* optional interleaved replay, a local stand-in for sleep consolidation;
* stimulation artifact can be partly cancelled (template subtraction);
* electrodes can be removed, and the loop can be run open or closed.

All numbers produced here are SIMULATION results, not real-brain results.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np


class World:
    """Fixed neuron positions in a unit square, shared by every trial."""

    def __init__(self, n: int = 400, seed: int = 12):
        self.n = n
        self.pos = np.random.default_rng(seed).random((n, 2))


def smooth_pattern(world: World, rng, ls: float, k: int = 48) -> np.ndarray:
    centers = rng.random((k, 2))
    amps = rng.standard_normal(k)
    d = np.linalg.norm(world.pos[:, None, :] - centers[None, :, :], axis=2)
    f = (np.exp(-(d / ls) ** 2) * amps).sum(axis=1)
    return np.where(f >= np.median(f), 1, -1)


def sign(x):
    return np.where(x >= 0, 1, -1)


def settle(W, s, steps: int = 20):
    for _ in range(steps):
        s = sign(W @ s)
    return s


def overlap(a, b) -> float:
    return float(a @ b) / len(a)


def recall_ok(W, pat, rng, corrupt: float = 0.3, thresh: float = 0.9) -> bool:
    s = pat.copy()
    flip = rng.choice(len(pat), int(corrupt * len(pat)), replace=False)
    s[flip] *= -1
    return overlap(pat, settle(W, s)) > thresh


def capture_rate(W, pat, rng, n_starts: int = 50, thresh: float = 0.9) -> float:
    """Fraction of random starting states that settle into +/-pat (basin size proxy)."""
    S = rng.choice([-1, 1], (len(pat), n_starts))
    for _ in range(20):
        S = sign(W @ S)
    return float(np.mean(np.abs(pat @ S) / len(pat) > thresh))


def proj_W(pats):
    W = pats.T @ np.linalg.pinv(pats.T)
    np.fill_diagonal(W, 0)
    return W


def electrode_layout(n: int):
    k = int(np.ceil(np.sqrt(n)))
    g = (np.arange(k) + 0.5) / k
    return np.array([(x, y) for x in g for y in g])[:n]


def reach(world: World, elec, radius: float):
    d = np.linalg.norm(world.pos[:, None, :] - elec[None, :, :], axis=2)
    return np.exp(-(d / radius) ** 2)


@dataclass(frozen=True)
class LoopConfig:
    amp: float = 2.0
    noise: float = 0.3
    rec_frac: float = 0.3
    n_iter: int = 12
    gain: float = 0.5
    read_noise: float = 0.1
    delay: int = 0
    blank_prob: float = 0.0
    artifact: float = 0.0
    artifact_cancel: float = 0.0  # fraction of the artifact removed before the controller sees it
    closed_loop: bool = True


@dataclass(frozen=True)
class WriteConfig:
    rule: str = "oracle_orth"  # oracle_orth | local_delta | hebb
    gate: str = "oracle"  # oracle | observed | none
    gate_thresh: float = 0.3  # on true overlap (oracle) or on electrode correlation (observed)
    n_pairings: int = 20
    lr: float = 0.5
    always_on: bool = False  # local rules only: learn from every loop cycle, ungated
    replay: int = 0  # replay events after each accepted local update
    lr_replay: float = 0.5


def stimulate(W, R, tgt, rng, cfg: LoopConfig, keep_cycles: bool = False):
    """Drive the network toward `tgt` through the array.

    Returns the final state, the device's own estimate of fidelity (correlation between
    an artifact-free post-stimulation readout and the target's electrode-level image),
    and optionally the state after every cycle.
    """
    n, E = R.shape
    wts = R / (R.sum(axis=0, keepdims=True) + 1e-9)
    target_local = wts.T @ tgt
    cmd = np.zeros(E) if cfg.closed_loop else target_local.copy()
    s = rng.choice([-1, 1], n)
    rec_mask = rng.random(n) < cfg.rec_frac
    wr = R * rec_mask[:, None]
    wr = wr / (wr.sum(axis=0, keepdims=True) + 1e-9)
    residual_artifact = cfg.artifact * (1.0 - cfg.artifact_cancel)
    history, last_obs, cycles = [], np.zeros(E), []
    for _ in range(cfg.n_iter):
        if cfg.closed_loop:
            history.append(wr.T @ s)
            seen = history[-1 - cfg.delay] if len(history) > cfg.delay else np.zeros(E)
            obs = seen + cfg.read_noise * rng.standard_normal(E)
            obs = obs + residual_artifact * np.tanh(cmd)
            if rng.random() < cfg.blank_prob:
                obs = last_obs
            last_obs = obs
            cmd = np.clip(cmd + cfg.gain * (target_local - obs), -1.5, 1.5)
        drive = R @ cmd
        drive = cfg.amp * drive / (np.abs(drive).max() + 1e-9)
        for _ in range(2):
            s = sign(W @ s + drive + cfg.noise * rng.standard_normal(n))
        if keep_cycles:
            cycles.append(s)
    quiet_read = wr.T @ s + cfg.read_noise * rng.standard_normal(E)
    if np.std(quiet_read) < 1e-12 or np.std(target_local) < 1e-12:
        fid_obs = 0.0
    else:
        fid_obs = float(np.corrcoef(quiet_read, target_local)[0, 1])
    return s, fid_obs, cycles


def orth_write(W0, protect, states, lr: float = 0.5):
    """The plan's rule: delta update with its input projected off the protected subspace."""
    W = W0.copy()
    if not states:
        return W
    Q, _ = np.linalg.qr(protect.T)
    for s in states:
        s_perp = s - Q @ (Q.T @ s)
        err = s - W @ s
        W += lr * np.outer(err, s_perp) / (s_perp @ s_perp + 1e-9)
    np.fill_diagonal(W, 0)
    return W


def local_update(W, s, rule: str, lr: float):
    """Synapse-local rules: post error (or post activity) times pre activity."""
    n = len(s)
    if rule == "local_delta":
        W = W + lr * np.outer(s - W @ s, s) / n
    elif rule == "hebb":
        W = W + lr * np.outer(s, s) / n
    else:
        raise ValueError(rule)
    np.fill_diagonal(W, 0)
    return W


def replay(W, rng, k: int, lr: float):
    """Spontaneous reactivation: settle from noise and consolidate whatever state is reached."""
    n = W.shape[0]
    for _ in range(k):
        s = settle(W, rng.choice([-1, 1], n))
        W = local_update(W, s, "local_delta", lr)
    return W


def write(W0, protect, R, tgt, rng, loop: LoopConfig, wc: WriteConfig):
    """Run `n_pairings` stimulation episodes toward `tgt` and apply the plasticity rule.

    Returns the new weights and diagnostics: mean true fidelity |overlap(tgt, s)|,
    mean device-estimated fidelity, and the fraction of episodes the gate accepted.
    """
    W = W0.copy()
    accepted_states, fids, fobs, n_acc = [], [], [], 0
    batch = wc.rule == "oracle_orth"
    for _ in range(wc.n_pairings):
        s, fo, cycles = stimulate(W0 if batch else W, R, tgt, rng, loop,
                                  keep_cycles=wc.always_on)
        c = overlap(tgt, s)
        fids.append(abs(c))
        fobs.append(abs(fo))
        if wc.always_on:
            for x in cycles:
                W = local_update(W, x, wc.rule, wc.lr)
            n_acc += 1
            continue
        if wc.gate == "oracle":
            ok = abs(c) > wc.gate_thresh
        elif wc.gate == "observed":
            ok = abs(fo) > wc.gate_thresh
        else:
            ok = True
        if not ok:
            continue
        n_acc += 1
        if batch:
            accepted_states.append(s)
        else:
            W = local_update(W, s, wc.rule, wc.lr)
            if wc.replay:
                W = replay(W, rng, wc.replay, wc.lr_replay)
    if batch:
        W = orth_write(W0, protect, accepted_states, wc.lr)
    return W, float(np.mean(fids)), float(np.mean(fobs)), n_acc / wc.n_pairings


@dataclass(frozen=True)
class TrialConfig:
    n_elec: int = 64
    radius: float = 0.1
    ls: float = 0.30
    p_old: int = 6
    dead_frac: float = 0.0  # fraction of electrodes removed at random
    target: str = "smooth"  # smooth | random (spatially unstructured +/-1)
    n_writes: int = 1  # sequential new memories written one after another
    control: bool = True  # also write a wrong pattern and test the intended one
    nostim: bool = False  # also run the write procedure with stimulation off


def make_R(world: World, tc: TrialConfig, rng):
    elec = electrode_layout(tc.n_elec)
    if tc.dead_frac > 0:
        keep = rng.permutation(tc.n_elec)[: max(1, int(round(tc.n_elec * (1 - tc.dead_frac))))]
        elec = elec[np.sort(keep)]
    return reach(world, elec, tc.radius)


def trial(world: World, seed, tc: TrialConfig, loop: LoopConfig, wc: WriteConfig) -> dict:
    rng = np.random.default_rng(seed)
    R = make_R(world, tc, rng)
    pats = np.array([smooth_pattern(world, rng, tc.ls) for _ in range(tc.p_old)])
    W0 = proj_W(pats)

    def new_target():
        if tc.target == "random":
            return rng.choice([-1, 1], world.n)
        return smooth_pattern(world, rng, tc.ls)

    targets = [new_target() for _ in range(tc.n_writes)]
    W = W0
    fids, fobs, accs = [], [], []
    for i, tgt in enumerate(targets):
        protect = np.vstack([pats] + targets[:i]) if i else pats
        W, f, fo, a = write(W, protect, R, tgt, rng, loop, wc)
        fids.append(f); fobs.append(fo); accs.append(a)

    out = {
        "new": float(np.mean([recall_ok(W, t, rng) for t in targets])),
        "first": float(recall_ok(W, targets[0], rng)),
        "old": float(np.mean([recall_ok(W, p, rng) for p in pats])),
        "fid": float(np.mean(fids)),
        "fid_obs": float(np.mean(fobs)),
        "accept": float(np.mean(accs)),
        "capture": capture_rate(W, targets[-1], rng),
        "new_before": float(recall_ok(W0, targets[0], rng)),
    }
    if tc.control:
        wrong = new_target()
        Wc, *_ = write(W0, pats, R, wrong, rng, loop, wc)
        out["ctrl"] = float(recall_ok(Wc, targets[0], rng))
    if tc.nostim:
        Wz, *_ = write(W0, pats, R, targets[0], rng, replace(loop, amp=0.0), wc)
        out["nostim"] = float(recall_ok(Wz, targets[0], rng))
    return out
