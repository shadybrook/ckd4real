"""The weather and camera faults of our Indian flights (sim/s0/realism.py, draws of india_real.py and india_live.py) in pictures taken from PX4's flight as it happens: blur from the vehicle's true motion,
delay between picture and attitude, light, haze, cloud shadow, water, drops, lens, noise. The simulated wind is steady; gusts are not in PX4's simulator."""
import math

import numpy as np

import india_live as L                                                           # first: thread limits, paths
import realism
import run_s0
from collections import deque


class LiveWeather:
    """Stands in for realism.WeatherLoop: where the camera really was at any moment of the last second."""

    def __init__(self, level, k):
        self.q, self.k, self.level, self.past, self.t_last = L.draw(level, k), k, level, deque(maxlen=60), 0.0; self.spec = dict(realism.SPEC, **{x: v for x, v in self.q.items() if x in L.R.PICTURE})
        self.spec["wind_mps"] = 0.0; self.delay_s = self.q.get("delay_ms", 0.0) / 1000 + self.spec["exposure_ms"] / 2000 + self.spec["rolling_us_per_line"] * 240e-6      # mid-exposure lies in the past, so that both ends of the exposure are known
        realism._now.clear(); realism._now.update(spec=self.spec, k=k, log=[], loop=self)

    def saw(self, t, p, r):
        if not self.past or t > self.past[-1][0]:
            self.past.append((t, np.array(p, float), np.array(r, float)))

    def _state(self, t):
        q = self.past; i = max(1, min(len(q) - 1, sum(x[0] <= t for x in q))); (t0, p0, r0), (t1, p1, r1) = q[i - 1], q[i]; w = (t - t0) / (t1 - t0)      # under 0 or over 1: straight on
        return p0 + w * (p1 - p0), (p1 - p0) / (t1 - t0), r0 @ realism._rot(w * realism._rotvec(r0.T @ r1))

    def baro_m(self, t):
        return self.q.get("baro_drift_m", 0.0) * math.sin(2 * math.pi * t / 300 + self.q["phase"])

    def shoot(self, site, cam, t, rng):
        self.t_last = t - self.delay_s; c, _, r = self._state(self.t_last); img, info = realism.render_frame(site.world_tex, site.world_dem, cam, c, r, rng=rng, step_m=run_s0.REAL_RAY_STEP_M)
        if info["max_abs_residual_m"] > 0.01:
            raise RuntimeError("render residual over 1 cm")
        return img
