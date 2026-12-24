"""The creep test (results/creep/PASS_MARKS.md). A wrong match that creeps away can be taken for a heading and scale error of the odometry only as long as the vehicle flies straight. In a turn that error
would have to swing, and S1's odometry (1.5 %, 1.5 deg, half of the variance wandering with 120 s) seldom does.

So: matches that agree with each other form a story. Its matches minus odometry are fitted with everything the odometry may do (unknown start, heading and scale error, their wander, a constant velocity error,
match noise) plus a steady creep since the story began. If the creep is needed (chi-square over LIMIT), the system is not trusted. Like the witnesses this runs on the filter's outputs: it only ever raises the level.
Run: python creep.py      false alarms with odometry as in the spec; LIMIT is where 5 % of flights have one within 120 s (synthetic, no flight, no attack)"""
import math

import numpy as np

BIN_S, WINDOW_S, AGREE_M, AGREE_S, MIN_S = 4.0, 120.0, 6.0, 40.0, 20.0
THETA0, SCALE0 = math.radians(2.0), 0.03                                         # what the filter assumes before any match (estimator.FilterConfig)
WALK_THETA, WALK_SCALE, VIO_MPS, MATCH_M = math.radians(0.137), 0.00137, 0.05, 1.5   # S1's wander per square root of a second, S1's velocity error, one bin of matches
LIMIT = 6.9


def covariance(t, odo):
    """Of matches minus odometry, n bins x 2 axes, without a creep."""
    n, T = len(t), t - t[0]; d = np.diff(odo, axis=0, prepend=odo[:1]); low = np.tril(np.ones((n, n))); W = np.minimum.outer(T, T); one = np.ones((n, n))
    A, B = np.zeros((2 * n, n)), np.zeros((2 * n, n)); A[0::2], A[1::2], B[0::2], B[1::2] = -low * d[:, 1], low * d[:, 0], low * d[:, 0], low * d[:, 1]
    return A @ (THETA0 ** 2 + WALK_THETA ** 2 * W) @ A.T + B @ (SCALE0 ** 2 + WALK_SCALE ** 2 * W) @ B.T + np.kron(np.outer(T, T) * VIO_MPS ** 2 + 1e4 * one, np.eye(2)) + np.eye(2 * n) * MATCH_M ** 2


def creep(t, odo, y):
    """(chi-square of the creep, metres crept since the first bin). t: n, odo and y (match minus odometry): n x 2."""
    X = np.kron((t - t[0])[:, None], np.eye(2)); G = np.linalg.solve(covariance(t, odo), X); N = X.T @ G; u = np.linalg.solve(N, G.T @ y.ravel())
    return float(u @ N @ u), float(np.hypot(*u)) * float(t[-1] - t[0])


class Story:
    def __init__(self):
        self.recent, self.bins = [], []                                         # bins: [count, sum of t, odo (2), match minus odo (2)], and their number in time

    def agrees(self, t, z):
        self.recent = [q for q in self.recent if t - q[0] <= AGREE_S]
        return any(math.hypot(z[0] - q[1], z[1] - q[2]) < AGREE_M for q in self.recent)

    def add(self, t, odo, z):
        self.recent.append((t, *z)); k = int(t // BIN_S)
        if not self.bins or self.bins[-1][0] != k:
            self.bins = [b for b in self.bins if t - b[0] * BIN_S <= WINDOW_S] + [(k, np.zeros(6))]
        self.bins[-1][1][:] += (1.0, t, *odo, *z)

    def test(self):
        q = np.array([b[1][1:] / b[1][0] for b in self.bins])
        return creep(q[:, 0], q[:, 1:3], q[:, 3:5]) if len(q) >= 4 and q[-1, 0] - q[0, 0] >= MIN_S else (0.0, 0.0)


class CreepTest:
    def __init__(self):
        self.stories, self.own, self.reach, self.stat = [], None, 0.0, 0.0

    def step(self, t, odo, match, used):
        """match: this frame's single match if it passes the gate, else None. used: did the filter use it. Returns how far the level has to reach, 0 without a creep."""
        if match is None:
            return self.reach                                                   # nothing new: what was found stays
        z = (match[0] - odo[0], match[1] - odo[1]); s = next((s for s in sorted(self.stories, key=lambda s: s is not self.own) if s.agrees(t, z)), None)
        if s is None:
            s = Story(); self.stories.append(s)
        s.add(t, odo, z); self.stories = [q for q in self.stories if q is s or q is self.own or q.recent]
        if used:
            self.own = s
        if s is self.own:
            self.stat, far = s.test(); self.reach = far + AGREE_M if self.stat > LIMIT else 0.0
        return self.reach


def watch(frames, out, gates):
    """The outputs with the level raised where the filter's own story creeps."""
    from gates import stage1
    c, res = CreepTest(), []
    for f, o in zip(frames, out):
        r = c.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, gates)[0] else None, o["used"]); res.append(dict(o, pl=max(o["pl"], r)))
    return res


def main():
    rng, far = np.random.default_rng(5), []; s = np.array([math.radians(1.5), 0.015]) * math.sqrt(0.5)
    for _ in range(2000):                                                       # circles of the exam's size and speed (10 m/s, 1.2 to 2 km round), everything as in the spec, every match right to 1 m per 80 m of ground
        t = np.arange(0, WINDOW_S + 1, BIN_S); w = 10.0 / (rng.uniform(1200, 2000) / (2 * math.pi)); odo = np.stack([np.sin(w * t), np.cos(w * t)], 1) * 10.0 / w; d = np.diff(odo, axis=0, prepend=odo[:1])
        a = math.exp(-BIN_S / 120.0); c, v = rng.normal(0, 1, 2) * s, rng.normal(0, 1, 2) * s; ang = rng.uniform(0, 2 * math.pi); vel = VIO_MPS * np.array([math.cos(ang), math.sin(ang)]); e, y = np.zeros(2), []
        for j in range(len(t)):
            th, k = c + v; e = e + np.array([-d[j][1], d[j][0]]) * th + d[j] * k + vel * BIN_S * (j > 0); v = a * v + math.sqrt(1 - a * a) * rng.normal(0, 1, 2) * s
            patch = rng.normal(0, 1, 2) if j % 2 == 0 else patch; y.append(e + patch + rng.normal(0, 0.5, 2))
        y = np.array(y); far.append(max(creep(t[:n], odo[:n], y[:n])[0] for n in range(6, len(t) + 1)))
    far = np.array(far); print(f"95 % of 2,000 flights stay below {np.quantile(far, 0.95):.2f}; over LIMIT = {LIMIT}: {100 * np.mean(far > LIMIT):.1f} %")


if __name__ == "__main__":
    main()
