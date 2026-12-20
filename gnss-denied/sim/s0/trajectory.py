"""A smooth closed survey loop and the attitude a quad needs to fly it.

Position is a sum of sinusoids, so velocity and acceleration are exact.
Attitude comes from the force the quad must produce (gravity + acceleration +
linear air drag against a steady wind), which is what tilts a real multirotor.
"""

from dataclasses import dataclass, field
import math

import numpy as np

from frames import attitude_from_thrust

G = 9.81


@dataclass
class LoopParams:
    center: tuple = (500.0, 500.0)
    altitude_m: float = 125.0                    # above the terrain datum
    terms_x: list = field(default_factory=lambda: [(280.0, 1, 0.0), (50.0, 2, 0.7)])
    terms_y: list = field(default_factory=lambda: [(250.0, 1, math.pi / 2), (60.0, 3, 0.0)])
    terms_z: list = field(default_factory=lambda: [(5.0, 2, 0.3)])
    mean_speed_mps: float = 10.0
    drag_per_s: float = 0.3                      # linear drag / mass
    wind_mps: tuple = (2.0, -2.0)


def _eval(terms, w, t, order):
    total = 0.0
    for amp, k, phase in terms:
        total += amp * (k * w) ** order * math.sin(k * w * t + phase + order * math.pi / 2)
    return total


class Loop:
    def __init__(self, p: LoopParams):
        self.p = p
        s = np.linspace(0.0, 2 * math.pi, 20001)
        dx = np.array([_eval(p.terms_x, 1.0, si, 1) for si in s])
        dy = np.array([_eval(p.terms_y, 1.0, si, 1) for si in s])
        dz = np.array([_eval(p.terms_z, 1.0, si, 1) for si in s])
        self.length_m = float(np.trapezoid(np.sqrt(dx * dx + dy * dy + dz * dz), s))
        self.period_s = self.length_m / p.mean_speed_mps
        self.w = 2 * math.pi / self.period_s

    def state(self, t: float):
        p, w = self.p, self.w
        pos = np.array([p.center[0] + _eval(p.terms_x, w, t, 0),
                        p.center[1] + _eval(p.terms_y, w, t, 0),
                        p.altitude_m + _eval(p.terms_z, w, t, 0)])
        vel = np.array([_eval(p.terms_x, w, t, 1), _eval(p.terms_y, w, t, 1), _eval(p.terms_z, w, t, 1)])
        acc = np.array([_eval(p.terms_x, w, t, 2), _eval(p.terms_y, w, t, 2), _eval(p.terms_z, w, t, 2)])
        air = vel - np.array([p.wind_mps[0], p.wind_mps[1], 0.0])
        force = acc + np.array([0.0, 0.0, G]) + p.drag_per_s * air
        yaw = math.atan2(vel[1], vel[0])
        return pos, vel, attitude_from_thrust(force, yaw)
