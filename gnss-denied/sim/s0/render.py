"""Down-camera renderer: cast every pixel's ray onto the terrain, sample the texture.

This replaces a game engine for a nadir camera over open terrain. What it does
not model (S0 limits, see README): cast shadows, occlusion by a second terrain
hit, lens distortion, rolling shutter and motion blur.
"""

import math

import numpy as np
import cv2

from frames import Camera
from world import Layer


def _dem_range(dem: Layer):
    """Height range of a DEM, cached on the Layer itself. (It used to be cached by id(dem); Python
    reuses ids once an object is freed, so a process that loads one site after another could get
    the previous site's range. Found by the gauntlet, 2026-12-21.)"""
    r = getattr(dem, "_zrange", None)
    if r is None or r[2] is not dem.data:
        r = (float(dem.data.min()) - 0.5, float(dem.data.max()) + 0.5, dem.data)
        dem._zrange = r
    return r[0], r[1]


BLOCK = 16      # march steps per skip test


def _dilated_max(dem: Layer, radius_m: float):
    """Highest DEM value within radius_m (square) of each pixel, cached on the Layer."""
    r = int(math.ceil(radius_m / dem.res)) + 3
    c = getattr(dem, "_high", None)
    if c is None or c[0] != r or c[1] is not dem.data:
        c = (r, dem.data, cv2.dilate(dem.data, np.ones((2 * r + 1, 2 * r + 1), np.uint8)))
        dem._high = c
    return c[2]


def raycast(dem: Layer, c_w: np.ndarray, d_w: np.ndarray, step_m: float = None, bisections: int = 20):
    """First intersection of rays C + t*d with z = h(x, y): march, then bisect.

    The march starts where the ray drops below the highest terrain and steps at
    most one DEM pixel horizontally, so it cannot jump over a slip face, and it
    returns the FIRST hit (correct occlusion). Bisection then closes the bracket.
    Returns X, Y, Z of the hit and the residual Z - h(X, Y) in metres.
    """
    dz = d_w[..., 2].astype(np.float64)
    if np.any(dz >= -1e-6):
        raise ValueError("a ray points at or above the horizon")
    zmin, zmax = _dem_range(dem)
    if c_w[2] <= zmax:
        raise ValueError("camera is below the highest terrain; S0 assumes it flies above it")
    step = dem.res if step_m is None else step_m
    dxy = np.hypot(d_w[..., 0], d_w[..., 1]).astype(np.float64)
    t0 = (c_w[2] - zmax) / (-dz)
    t1 = (c_w[2] - zmin) / (-dz)
    n = max(1, int(np.ceil(float(((t1 - t0) * dxy).max()) / step)))
    dt = (t1 - t0) / n

    def f(t):
        x = (c_w[0] + t * d_w[..., 0]).astype(np.float32)
        y = (c_w[1] + t * d_w[..., 1]).astype(np.float32)
        return c_w[2] + t * dz - dem.sample(x, y)

    # Every ray is at the same height at step k: z_k = zmax - k/n (zmax - zmin). So no ray can be below
    # ground while z_k is above the highest terrain in the box the rays cross; those steps are skipped,
    # and rays that already hit are dropped. The sampled points and the result are unchanged
    # (test_render_fast.py compares with the plain march, bit for bit).
    i0, i1 = [], []
    for c, dd in ((c_w[1], d_w[..., 1]), (c_w[0], d_w[..., 0])):
        ends = [float(g(c + tt * dd)) for tt in (t0, t1) for g in (np.min, np.max)]
        size = dem.data.shape[len(i0)]
        i0.append(int(np.clip(math.floor(min(ends) / dem.res) - 2, 0, size - 1)))
        i1.append(int(np.clip(math.ceil(max(ends) / dem.res) + 3, i0[-1] + 1, size)))
    top = float(dem.data[i0[0]:i1[0], i0[1]:i1[1]].max()) + 0.1
    k0 = max(1, int(math.floor((zmax - top) / (zmax - zmin) * n)) - 1)

    lo = t0.copy()
    hi = t1.copy()
    shape, w = dz.shape, dz.shape[-1]
    ft0, fdt, fdz = t0.ravel(), dt.ravel(), dz.ravel()
    fdx, fdy = d_w[..., 0].ravel(), d_w[..., 1].ravel()
    flo, fhi = lo.ravel(), hi.ravel()
    act = np.arange(ft0.size)
    high = _dilated_max(dem, BLOCK * step)
    for k_a in range(k0, n + 1, BLOCK):
        k_b = min(k_a + BLOCK - 1, n)
        # Rays move at most BLOCK * step horizontally in a block, so the dilated maximum at its start bounds
        # the ground they can meet; rays still above it at the block's last step cannot hit in the block.
        t = ft0[act] + k_a * fdt[act]
        ci = np.clip(((c_w[0] + t * fdx[act]) / dem.res + 0.5).astype(np.int64), 0, high.shape[1] - 1)
        ri = np.clip(((c_w[1] + t * fdy[act]) / dem.res + 0.5).astype(np.int64), 0, high.shape[0] - 1)
        z_end = zmax - k_b / n * (zmax - zmin)
        near = high[ri, ci] + 0.1 >= z_end
        sub, hit = act[near], np.zeros(len(act), bool)
        where = np.flatnonzero(near)
        for k in range(k_a, k_b + 1):
            if not len(sub):
                break
            t = ft0[sub] + k * fdt[sub]
            x = (c_w[0] + t * fdx[sub]).astype(np.float32)
            y = (c_w[1] + t * fdy[sub]).astype(np.float32)
            pad = -len(sub) % w                          # cv2.remap needs rows shorter than 32768
            h = dem.sample(np.pad(x, (0, pad)).reshape(-1, w), np.pad(y, (0, pad)).reshape(-1, w)).ravel()[:len(sub)]
            below = c_w[2] + t * fdz[sub] - h <= 0
            if below.any():
                m = sub[below]
                flo[m] = ft0[m] + (k - 1) * fdt[m]
                fhi[m] = t[below]
                hit[where[below]] = True
                sub, where = sub[~below], where[~below]
        act = act[~hit]
        if not len(act):
            break
    lo, hi = flo.reshape(shape), fhi.reshape(shape)
    for _ in range(bisections):
        mid = 0.5 * (lo + hi)
        below = f(mid) <= 0
        hi = np.where(below, mid, hi)
        lo = np.where(below, lo, mid)
    t = 0.5 * (lo + hi)
    x = (c_w[0] + t * d_w[..., 0]).astype(np.float32)
    y = (c_w[1] + t * d_w[..., 1]).astype(np.float32)
    z = (c_w[2] + t * dz).astype(np.float32)
    return x, y, z, z - dem.sample(x, y)


