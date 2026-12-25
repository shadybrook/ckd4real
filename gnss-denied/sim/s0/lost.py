"""Odometry lost (results/lost/PASS_MARKS.md, second try). A frame with odo_lost: the step into it is not valid. bridge() lays the last speed over such steps; Loss holds what estimator.run_filter knows during a loss:
matches may steer the position, the level grows as if there were none; watch() runs a test on each stretch with odometry by itself. Without a lost frame each returns what it was given, or what the test gives on the whole flight."""
import math

import numpy as np

SPEED_MPS, AGES_MPS2, STRIP_M, FROM_S, TO_S = 3.0, 0.5, 400.0, 3.0, 1.0                          # 1 sigma of the assumed speed, and what every second adds; path a strip is made of (seq_match.SeqConfig.length_m); the speed is taken 3 to 1 s before the loss


class Bridge:
    """Lays the last speed over the steps that are not valid, one frame at a time. Until the first loss the odometry passes through untouched."""

    def __init__(self):
        self.prev, self.off, self.good, self.v, self.was = None, np.zeros(2), [], np.zeros(2), False

    def ahead(self, t, x, y, lost):
        """(speed laid over a loss, offset to the odometry) as they would be after a frame at time t. Changes nothing."""
        p = self.prev
        if p is None or not lost:
            return self.v, self.off
        v = self.v
        if not self.was:
            q = [g for g in self.good if FROM_S >= p[0] - g[0] >= TO_S] or self.good[:1]; v = np.sum([g[1] for g in q], axis=0) / sum(g[2] for g in q) if q else np.zeros(2)
        return v, self.off + v * (t - p[0]) - np.array([x - p[1], y - p[2]])

    def step(self, f):
        t, x, y, lost = f["t"], f["odo_x"], f["odo_y"], bool(f.get("odo_lost")); p = self.prev
        self.v, self.off = self.ahead(t, x, y, lost)
        if p is not None:
            if not lost:
                self.good = [g for g in self.good if t - g[0] <= 2 * FROM_S] + [(t, np.array([x - p[1], y - p[2]]), t - p[0])]
            self.was = lost
        self.prev = (t, x, y)
        return dict(f, odo_x=float(x + self.off[0]), odo_y=float(y + self.off[1])) if self.off.any() else f


def bridge(frames):
    if not any(f.get("odo_lost") for f in frames):
        return frames
    b = Bridge()
    return [b.step(f) for f in frames]


class Loss:
    """One loss of the odometry. T: seconds since it began; gone: since the last match that steered; var: variance of the steered position."""

    def __init__(self, cfg, trusted, sigma):
        self.cfg, self.steer, self.T, self.gone, self.var = cfg, trusted, 0.0, 0.0, sigma ** 2

    def speed(self):
        return SPEED_MPS + AGES_MPS2 * self.T

    def step(self, dt, rival):
        """One step without odometry. Returns what the position's variance gains for the level, as if no match came."""
        before = (self.speed() * self.T) ** 2; self.T += dt; v = self.speed(); self.var += (v * (self.gone + dt)) ** 2 - (v * self.gone) ** 2; self.gone += dt
        if rival and v * self.gone > self.cfg.support_consistency_m:
            rival.trusted = []                                                   # the gap can no longer be bridged; its count of ground stays, suspects stay
        return (v * self.T) ** 2 - before

    def weigh(self, m, nu, noise, rival, history):
        """m: a match that passes the gate of quality, nu: its distance to the position, noise: its variance. Returns the share of nu the position moves by (0: not at all)."""
        c = self.cfg; far = float(nu @ nu) / (self.var + noise) >= c.chi2_gate
        near = any(m[0] - h[0] <= c.support_window_s and math.hypot((m[1] - h[1]) - (m[3] - h[3]), (m[2] - h[2]) - (m[4] - h[4])) < c.support_consistency_m for h in history); history.append(m)
        if (self.steer and far) or (rival and (rival.suspicious(m) or rival.contradicts(m))):
            if rival:
                rival.reject(m, float(np.hypot(*nu)))                            # a suspect; no story takes over without odometry
            return 0.0
        if not self.steer or (math.sqrt(self.var) > c.acquire_sigma_m and not near):
            return 0.0
        k = self.var / (self.var + noise); self.var *= 1 - k; self.gone = 0.0
        if rival:
            rival.accept(m)
        return k


def watch(test, frames, out, gates):
    if not any(f.get("odo_lost") for f in frames):
        return test(frames, out, gates)
    res, i = list(out), 0
    while i < len(frames):
        j = i
        while j < len(frames) and not frames[j].get("odo_lost"):
            j += 1
        if j > i:
            res[i:j] = test(frames[i:j], out[i:j], gates)
        i = j + 1
    return res
