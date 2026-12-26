"""How a decision is handed to PX4. On top of moving.py or wires.py, for a drone that leans to steer. What is decided stays; only how fast the command walks there is set here.

1. Speeding up gently: a drone that speeds up as hard as it can leans 30 deg, and a camera fixed to it then looks at the ground: what flies at the drone's own height lies on the upper edge of the picture or
   above it. So a higher speed is handed on no faster than CALM m/s2.
2. No command further than LEAD from the velocity the drone has. PX4 turns the difference times MPC_XY_VEL_P_ACC (4) into an acceleration and can give 5.7 m/s2 at 30 deg. What is asked beyond that only winds
   its integrator up the other way (its anti-windup), and half a second later the drone swings back at 1 m/s and more though it is told to stand still. LEAD = 5.7 / 4.
Braking, turning and dodging are not slowed down. Both only where the way so changed is free as well; else the decision that was checked is flown."""
import numpy as np

from moving import Avoid2
from wires import Avoid3

CALM, LEAD = 2.0, 1.4


class _Gentle:
    def command(self, want, ok=True):
        v, yaw = super().command(want, ok); u = self.v - self.err; c = np.asarray(v, float) - self.err; dt = min(self.t - getattr(self, "told", self.t), 0.2); self.told = self.t; o = getattr(self, "out", u); self.out = c
        if not ok:
            return v, yaw
        if self.dodge[0] != self.t and np.hypot(*c[:2]) > np.hypot(*u[:2]) + 0.1:
            o = o if np.hypot(*(o - u)[:2]) < 1.0 else u; d = (c - o)[:2]; g = np.r_[o[:2] + d * min(1.0, CALM * dt / max(float(np.hypot(*d)), 1e-9)), c[2]]
            if self.allowed(g[None])[0]:
                self.out = g; return self.err + g, yaw
        d = (c - u)[:2]; n = float(np.hypot(*d))
        if n > LEAD:
            g = np.r_[u[:2] + d * LEAD / n, c[2]]
            if self.allowed(g[None])[0]:
                self.out = g; return self.err + g, yaw
        return v, yaw


class Gentle2(_Gentle, Avoid2):
    pass


class Gentle3(_Gentle, Avoid3):
    pass
