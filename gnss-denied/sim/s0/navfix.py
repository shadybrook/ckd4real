"""One absolute position fix: orthorectify the frame with the ESTIMATED pose, match it to the map.

Only estimated quantities enter here (prior position, baro altitude, IMU/compass
attitude, onboard DEM, onboard map). Ground truth never does.

Why the fix works: the patch is labelled with ground coordinates computed from
the prior position p_hat, but its pixels show ground around the true position p.
Matching the patch to the map therefore finds the offset p - p_hat.
"""

import math

import cv2
import numpy as np

from frames import Camera
from match_ported import localize, textured
from matcher_v2 import match_v2
from render import raycast
from world import Layer


def center_ground_point(cam: Camera, c_w, r_wb, dem: Layer) -> np.ndarray:
    d = cam.rays_world(r_wb, np.array([[cam.cx]], np.float32), np.array([[cam.cy]], np.float32))
    x, y, z, _res = raycast(dem, c_w, d.astype(np.float32))
    return np.array([float(x[0, 0]), float(y[0, 0]), float(z[0, 0])])


def ortho_patch(img: np.ndarray, cam: Camera, c_w, r_wb, dem: Layer, rc: int, cc: int, n: int, res: float):
    """North-up patch on the map grid: patch pixel (i, j) is map pixel (rc - n//2 + i, cc - n//2 + j)."""
    idx = np.arange(n, dtype=np.float32)
    cols = (cc - n // 2 + idx) * res
    rows = (rc - n // 2 + idx) * res
    gx, gy = np.meshgrid(cols, rows)
    gz = dem.sample(gx, gy)
    u, v, depth = cam.project(np.asarray(c_w, np.float32), r_wb.astype(np.float32),
                              np.stack([gx, gy, gz], axis=-1))
    valid = (depth > 0) & (u >= 0) & (u <= cam.width - 1) & (v >= 0) & (v <= cam.height - 1)
    patch = cv2.remap(img.astype(np.float32), u.astype(np.float32), v.astype(np.float32),
                      cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    return patch, valid


def _prepare(img, cam, c_est, r_est, map_tex: Layer, map_dem: Layer, patch_m, search_radius_m, patch_sizes_m=None):
    """Orthorectify with the estimated pose and cut the map search window. Returns dict or a reason.

    patch_sizes_m: patch sizes to try in order, largest first (default: just patch_m). The patch is a
    north-up square; with the nose near 45 deg off a cardinal direction an 80 m square needs 113 m of
    image footprint and the 640 x 480 frame covers about 105 m at 100 m AGL, so the first size that
    lies fully inside the image is used. Frames where the first size fits are unchanged.
    """
    res = map_tex.res
    g = center_ground_point(cam, c_est, r_est, map_dem)
    rc, cc = int(round(g[1] / res)), int(round(g[0] / res))
    reason = None
    for size in (patch_sizes_m or (patch_m,)):
        n = 2 * int(round(size / res / 2.0))
        s = n + 2 * int(math.ceil(search_radius_m / res))
        r0, c0 = rc - s // 2, cc - s // 2
        if r0 < 0 or c0 < 0 or r0 + s > map_tex.data.shape[0] or c0 + s > map_tex.data.shape[1]:
            reason = reason or "search_window_off_map"
            continue
        patch, valid = ortho_patch(img, cam, c_est, r_est, map_dem, rc, cc, n, res)
        if valid.mean() < 0.999:
            reason = "patch_outside_image"
            continue
        search = map_tex.data[r0:r0 + s, c0:c0 + s] * np.float32(255.0)
        return dict(patch=patch, search=search, n=n, rc=rc, cc=cc, r0=r0, c0=c0, res=res, patch_m=float(size))
    return reason


def _to_world(prep, c_est, center_x, center_y):
    """Search-window patch centre (left + n/2 convention) -> estimated drone position."""
    n, res = prep["n"], prep["res"]
    dx = (prep["c0"] - prep["cc"] + center_x - n / 2.0 + n // 2) * res
    dy = (prep["r0"] - prep["rc"] + center_y - n / 2.0 + n // 2) * res
    return [float(c_est[0] + dx), float(c_est[1] + dy)]


def _v1(prep, c_est, min_correlation):
    out = dict(accepted=False, reason=None, est_xy=None, correlation=None, phase_response=None, ecc_score=None)
    if isinstance(prep, str):
        out["reason"] = prep
        return out
    patch = prep["patch"]
    if not textured(np.clip(patch, 0, 255).astype(np.uint8)):
        out["reason"] = "low_texture"
        return out
    m = localize(patch, prep["search"], min_correlation=min_correlation)
    out.update(accepted=bool(m["accepted"]), reason=None if m["accepted"] else "low_correlation",
               est_xy=_to_world(prep, c_est, m["center_x"], m["center_y"]),
               correlation=m["correlation"], phase_response=m["phase_response"], ecc_score=m["ecc_score"])
    return out


def _v2(prep, c_est):
    if isinstance(prep, str):
        return dict(reason=prep, est_xy=None)
    f = match_v2(prep["patch"], prep["search"], prep["res"])
    f["reason"] = None
    f["patch_m"] = prep["patch_m"]
    f["est_xy"] = _to_world(prep, c_est, f["center_x"], f["center_y"])
    return f


def map_fix(img: np.ndarray, cam: Camera, c_est, r_est, map_tex: Layer, map_dem: Layer,
            patch_m: float = 80.0, search_radius_m: float = 60.0, min_correlation: float = 0.35) -> dict:
    """v1: your matcher exactly as in the corridor benchmark. patch_m is the patch's ground size."""
    prep = _prepare(img, cam, c_est, r_est, map_tex, map_dem, patch_m, search_radius_m)
    return _v1(prep, c_est, min_correlation)


def map_fix_both(img, cam, c_est, r_est, map_tex, map_dem, patch_m=80.0, search_radius_m=60.0,
                 min_correlation=0.35, patch_sizes_m=None, capture=None):
    """v1 decision and v2 raw features from the SAME orthorectified patch and search window."""
    prep = _prepare(img, cam, c_est, r_est, map_tex, map_dem, patch_m, search_radius_m, patch_sizes_m)
    if capture is not None:       # log the matcher's inputs so other matchers can be scored without re-rendering
        capture(prep, c_est, r_est)
    return _v1(prep, c_est, min_correlation), _v2(prep, c_est)
