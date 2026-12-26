"""Notices sooner that something moves, on top of gentle.py and wires.py. For PX4, which needs about a second to get out of the way.

A depth camera knows the direction to a thing far better than its distance: at 10 m 5 cm against 25. moving.py takes the larger for all directions, so a thing that crosses is taken for moving only after 0.6 s and more.
Here each reading counts in every direction for what it is worth there: the straight line through the last places is fitted with that, and a thing moves if the speed found is SURE times its own uncertainty.
While something moves, and TRAFFIC_S after that, it flies no faster than TRAFFIC_MPS: in practice with PX4 17 of 280 worlds ended in a hit from 5 m/s on, 6 of 320 below.
A thing that has left the picture is counted on for 4 s instead of 1.5, with 0.3 m more room for every second it was not seen: in two of nine hits it was known, forgotten, and still on its way.
What counts as proven (painted over, forgotten in the memory) is judged as strictly as before. Things are followed from FAR on instead of 12 m."""
import math

import numpy as np

from gentle import Gentle3
from layer import FX, NOISE
from moving import LAST_S, SLOWEST, Thing

SURE, FAR, PIXEL = 3.0, 15.0, 0.15                                               # PIXEL: how well the middle of a thing is known, in picture points
TRAFFIC_MPS, TRAFFIC_S = 5.0, 5.0


class Quick(Thing):
    def __init__(self, t, c, r, s):
        super().__init__(t, c, r, s); self.info = []

    def add(self, t, c, r, s):
        super().add(t, c, r, s); e = c - self.eye; z = max(float(np.linalg.norm(e)), 0.5); e = e / z; a, b = 1 / (0.03 + PIXEL * z / FX) ** 2, 1 / s ** 2
        self.info = [q for q in self.info if t - q[0] <= LAST_S] + [(t, c, a * np.eye(3) + (b - a) * np.outer(e, e))]; T = np.array([q[0] for q in self.info])
        if len(T) < 4 or T[-1] - T[0] < 0.2:
            return
        W = np.array([q[2] for q in self.info]); C = np.array([q[1] for q in self.info]); t0 = T.mean(); T = T - t0; A = np.zeros((6, 6)); A[:3, :3] = W.sum(0); A[:3, 3:] = A[3:, :3] = (T[:, None, None] * W).sum(0); A[3:, 3:] = (T[:, None, None] ** 2 * W).sum(0) + np.eye(3) * 0.1; y = np.einsum("nij,nj->ni", W, C); P = np.linalg.inv(A); x = P @ np.r_[y.sum(0), (T[:, None] * y).sum(0)]
        self.c0, self.v, self.t0 = x[:3], x[3:], t0; h = self.v[:2]; self.sharp = math.sqrt(max(float(h @ np.linalg.solve(P[3:5, 3:5], h)), 0)); self.sure = float(np.hypot(*h)) >= SLOWEST and self.sharp >= SURE


class Quick3(Gentle3):
    Thing, far, keep, blur, seen_moving, wires = Quick, FAR, 4.0, 0.3, -99.0, False

    def command(self, want, ok=True):
        if any(x.moves() for x in self.things):
            self.seen_moving = self.t
        want = np.asarray(want, float); n = float(np.hypot(*want[:2]))
        if (self.wires or self.t - self.seen_moving < TRAFFIC_S) and n > TRAFFIC_MPS:
            want = want * np.array([TRAFFIC_MPS / n, TRAFFIC_MPS / n, 1.0])
        return super().command(want, ok)


class Low3(Quick3):
    """For flight where wires can hang: never faster than TRAFFIC_MPS. In practice a wire of which the camera reports 30 % of the points was known about 7 m ahead, and at 5.7 and 6.3 m/s that was too late by 3 and 8 cm. By the layer's own reckoning the drone stops within 5.6 m from 6 m/s, 3.9 m from 5."""
    wires = True
