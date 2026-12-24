"""Weak matches as witnesses, V1 (results/witness/PASS_MARKS.md): matches the gate throws away may take trust away from the filter's position, never give it.

Runs beside the filter on its outputs: position, used matches and alarms stay as they are, the protection level is never lower. All constants are the filter's own or S1's odometry."""
import math

import numpy as np

AGREE_M, WINDOW_S, SPREAD_M, EARLIER, DRIFT = 6.0, 40.0, 80.0, 3, 0.03


def weak(f, gates):
    """A match with a position and signal above the noise that the gate refuses."""
    from gates import stage1
    return not f.get("v2_reason") and f.get("v2_est_x") is not None and f["v2_raw_std"] >= gates.noise_floor_dn and not stage1(f, gates)[0]


class Witness:
    def __init__(self):
        self.looks, self.rival, self.path, self.odo = [], None, 0.0, None

    def votes(self, offset):
        """Weak matches of the window that put the drone at odometry + offset: how many, and over how much flight."""
        p = [q[2] for q in self.looks if math.hypot(q[1][0] - offset[0], q[1][1] - offset[1]) < AGREE_M]
        return len(p), (max(p) - min(p)) if p else 0.0

    def step(self, t, odo, est, match):
        """match: position of this frame's weak match or None. Returns how far the level has to reach, 0 without a rival story."""
        odo = np.asarray(odo, float); self.path += 0.0 if self.odo is None else float(np.hypot(*(odo - self.odo))); self.odo = odo; own = np.asarray(est, float) - odo
        self.looks = [q for q in self.looks if t - q[0] <= WINDOW_S]
        if match is not None:
            z = np.asarray(match, float) - odo; self.looks.append((t, z, self.path)); n, spread = self.votes(z); m, mine = self.votes(own)
            if n > EARLIER and spread >= SPREAD_M and n > m and np.hypot(*(z - own)) >= AGREE_M:
                self.rival = (np.mean([q[1] for q in self.looks if np.hypot(*(q[1] - z)) < AGREE_M], axis=0), self.path)
            elif m > EARLIER and mine >= SPREAD_M and m >= n:
                self.rival = None
        if self.rival is None:
            return 0.0
        return max(0.0, float(np.hypot(*(self.rival[0] - own))) + AGREE_M - DRIFT * (self.path - self.rival[1]))


def watch(frames, out, gates):
    """The filter's outputs with the level raised where weak matches tell another story."""
    w, res = Witness(), []
    for f, o in zip(frames, out):
        r = w.step(f["t"], (f["odo_x"], f["odo_y"]), (o["est_x"], o["est_y"]), (f["v2_est_x"], f["v2_est_y"]) if weak(f, gates) else None); res.append(dict(o, pl=max(o["pl"], r)))
    return res
