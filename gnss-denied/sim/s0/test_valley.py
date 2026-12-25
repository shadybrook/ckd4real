"""Flying below a summit nearby: valley.careful against the renderer's own march, and the front end, which must answer "no match" and never stop. Usage: python test_valley.py"""
import sys
from pathlib import Path

import cv2
import numpy as np

import navfix
import render
from world import Layer

sys.path.append(str(Path(__file__).resolve().parents[2] / "px4"))
original = render.raycast
import chain                                                                     # noqa: E402  wraps navfix.raycast
import valley                                                                    # noqa: E402

rng = np.random.default_rng(5); n, res = 500, 2.0
raw = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 25); dem = Layer(((raw - raw.min()) / (raw.max() - raw.min()) * 400).astype(np.float32), res)          # hills of 400 m
top = float(dem.data.max()); rays = np.stack([*np.meshgrid(np.linspace(-0.55, 0.55, 40), np.linspace(-0.4, 0.4, 30)), -np.ones((30, 40))], -1).astype(np.float32)

worst = 0.0
for _ in range(20):                                                              # above every summit: both ways must agree
    c = np.array([*rng.uniform(300, 700, 2), top + rng.uniform(5, 80)]); a = original(dem, c, rays); b = valley.careful(dem, c, *(rays[..., i].astype(np.float64) for i in (0, 1)), -rays[..., 2].astype(np.float64), valley.steepest(dem)); worst = max(worst, float(np.max(np.hypot(a[0] - b[0], a[1] - b[1]))))
assert worst < 0.01, worst
low = bad = 0
while low < 20:                                                                  # below a summit: the first ground along the ray, by a walk in steps of 5 cm
    x, y = rng.uniform(300, 700, 2); c = np.array([x, y, float(dem.sample(np.float32([x]), np.float32([y]))[0]) + 100.0])
    if c[2] > top - 20:
        continue
    low += 1; r = rays[::29, ::13]; X, Y, Z, e = navfix.raycast(dem, c, r); t = np.arange(0, 900, 0.05)
    try:
        original(dem, c, r); raise SystemExit("the original should have refused")
    except ValueError:
        pass
    for i in np.ndindex(r.shape[:2]):
        h = c[2] - t - dem.sample((c[0] + t * r[i][0]).astype(np.float32), (c[1] + t * r[i][1]).astype(np.float32)); k = int(np.flatnonzero(h <= 0)[0]); bad += abs((c[2] - Z[i]) - t[k]) > 0.06
assert bad == 0, bad


class Site:
    name = "none"; map_tex = Layer(np.clip(0.5 + 0.2 * cv2.GaussianBlur(rng.normal(0, 1, (1600, 1600)).astype(np.float32), (0, 0), 2) * 8, 0, 1).astype(np.float32), 0.6); map_dem = dem


class Open:
    ok, stable = [True], staticmethod(lambda *a: True)


chain.StableGround = lambda name: Open(); front = chain.FrontEnd(Site()); img = rng.uniform(0, 255, (480, 640)).astype(np.float32); x, y = 480.0, 480.0; g = float(dem.sample(np.float32([x]), np.float32([y]))[0])
f = front.fix(img, np.array([x, y, g - 30.0]), np.eye(3)); assert f["v2_reason"] == "no_ground_point" and f["v2_est_x"] is None, f                                                          # the believed place is inside the hill
f = front.fix(img, np.array([x, y, g + 100.0]), np.eye(3)); assert f["v2_reason"] != "no_ground_point", f
print(f"valley: ok (above the summits both ways agree within {1000 * worst:.1f} mm; 20 places below a summit right; inside a hill: no match, no stop)")