def pixel_grid(cam: Camera):
    return np.meshgrid(np.arange(cam.width, dtype=np.float32), np.arange(cam.height, dtype=np.float32))


def apply_sensor(img: np.ndarray, cam: Camera, rng: np.random.Generator) -> np.ndarray:
    """Optics blur, vignetting, auto-exposure, shot + read noise, 8-bit output."""
    out = cv2.GaussianBlur(img, (0, 0), 0.6)
    u, v = pixel_grid(cam)
    r2 = ((u - cam.cx) ** 2 + (v - cam.cy) ** 2) / (cam.cx ** 2 + cam.cy ** 2)
    out = out * (1.0 - 0.25 * r2)
    out = out * (0.45 / max(float(out.mean()), 1e-6))
    sigma = np.sqrt(2e-5 + 2e-4 * np.clip(out, 0.0, None))
    out = out + rng.standard_normal(out.shape).astype(np.float32) * sigma
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def render_frame(tex: Layer, dem: Layer, cam: Camera, c_w: np.ndarray, r_wb: np.ndarray,
                 rng: np.random.Generator = None, effects: bool = True, step_m: float = None):
    u, v = pixel_grid(cam)
    d = cam.rays_world(r_wb, u, v).astype(np.float32)
    x, y, _z, residual = raycast(dem, c_w, d, step_m=step_m)
    img = tex.sample(x, y, border_value=0.0)
    info = dict(max_abs_residual_m=float(np.abs(residual).max()),
                frac_residual_over_5cm=float((np.abs(residual) > 0.05).mean()),
                gsd_center_m=float(np.hypot(x[cam.height // 2, cam.width // 2 + 1] - x[cam.height // 2, cam.width // 2],
                                            y[cam.height // 2, cam.width // 2 + 1] - y[cam.height // 2, cam.width // 2])))
    if effects:
        img = apply_sensor(img, cam, rng)
    return img, info
