"""Closed-loop write test, as given in section 11 of the simulation plan.

64 virtual electrodes, smooth memory patterns, orthogonal write rule. Stores six
memories with the projection rule, drives a new smooth pattern through a blurry
electrode array while a feedback loop corrects errors, writes it with an update
projected away from the old memories, and tests recall, interference and a
wrong-pattern control. Realism knobs (read noise, delay, blanking, stimulation
artifact) are arguments of the closed-loop function, all off by default.

All results from this script are SIMULATION results, not real-brain results.
"""
import numpy as np

rng = np.random.default_rng(12)
N = 400  # neurons
P_OLD = 6  # memories stored before the write
pos = rng.random((N, 2))  # neuron positions in a unit square


def smooth_pattern(ls):
    # Spatially smooth +/-1 pattern: sum of random Gaussian blobs, thresholded at the median
    k = 48
    centers = rng.random((k, 2)); amps = rng.standard_normal(k)
    d = np.linalg.norm(pos[:, None, :] - centers[None, :, :], axis=2)
    f = (np.exp(-(d / ls) ** 2) * amps).sum(axis=1)
    return np.where(f >= np.median(f), 1, -1)


def settle(W, s, steps=20):
    for _ in range(steps):
        s = np.where(W @ s >= 0, 1, -1)
    return s


def recall_ok(W, pat, corrupt=0.3):
    # Cue with 30% of neurons flipped; success if the network settles within 0.9 overlap
    s = pat.copy()
    flip = rng.choice(N, int(corrupt * N), replace=False)
    s[flip] *= -1
    return (pat @ settle(W, s) / N) > 0.9


def proj_W(pats):
    # Projection (pseudoinverse) rule: stores correlated smooth patterns reliably
    W = pats.T @ np.linalg.pinv(pats.T)
    np.fill_diagonal(W, 0)
    return W


def electrode_layout(n):
    k = int(np.ceil(np.sqrt(n))); g = (np.arange(k) + 0.5) / k
    return np.array([(x, y) for x in g for y in g])[:n]


def reach(elec, radius):
    # N x E matrix: Gaussian falloff of each electrode's influence on each neuron
    d = np.linalg.norm(pos[:, None, :] - elec[None, :, :], axis=2)
    return np.exp(-(d / radius) ** 2)


def closed_loop_state(W0, R, tgt, amp=2.0, noise=0.3, rec_frac=0.3, n_iter=12, gain=0.5,
                      read_noise=0.1, delay=0, blank_prob=0.0, artifact=0.0):
    # Each electrode sees only the average of a recorded subset of nearby neurons,
    # compares it with the target's local average, and integrates the error into its command.
    E = R.shape[1]
    wts = R / (R.sum(axis=0, keepdims=True) + 1e-9)
    target_local = wts.T @ tgt
    cmd = np.zeros(E)
    s = rng.choice([-1, 1], N)
    rec_mask = rng.random(N) < rec_frac
    wr = R * rec_mask[:, None]; wr = wr / (wr.sum(axis=0, keepdims=True) + 1e-9)
    history, last_obs = [], np.zeros(E)
    for _ in range(n_iter):
        history.append(wr.T @ s)
        seen = history[-1 - delay] if len(history) > delay else np.zeros(E)
        obs = seen + read_noise * rng.standard_normal(E)
        obs = obs + artifact * np.tanh(cmd)  # stimulation leaks into the recording
        if rng.random() < blank_prob:  # recording lost this cycle
            obs = last_obs
        last_obs = obs
        cmd = np.clip(cmd + gain * (target_local - obs), -1.5, 1.5)
        drive = R @ cmd
        drive = amp * drive / (np.abs(drive).max() + 1e-9)
        for _ in range(2):
            s = np.where(W0 @ s + drive + noise * rng.standard_normal(N) >= 0, 1, -1)
    return s


def orth_write(W0, pats, states, lr=0.5):
    # Delta-rule update whose input is projected off the old-memory subspace,
    # so the write cannot overwrite directions the old memories use.
    W = W0.copy()
    if not states:
        return W
    Q, _ = np.linalg.qr(pats.T)
    for s in states:
        s_perp = s - Q @ (Q.T @ s)
        err = s - W @ s
        W += lr * np.outer(err, s_perp) / (s_perp @ s_perp + 1e-9)
    np.fill_diagonal(W, 0)
    return W


def trial(R, ls, n_pairings=20, gate=0.3, **kw):
    pats = np.array([smooth_pattern(ls) for _ in range(P_OLD)])
    W0 = proj_W(pats)
    new, wrong = smooth_pattern(ls), smooth_pattern(ls)

    def collect(tgt):
        out, fids = [], []
        for _ in range(n_pairings):
            s = closed_loop_state(W0, R, tgt, **kw)
            c = (tgt @ s) / N
            fids.append(abs(c))
            if abs(c) > gate:  # gate: only learn from target-like activity
                out.append(s * np.sign(c))
        return out, np.mean(fids)

    sn, fid = collect(new)
    sw, _ = collect(wrong)  # control: write a different pattern
    Wn, Wc = orth_write(W0, pats, sn), orth_write(W0, pats, sw)
    return (recall_ok(Wn, new),  # new memory recalled
            np.mean([recall_ok(Wn, p) for p in pats]),  # old memories kept
            recall_ok(Wc, new),  # control
            fid)  # array fidelity to target


def sweep(label, n_elec=64, radius=0.1, ls=0.30, trials=100, **kw):
    R = reach(electrode_layout(n_elec), radius)
    out = np.array([trial(R, ls, **kw) for _ in range(trials)], dtype=float)
    m = out.mean(axis=0); se = out[:, 0].std() / np.sqrt(trials)
    print(f"{label:34s} new {m[0]:.2f} (+/-{se:.2f}) | old {m[1]:.2f} | ctrl {m[2]:.2f} | fid {m[3]:.2f}")


if __name__ == "__main__":
    sweep("baseline (ideal loop)")
    for rn in [0.3, 0.6, 1.0]:
        sweep(f"readout noise {rn}", read_noise=rn)
    for d in [1, 2, 4]:
        sweep(f"delay {d} cycles", delay=d)
    for bp in [0.3, 0.6]:
        sweep(f"blanking prob {bp}", blank_prob=bp)
    for a in [0.5, 1.0, 2.0]:
        sweep(f"stim artifact {a}", artifact=a)
