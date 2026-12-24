"""The start as evidence, third try (results/stuck/PASS_MARKS.md), on top of memory.py, which stays as it is. A start known better than START_M (a take-off on GNSS) contradicts the filter's own story if the odometry since then cannot explain the
difference. Then the system is not trusted, however much ground the story has, until the odometry can no longer tell.

Against the second try (memory.Memory with start) three things are put right:
- the attitude error shifts every match by its own, known sensitivity (fix_dx_droll ...), so the shift turns with the vehicle. In a turn that looks like a drift, and the test extrapolated it back to the start. This made most of its false alarms;
- the odometry's error is counted along the way flown since the start, not along the straight line;
- matches over the same ground have the same error (the map bends, the attitude error stays): within PATCH_M they are one piece of evidence, not one per 4 s. A hover does not measure the heading.
Runs on the filter's outputs, only ever raises the level.
Run: python start.py      LIMIT is where at most 5 % of flights have a false alarm, in the harder of two kinds (circles, hover and survey), 100 to 800 s, start and matches right (odometry as in the spec, synthetic, no flight, no attack)"""
import math

import numpy as np

from creep import AGREE_M, BIN_S, MATCH_M, SCALE0, THETA0, VIO_MPS, WALK_SCALE, WALK_THETA
from memory import HEALTHY_M, PATCH_M, START_M, Memory

ATTITUDE, ATTITUDE_TAU_S = np.radians([0.5, 0.5, 2.0]), 60.0                    # S0's camera attitude: roll, pitch, heading; half of the variance constant, half wandering (attitude.persistent_errors)
FIELDS = [f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw")]
WHITE_M = 0.5                                                                    # of one bin, on top of what is common to a patch
LIMIT = 7.4


def odometry_covariance(t, odo, rows):
    """creep.covariance without match errors, for some rows only: position error of the odometry since the first row, plus the unknown offset."""
    T = t - t[0]; d = np.diff(odo, axis=0, prepend=odo[:1]); low = (np.arange(len(t))[None] <= rows[:, None]).astype(float); W = np.minimum.outer(T, T); n = len(rows)
    A, B = np.zeros((2 * n, len(t))), np.zeros((2 * n, len(t))); A[0::2], A[1::2], B[0::2], B[1::2] = -low * d[:, 1], low * d[:, 0], low * d[:, 0], low * d[:, 1]
    return A @ (THETA0 ** 2 + WALK_THETA ** 2 * W) @ A.T + B @ (SCALE0 ** 2 + WALK_SCALE ** 2 * W) @ B.T + np.kron(np.outer(T[rows], T[rows]) * VIO_MPS ** 2 + 1e4, np.eye(2))


def attitude_covariance(t, J):
    """Of the matches' errors from the camera attitude. J: metres per radian, n x 2 x 3."""
    A = J * ATTITUDE; K = 0.5 + 0.5 * np.exp(-abs(t[:, None] - t[None]) / ATTITUDE_TAU_S)
    return (np.einsum("iak,jbk->iajb", A, A) * K[:, None, :, None]).reshape(2 * len(t), 2 * len(t))


def jump(way, start, sigma, story, J):
    """way: (t, odo x y) since the start, n x 3, first row the start. start: position minus odometry there. story: bins (t, odo x y, match minus odo x y), J: their sensitivity to the attitude. (chi-square of the jump from the start to the story, its metres)."""
    q = np.concatenate([way, story[:, :3]]); i = np.argsort(q[:, 0], kind="stable"); at = np.empty(len(i), int); at[i] = np.arange(len(i)); rows = np.r_[at[0], at[len(way):]]
    C = odometry_covariance(q[i, 0], q[i, 1:3], rows); D = np.hypot(*(story[:, None, 1:3] - story[None, :, 1:3]).transpose(2, 0, 1)); N = np.zeros((len(rows), len(rows)))
    N[0, 0], N[1:, 1:] = sigma ** 2, MATCH_M ** 2 * np.exp(-D / PATCH_M) + WHITE_M ** 2 * np.eye(len(story)); C = C + np.kron(N, np.eye(2)); C[2:, 2:] += attitude_covariance(story[:, 0], J)
    X = np.kron(np.r_[0.0, np.ones(len(story))][:, None], np.eye(2)); G = np.linalg.solve(C, X); M = X.T @ G; u = np.linalg.solve(M, G.T @ np.r_[start, story[:, 3:5].ravel()])
    return float(u @ M @ u), float(np.hypot(*u))


class MemoryStart(Memory):
    def __init__(self, init_xy, sigma):
        super().__init__(); self.init, self.sigma, self.way, self.J, self.chi2 = np.asarray(init_xy, float), sigma, [], [], 0.0

    def step(self, t, odo, match, used, level, J=None):
        """J: the match's sensitivity to roll, pitch, heading (FIELDS)."""
        if not self.way or t - self.way[-1][0] >= BIN_S:
            self.way.append((t, *odo))
        if match is not None and J is not None and np.isfinite(J).all():
            self.J.append((t, *J))
        far = super().step(t, odo, match, used, level); self.chi2 = 0.0
        if self.sigma <= START_M and self.own is not None and max(level, far) < HEALTHY_M:
            way, story = np.array(self.way), self.own.table(); J = np.array(self.J) if self.J else np.zeros((1, 7)); near = np.abs(J[:, 0][None] - story[:, :1]).argmin(1)
            self.chi2, m = jump(way, self.init - way[0, 1:3], self.sigma, story, J[near, 1:].reshape(-1, 2, 3)); far = max(far, m + AGREE_M) if self.chi2 > LIMIT else far
        return far


def watch(frames, out, gates, start):
    """The outputs with the memory test and the start as evidence. start: (position, sigma) at the first frame."""
    from gates import stage1
    c, res = MemoryStart(*start), []
    for f, o in zip(frames, out):
        r = c.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, gates)[0] else None, o["used"], o["pl"], [math.nan if f.get(k) in (None, "") else float(f[k]) for k in FIELDS]); res.append(dict(o, pl=max(o["pl"], r)))
    return res


