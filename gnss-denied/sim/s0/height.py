"""Changing flight heights: a flight that follows the terrain, a patch as large as the camera footprint allows, and coarser map levels.

Marks and limits: results/height/PASS_MARKS.md. Nothing here is used unless asked for: Patch(sizes_m=...) is today's front end (navfix._prepare).

follow_terrain(): the ground height along the closed loop is periodic, so its first harmonics are a climb term like the
others in trajectory.Loop; velocity, acceleration and attitude stay exact.
largest_patch_m(): the largest north-up square around the camera axis that the picture covers, at this pose, on level ground.
map_levels(): the map at 0.6, 1.2 and 2.4 m; a camera pixel coarser than a level uses the next one.
"""

import math
from dataclasses import dataclass, replace

import numpy as np

import navfix
from frontend import StableGround
from trajectory import LoopParams
from world import Layer, downsample

LEVELS_M = (0.6, 1.2, 2.4)


@dataclass(frozen=True)
class Patch:
    sizes_m: tuple = ()          # today's rule: the first of these sizes that fits, on the finest map. Empty: from the footprint
    share: float = 0.7           # of the largest square that fits
    lo_m: float = 40.0
    hi_m: float = 250.0
    levels: bool = True


TODAY = Patch(sizes_m=(80.0, 70.0, 60.0, 50.0))
VARIANTS = dict(today=TODAY, plan=Patch(), low30=Patch(lo_m=30.0), wide30=Patch(share=0.95, lo_m=30.0))
VARIANTS |= {f"{v}_{q}": replace(VARIANTS[v], **o) for v in ("plan", "low30", "wide30") for q, o in dict(flat=dict(levels=False), max160=dict(hi_m=160.0)).items()}


def shrink(p: LoopParams, f):
    """The same loop, f times as large, in the middle of the window."""
    return replace(p, center=(500.0, 500.0), terms_x=[(a * f, k, ph) for a, k, ph in p.terms_x], terms_y=[(a * f, k, ph) for a, k, ph in p.terms_y])


def follow_terrain(p: LoopParams, dem: Layer, agl_m, harmonics=8, n=2048):
    s = 2 * math.pi * np.arange(n) / n
    x, y = (c + sum(a * np.sin(k * s + ph) for a, k, ph in terms) for c, terms in zip(p.center, (p.terms_x, p.terms_y)))
    c = np.fft.rfft(dem.sample(x, y).astype(float)) / n
    return replace(p, altitude_m=float(c[0].real) + agl_m,
                   terms_z=[(2 * float(abs(c[k])), k, float(np.angle(c[k])) + math.pi / 2) for k in range(1, harmonics + 1)])


class Mirror(Layer):
    """Ground photo that goes on as its mirror image outside the window, so the exposure of a high camera stays normal."""

    def sample(self, x, y, border_value=None):
        w = self.data.shape[0] - 1
        fold = lambda v: np.where(v < 0, -v, np.where(v > w * self.res, 2 * w * self.res - v, v)).astype(np.float32)
        return super().sample(fold(np.asarray(x, np.float32)), fold(np.asarray(y, np.float32)), border_value)


def map_levels(tex: Layer):
    return {r: tex if r == tex.res else downsample(tex, r) for r in LEVELS_M}


def level_for(pixel_m):
    return next((r for r in LEVELS_M if pixel_m <= r), LEVELS_M[-1])


def largest_patch_m(cam, c, r, g):
    """g: ground point on the camera axis. The picture's edges on the plane through g; a square of half-width a stays inside an edge
    with inward normal n at distance d as long as a (|nx| + |ny|) <= d."""
    u, v = np.array([0.0, cam.width - 1, cam.width - 1, 0]), np.array([0.0, 0, cam.height - 1, cam.height - 1])
    d = cam.rays_world(r, u, v)
    if (d[:, 2] >= -1e-6).any():
        return 0.0
    q = c[:2] + d[:, :2] * (c[2] - g[2]) / -d[:, 2:3]
    e = np.roll(q, -1, 0) - q
    n = np.stack([-e[:, 1], e[:, 0]], 1)
    return float(2 * (np.abs((n * (g[:2] - q)).sum(1)) / np.abs(n).sum(1)).min())


def prepare(img, cam, c_est, r_est, levels, map_dem, opt: Patch, radius_m=60.0):
    """As navfix._prepare: patch and search window, or the reason why not. A search window over the map's edge is cut there."""
    if opt.sizes_m:
        return navfix._prepare(img, cam, c_est, r_est, levels[LEVELS_M[0]], map_dem, opt.sizes_m[0], radius_m, opt.sizes_m)
    g = navfix.center_ground_point(cam, c_est, r_est, map_dem)
    fit = largest_patch_m(cam, c_est, r_est, g)
    res = level_for((c_est[2] - g[2]) / cam.fx) if opt.levels else LEVELS_M[0]
    size = min(max(opt.share * fit, opt.lo_m), opt.hi_m)
    tex = levels[res]
    rc, cc = int(round(g[1] / res)), int(round(g[0] / res))
    n = 2 * int(round(size / res / 2.0))
    s = n + 2 * int(math.ceil(radius_m / res))
    r0, c0 = rc - s // 2, cc - s // 2
    r1, c1 = min(r0 + s, tex.data.shape[0]), min(c0 + s, tex.data.shape[1])
    r0, c0 = max(r0, 0), max(c0, 0)
    if min(r1 - r0, c1 - c0) <= n:
        return "search_window_off_map"
    patch, valid = navfix.ortho_patch(img, cam, c_est, r_est, map_dem, rc, cc, n, res)
    if valid.mean() < 0.999:
        return "patch_outside_image"
    return dict(patch=patch, search=tex.data[r0:r1, c0:c1] * np.float32(255.0), n=n, rc=rc, cc=cc, r0=r0, c0=c0, res=res, patch_m=float(size),
                cut=(r1 - r0, c1 - c0) != (s, s))


class Ground(StableGround):
    """StableGround looks at the patch's corners only; a patch wider than a certificate tile (250 m) could step over one."""

    def stable(self, x, y, half_m):
        k = np.linspace(-half_m, half_m, max(2, int(math.ceil(half_m / 50.0)) + 1))
        return all(self.tile_ok(x + i, y + j) for i in k for j in k)
