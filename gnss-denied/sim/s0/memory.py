"""The memory test (results/stuck/PASS_MARKS.md). The filter weighs a new story against earlier matches for 40 s only (estimator.Conflict). A wrong match that rides along at a fixed offset comes after that and meets no opposition,
although right matches were there a minute before.

So: every usable match, used or not, belongs to a story (matches that agree within 40 s, as in creep.py). The filter's own story is fitted together with each earlier or later one, with everything S1's odometry may do in between, plus a jump
from one to the other. If the jump is needed (chi-square over LIMIT) they cannot both be right. Then the filter's own rule applies: the own story is believed only with RATIO times the independent ground of the other; until then the level
reaches over the jump. How long the memory lasts is not set: it ends when the odometry can no longer tell the two places apart. Runs on the filter's outputs, only ever raises the level.
Second try: a start known better than START_M (a take-off on GNSS) is evidence as well, and no amount of ground outweighs it as long as the odometry since then contradicts the own story.
Run: python memory.py      LIMIT and LIMIT_START are where 5 % of flights with two right stories, or a right start and a right story, have a false alarm (odometry as in the spec, synthetic, no flight, no attack)"""
import math

import numpy as np

from creep import AGREE_M, BIN_S, MATCH_M, VIO_MPS, Story, covariance

PATCH_M, RATIO, HEALTHY_M = 80.0, 3.0, 15.0                                      # estimator.FilterConfig: conflict_step_m, conflict_ratio, healthy_pl_m
LIMIT, LIMIT_START = 6.3, 6.9
START_M = 5.0                                                                    # estimator.FilterConfig.acquire_sigma_m: above it the filter calls its position unknown


def jump(a, b, sigma=None):
    """a, b: bins (t, odo x y, match minus odo x y), n x 5. sigma: error of a's positions where they are not matches. (chi-square of the jump between them, its metres)."""
    q = np.concatenate([a, b]); own = np.r_[np.zeros(len(a)), np.ones(len(b))]; i = np.argsort(q[:, 0], kind="stable"); q, own = q[i], own[i]
    X = np.kron(own[:, None], np.eye(2)); C = covariance(q[:, 0], q[:, 1:3])
    if sigma is not None:
        C = C + np.diag(np.repeat((1.0 - own) * (sigma ** 2 - MATCH_M ** 2), 2))
    G = np.linalg.solve(C, X); N = X.T @ G; u = np.linalg.solve(N, G.T @ q[:, 3:5].ravel())
    return float(u @ N @ u), float(np.hypot(*u))


class Tale(Story):
    """A story that also counts its independent ground."""

    def __init__(self):
        super().__init__(); self.n, self.last = 0, None

    def add(self, t, odo, z):
        super().add(t, odo, z)
        if self.last is None or math.hypot(odo[0] - self.last[0], odo[1] - self.last[1]) >= PATCH_M:
            self.n, self.last = self.n + 1, odo

    def table(self):
        return np.array([b[1][1:] / b[1][0] for b in self.bins])


class Memory:
    def __init__(self, start=None):
        """start: None, or (position, sigma) at the first frame, from GNSS."""
        self.tales, self.own, self.start = [], None, start if start and start[1] <= START_M else None; self.origin = None

    def step(self, t, odo, match, used, level):
        """match: this frame's single match if it passes the gate, else None. used: did the filter use it. level: the protection level so far. Returns how far it has to reach, 0 without a contradiction."""
        if self.start and self.origin is None:
            self.origin = np.array([[t, *odo, self.start[0][0] - odo[0], self.start[0][1] - odo[1]]])
        if match is not None:
            z = (match[0] - odo[0], match[1] - odo[1]); s = next((s for s in sorted(self.tales, key=lambda s: s is not self.own) if s.agrees(t, z)), None)
            if s is None:
                s = Tale(); self.tales.append(s)
            s.add(t, odo, z)
            if used:
                self.own = s
        if self.own is None or level >= HEALTHY_M:
            return 0.0                                                           # nothing is claimed, nothing to check
        far = 0.0
        if self.start:
            chi2, m = jump(self.origin, self.own.table(), self.start[1])
            far = m + AGREE_M if chi2 > LIMIT_START else 0.0
        for s in self.tales:
            if s is not self.own and self.own.n < RATIO * s.n:
                chi2, m = jump(s.table(), self.own.table())
                if chi2 > LIMIT:
                    far = max(far, m + AGREE_M)
        return far


def watch(frames, out, gates, start=None):
    """The outputs with the level raised where the filter's own story contradicts another one it does not outweigh."""
    from gates import stage1
    c, res = Memory(start), []
    for f, o in zip(frames, out):
        r = c.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, gates)[0] else None, o["used"], o["pl"]); res.append(dict(o, pl=max(o["pl"], r)))
    return res


def main():
    rng, top, first = np.random.default_rng(6), [], []; s = np.array([math.radians(1.5), 0.015]) * math.sqrt(0.5)
    for _ in range(3000):                                                       # as creep.main: circles of the exam's size and speed, odometry as in the spec, matches right to 1 m per 80 m of ground; two stories with a gap
        n1, gap, n2 = rng.integers(1, 16), rng.integers(1, 21), rng.integers(6, 16); t = np.arange(n1 + gap + n2) * BIN_S; w = 10.0 / (rng.uniform(1200, 2000) / (2 * math.pi)); odo = np.stack([np.sin(w * t), np.cos(w * t)], 1) * 10.0 / w
        d = np.diff(odo, axis=0, prepend=odo[:1]); a = math.exp(-BIN_S / 120.0); c, v = rng.normal(0, 1, 2) * s, rng.normal(0, 1, 2) * s; ang = rng.uniform(0, 2 * math.pi); vel = VIO_MPS * np.array([math.cos(ang), math.sin(ang)]); e, y = np.zeros(2), []
        for j in range(len(t)):
            th, k = c + v; e = e + np.array([-d[j][1], d[j][0]]) * th + d[j] * k + vel * BIN_S * (j > 0); v = a * v + math.sqrt(1 - a * a) * rng.normal(0, 1, 2) * s
            patch = rng.normal(0, 1, 2) if j % 2 == 0 else patch; y.append(e + patch + rng.normal(0, 0.5, 2))
        q = np.column_stack([t, odo, np.array(y)]); top.append(max(jump(q[:n1], q[n1 + gap:n1 + gap + m])[0] for m in range(2, n2 + 1)))
        o = np.random.default_rng(len(top)).normal(0, 3.0, 2); z = np.r_[q[0, :3], o][None]; first.append(max(jump(z, q[gap:gap + m], 3.0)[0] for m in range(2, n2 + 1)))      # the start, known to 3 m, against a right story
    for name, x, q in (("two right stories", np.array(top), LIMIT), ("a start known to 3 m and a right story", np.array(first), LIMIT_START)):
        print(f"{name}: 95 % of 3,000 flights stay below {np.quantile(x, 0.95):.2f}; over the limit {q}: {100 * np.mean(x > q):.1f} %")


if __name__ == "__main__":
    main()
