"""Speeding up gently, so that the camera keeps looking ahead. On top of moving.py or wires.py, for a drone that leans to steer.

A drone that speeds up as hard as it can leans 30 deg, and a camera fixed to it then looks at the ground: what flies at the drone's own height lies on the upper edge of the picture or above it. So the wanted
speed is handed on no faster than CALM m/s2. Braking, turning and dodging are handed on at once, and so is everything if the slower way were not free (then the decision that was checked is flown)."""
import numpy as np

from moving import Avoid2
from wires import Avoid3

CALM = 2.0


class _Gentle:
    calm = CALM

    def command(self, want, ok=True):
        v, yaw = super().command(want, ok); u = self.v - self.err; c = np.asarray(v, float) - self.err; dt = min(self.t - getattr(self, "told", self.t), 0.2); self.told = self.t; o = getattr(self, "out", u)
        if not ok or self.dodge[0] == self.t or np.hypot(*c[:2]) <= np.hypot(*u[:2]) + 0.1:
            self.out = c; return v, yaw
        o = o if np.hypot(*(o - u)[:2]) < 1.0 else u; d = (c - o)[:2]; n = float(np.hypot(*d)); g = np.r_[o[:2] + d * min(1.0, self.calm * dt / max(n, 1e-9)), c[2]]
        self.out = g if self.allowed(g[None])[0] else c; return self.err + self.out, yaw


class Gentle2(_Gentle, Avoid2):
    pass


class Gentle3(_Gentle, Avoid3):
    pass
