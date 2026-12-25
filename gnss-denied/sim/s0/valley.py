"""Rays from a drone that is lower than a summit nearby. render.raycast refuses that case, so until 2026-12-25 the flying software stopped with an error in a valley (found over the first mountain area, results/india_wide/)."""
import math

import numpy as np

import render


def careful(dem, c_w, dx, dy, dz, steep, least=0.05):
    """For a drone lower than a summit nearby (the original refuses that). The height above the ground falls by at most dz + steep * |dxy| per unit of t, so a step of height / that rate
    can never pass the first place where the ray meets the ground. Steps are at least 5 cm long (the grid's cells are 0.6 m or more); the first step below the ground is then halved."""
    shape = dz.shape; dx, dy, dz = dx.ravel(), dy.ravel(), dz.ravel(); size = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2); rate = dz + steep * np.hypot(dx, dy); lo, hi = np.zeros_like(dz), np.full_like(dz, np.nan); act = np.arange(dz.size); w = shape[-1]

    def above(t, i):
        pad = -len(i) % w; h = dem.sample(np.pad((c_w[0] + t * dx[i]).astype(np.float32), (0, pad)).reshape(-1, w), np.pad((c_w[1] + t * dy[i]).astype(np.float32), (0, pad)).reshape(-1, w)).ravel()[:len(i)]; return c_w[2] - t * dz[i] - h
    f = above(lo, act); assert f.min() > 0, "the camera is inside the ground"
    for _ in range(20000):
        t = lo[act] + np.maximum(f / rate[act], least / size[act]); f = above(t, act); hit = f <= 0; hi[act[hit]] = t[hit]; lo[act[~hit]] = t[~hit]; act, f = act[~hit], f[~hit]
        if not len(act):
            break
    assert not len(act), "a ray never meets the ground"; every = np.arange(dz.size)
    for _ in range(16):
        t = (lo + hi) / 2; under = above(t, every) <= 0; hi = np.where(under, t, hi); lo = np.where(under, lo, t)
    t = (lo + hi) / 2; x, y, z = ((c + t * q).astype(np.float32).reshape(shape) for c, q in zip(c_w, (dx, dy, -dz))); return x, y, z, z - dem.sample(x, y)


def steepest(dem):
    """Upper bound for the slope of the ground, kept with the layer."""
    g = getattr(dem, "_steep", None)
    if g is None or g[1] is not dem.data:
        g = dem._steep = (math.hypot(float(np.abs(np.diff(dem.data, axis=0)).max()), float(np.abs(np.diff(dem.data, axis=1)).max())) / dem.res, dem.data)
    return g[0]


def wrap(raycast):
    """raycast as it is, bit for bit, wherever it gives an answer; the careful walk where it would refuse because the drone is lower than the highest ground of the map."""
    def cast(dem, c_w, d_w, step_m=None, bisections=20):
        try:
            return raycast(dem, c_w, d_w, step_m, bisections)
        except ValueError:
            dz = -d_w[..., 2].astype(np.float64)
            if c_w[2] > render._dem_range(dem)[1] or dz.min() <= 1e-6:
                raise                                                            # another reason: a ray at or above the horizon
        return careful(dem, c_w, d_w[..., 0].astype(np.float64), d_w[..., 1].astype(np.float64), dz, steepest(dem))
    return cast