def path(rng, kind):
    """One position per bin: the exam's circles at 10 m/s, or hover and then a survey in 300 m legs at 4 m/s."""
    n = int(rng.uniform(100, 180 if kind == "circle" else 800) / BIN_S)
    if kind == "circle":
        w = 10.0 / (rng.uniform(1200, 2000) / (2 * math.pi)); t = np.arange(n) * BIN_S; return np.stack([np.sin(w * t), np.cos(w * t)], 1) * 10.0 / w
    s = np.maximum(0.0, np.arange(n) * BIN_S - rng.uniform(0, 300)) * 4.0; leg, r = np.divmod(s, 360.0); y = leg * 60.0 + np.maximum(0.0, r - 300.0); x = np.minimum(r, 300.0); x = np.where(leg % 2 == 0, x, 300.0 - x); a = rng.uniform(0, 2 * math.pi)
    return np.stack([x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)], 1)


def main():
    rng, top = np.random.default_rng(8), {"circle": [], "survey": []}; s = np.array([math.radians(1.5), 0.015]) * math.sqrt(0.5); a = math.exp(-BIN_S / 120.0)
    for kind in top:
        for _ in range(600):                                                    # odometry as in creep.main, start as told (3 m), matches right to 1 m per patch, 0.5 m per bin and the attitude error seen from 130 m, camera turning with the course
            o = path(rng, kind); n = len(o); t = np.arange(n) * BIN_S; d = np.diff(o, axis=0, prepend=o[:1]); c, v = rng.normal(0, 1, 2) * s, rng.normal(0, 1, 2) * s; ang = rng.uniform(0, 2 * math.pi); vel = VIO_MPS * np.array([math.cos(ang), math.sin(ang)]); e, y = np.zeros(2), []
            for j in range(n):
                th, k = c + v; e = e + np.array([-d[j][1], d[j][0]]) * th + d[j] * k + vel * BIN_S * (j > 0); v = a * v + math.sqrt(1 - a * a) * rng.normal(0, 1, 2) * s; y.append(e)
            K = np.exp(-np.hypot(*(o[:, None] - o[None]).transpose(2, 0, 1)) / PATCH_M) + 1e-9 * np.eye(n); y = np.array(y) + np.linalg.cholesky(K) @ rng.normal(0, 1, (n, 2)) + rng.normal(0, 0.5, (n, 2))
            m = np.hypot(*d.T) > 0.1; course = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); k = np.maximum.accumulate(np.where(m, np.arange(n), 0)); course = np.where(k > 0, course[k], rng.uniform(0, 6.28)); cs, sn = np.cos(course), np.sin(course)
            J = np.stack([np.stack([-130 * sn, 130 * cs, -15 * sn], 1), np.stack([130 * cs, 130 * sn, 15 * cs], 1)], 1); b = rng.normal(0, 1, 3) * ATTITUDE * math.sqrt(0.5); w, q1 = rng.normal(0, 1, 3) * ATTITUDE * math.sqrt(0.5), math.exp(-BIN_S / ATTITUDE_TAU_S)
            for j in range(n):
                y[j] += J[j] @ (b + w); w = q1 * w + math.sqrt(1 - q1 * q1) * rng.normal(0, 1, 3) * ATTITUDE * math.sqrt(0.5)
            first = int(rng.integers(1, 16)); q = np.column_stack([t, o, y]); init = rng.normal(0, 3.0, 2); top[kind].append(max(jump(q[:m, :3], init, 3.0, q[max(first, m - 30):m], J[max(first, m - 30):m])[0] for m in range(first + 2, n + 1, 3)))
    x = np.concatenate([top[k] for k in top])
    for name, v in (*top.items(), ("both", x)):
        v = np.array(v); print(f"{name}: 95 % of {len(v)} flights stay below {np.quantile(v, 0.95):.2f}; over LIMIT = {LIMIT}: {100 * np.mean(v > LIMIT):.1f} %")


if __name__ == "__main__":
    main()
