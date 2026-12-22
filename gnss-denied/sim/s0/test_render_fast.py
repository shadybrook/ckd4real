"""The step-skipping ray march must equal the plain march bit for bit, on easy and steep terrain.

Run: python test_render_fast.py
"""
import time

import cv2
import numpy as np

import run_s0
from frames import Camera
from render import _dem_range, pixel_grid, raycast
from sites import GauntletSite
from trajectory import Loop, LoopParams


def plain(dem, c_w, d_w, step, bisections=20):
    dz = d_w[..., 2].astype(np.float64)
    zmin, zmax = _dem_range(dem)
    dxy = np.hypot(d_w[..., 0], d_w[..., 1]).astype(np.float64)
    t0, t1 = (c_w[2] - zmax) / (-dz), (c_w[2] - zmin) / (-dz)
    n = max(1, int(np.ceil(float(((t1 - t0) * dxy).max()) / step)))
    dt = (t1 - t0) / n

    def f(t):
        return c_w[2] + t * dz - dem.sample((c_w[0] + t * d_w[..., 0]).astype(np.float32),
                                            (c_w[1] + t * d_w[..., 1]).astype(np.float32))
    lo, hi, found, prev = t0.copy(), t1.copy(), np.zeros(dz.shape, bool), t0.copy()
    for k in range(1, n + 1):
        t = t0 + k * dt
        below = (f(t) <= 0) & ~found
        lo[below], hi[below] = prev[below], t[below]
        found |= below
        prev = t
        if found.all():
            break
    for _ in range(bisections):
        mid = 0.5 * (lo + hi)
        below = f(mid) <= 0
        hi, lo = np.where(below, mid, hi), np.where(below, lo, mid)
    t = 0.5 * (lo + hi)
    return ((c_w[0] + t * d_w[..., 0]).astype(np.float32), (c_w[1] + t * d_w[..., 1]).astype(np.float32),
            (c_w[2] + t * dz).astype(np.float32))


def main():
    cv2.setNumThreads(1)
    cam = Camera(); u, v = pixel_grid(cam)
    for name, times in (("rocky_mountain", (5, 95)), ("idaho_conifer", (40, 130)), ("kelso_dunes", (10, 60, 110)),
                        ("badlands", (30, 150)), ("bonneville", (20, 80)), ("chandler", (0, 70))):
        s = GauntletSite(name)
        loop = Loop(LoopParams(altitude_m=float(s.world_dem.data.max()) + run_s0.AGL_OVER_HIGHEST_M))
        a_s = b_s = 0.0
        for t in times:
            p, _, r = loop.state(float(t)); d = cam.rays_world(r, u, v).astype(np.float32)
            q = time.perf_counter(); a = plain(s.world_dem, p, d, 1.0); a_s += time.perf_counter() - q
            q = time.perf_counter(); b = raycast(s.world_dem, p, d, step_m=1.0); b_s += time.perf_counter() - q
            assert all(np.array_equal(x, y) for x, y in zip(a, b)), f"{name} t={t}: differs from the plain march"
        print(f"  ok: {name}: identical, {a_s / len(times):.2f} s -> {b_s / len(times):.2f} s per frame", flush=True)
    print("FAST RENDER CHECK PASSED")


if __name__ == "__main__":
    main()
