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


def smooth_field(world: World, rng, ls: float, k: int = 48) -> np.ndarray:
    centers = rng.random((k, 2))
    amps = rng.standard_normal(k)
    d = np.linalg.norm(world.pos[:, None, :] - centers[None, :, :], axis=2)
    return (np.exp(-(d / ls) ** 2) * amps).sum(axis=1)


def smooth_pattern(world: World, rng, ls: float, k: int = 48) -> np.ndarray:
    f = smooth_field(world, rng, ls, k)
    return np.where(f >= np.median(f), 1, -1)


def mixed_pattern(world: World, rng, ls: float, weight: float) -> np.ndarray:
    """Smooth field plus independent per-neuron noise; `weight` 1 is fully smooth, 0 is random.

    Lowering `weight` lowers the tuning correlation between neighbouring neurons, which is
    how the simulation is matched to what real recordings show.
    """
    f = smooth_field(world, rng, ls)
    f = (f - f.mean()) / (f.std() + 1e-12)
    g = weight * f + np.sqrt(1 - weight ** 2) * rng.standard_normal(world.n)
    return np.where(g >= np.median(g), 1, -1)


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
    rehearse: int = 0  # device re-stimulations of earlier written targets per accepted pairing
    lr_rehearse: float = 0.1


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


def write(W0, protect, R, tgt, rng, loop: LoopConfig, wc: WriteConfig, earlier=()):
    """Run `n_pairings` stimulation episodes toward `tgt` and apply the plasticity rule.

    `earlier` are targets this device wrote before; with `wc.rehearse > 0` (local rules
    only) each accepted pairing is followed by that many closed-loop re-stimulations of
    randomly chosen earlier targets, learned with the same rule.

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
            for _ in range(wc.rehearse if len(earlier) else 0):
                old_tgt = earlier[rng.integers(len(earlier))]
                s_r, fo_r, _ = stimulate(W, R, old_tgt, rng, loop)
                if wc.gate != "observed" or abs(fo_r) > wc.gate_thresh:
                    W = local_update(W, s_r, wc.rule, wc.lr_rehearse)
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
    smooth_weight: float = 1.0  # < 1 mixes per-neuron noise into every memory (see mixed_pattern)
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

    def memory():
        if tc.smooth_weight < 1:
            return mixed_pattern(world, rng, tc.ls, tc.smooth_weight)
        return smooth_pattern(world, rng, tc.ls)

    pats = np.array([memory() for _ in range(tc.p_old)])
    W0 = proj_W(pats)

    def new_target():
        if tc.target == "random":
            return rng.choice([-1, 1], world.n)
        return memory()

    targets = [new_target() for _ in range(tc.n_writes)]
    W = W0
    fids, fobs, accs = [], [], []
    for i, tgt in enumerate(targets):
        protect = np.vstack([pats] + targets[:i]) if i else pats
        W, f, fo, a = write(W, protect, R, tgt, rng, loop, wc, earlier=targets[:i])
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
    if tc.n_writes > 1:
        for i, t in enumerate(targets):
            out[f"w{i}"] = float(recall_ok(W, t, rng))
    return out


def sorted_units(R, rng, rec_frac: float = 0.3, k: int = 2):
    """Per electrode, the k nearest recorded neurons within reach, as spike-sorted single units."""
    n, E = R.shape
    rec = rng.random(n) < rec_frac
    units = []
    for e in range(E):
        cand = np.where(rec & (R[:, e] > np.exp(-1)))[0]
        units.append(cand[np.argsort(-R[cand, e])][:k])
    return units


@dataclass(frozen=True)
class ProbeConfig:
    cue_frac: float = 0.5  # fraction of electrodes that deliver the partial cue
    amp: float = 2.0
    cue_steps: int = 3
    free_steps: int = 20
    noise: float = 0.3
    rec_frac: float = 0.3
    read_noise: float = 0.1
    sort_error: float = 0.05  # chance a sorted unit's state is misread
    n_probes: int = 3


def probe(W, R, tgt, units, rng, pc: ProbeConfig) -> dict:
    """Test whether `tgt` is stored, using only the array, with plasticity off.

    Cue the target through a random half of the electrodes, stop stimulating, let the
    network settle, then read the other half. Pattern completion in the held-out half is
    the evidence. Returns the neighbourhood-average score (correlation with the target's
    electrode-level image), the sorted-unit score (estimated overlap on held-out units)
    and the true held-out overlap, each averaged over `n_probes` probes.
    """
    n, E = R.shape
    wts = R / (R.sum(axis=0, keepdims=True) + 1e-9)
    target_local = wts.T @ tgt
    avg, unit, true = [], [], []
    for _ in range(pc.n_probes):
        cue = rng.permutation(E) < int(round(pc.cue_frac * E))
        held = ~cue
        drive = R[:, cue] @ target_local[cue]
        drive = pc.amp * drive / (np.abs(drive).max() + 1e-9)
        s = rng.choice([-1, 1], n)
        for _ in range(pc.cue_steps):
            s = sign(W @ s + drive + pc.noise * rng.standard_normal(n))
        for _ in range(pc.free_steps):
            s = sign(W @ s)
        rec = rng.random(n) < pc.rec_frac
        wr = R * rec[:, None]
        wr = wr / (wr.sum(axis=0, keepdims=True) + 1e-9)
        obs = (wr.T @ s + pc.read_noise * rng.standard_normal(E))[held]
        tl = target_local[held]
        avg.append(float(np.corrcoef(obs, tl)[0, 1]) if np.std(obs) > 1e-12 else 0.0)
        idx = np.concatenate([units[e] for e in np.where(held)[0]] + [np.array([], int)])
        if len(idx):
            read = s[idx] * np.where(rng.random(len(idx)) < pc.sort_error, -1, 1)
            unit.append(float(np.mean(read * tgt[idx])))
        else:
            unit.append(0.0)
        near_held = (R[:, held] > np.exp(-1)).any(axis=1)
        true.append(overlap(tgt[near_held], s[near_held]) if near_held.any() else 0.0)
    return {"avg": float(np.mean(avg)), "unit": float(np.mean(unit)), "true": float(np.mean(true))}


def adaptive_write(W0, R, tgt, rng, loop: LoopConfig, wc: WriteConfig, units, pc: ProbeConfig,
                   readout: str, thresh: float, block: int = 2, max_pairings: int = 40,
                   confirm: int = 2):
    """Pair in blocks and probe after each; stop after `confirm` consecutive passes.

    Probing after every block is repeated testing, so a single lucky pass would stop the
    write early; requiring consecutive passes guards against that.
    """
    W, used, passes = W0, 0, 0
    while used < max_pairings:
        W, *_ = write(W, None, R, tgt, rng, loop, replace(wc, n_pairings=block))
        used += block
        passes = passes + 1 if probe(W, R, tgt, units, rng, pc)[readout] > thresh else 0
        if passes >= confirm:
            break
    return W, used
