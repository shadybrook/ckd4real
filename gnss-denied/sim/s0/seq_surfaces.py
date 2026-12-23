"""Score surfaces for sequence matching: every frame's full correlation surface, as "score of the DRONE at p".

For each used frame: the brightness surface (matcher_v2's contrast normalisation + NCC) and the edge-direction
surface (matcher_struct), over +-REACH_M around that frame's prior instead of +-60 m. The wider window is
needed for honesty, not for range: earlier frames had other priors, and if a candidate position fell outside
an earlier frame's +-60 m window it would drop out for free. Where the windows overlap depends on the priors,
and the simulated prior is truth plus an offset, so that would leak truth. With REACH_M = 60 + the largest
prior change every earlier frame can score every candidate the present frame considers.

Coordinates. Surfaces are stored in OFFSET space o = p - odo (drone position minus VIO position) on a lattice
of CELL_M shared by the whole flight. With perfect odometry the true offset is the same in every frame,
so combining frames is adding arrays; VIO scale and heading errors make it drift slowly (seq_match.py).

Geometry is applied per frame, before anything is combined, exactly as rederive_flights.py --relevel does it to
a single fix: the logged white attitude error is replaced by the persistent one (a shift of the surface),
then terrain height is looked up where the patch would have matched (a smooth warp of the surface).
Truth is used only for that substitution of the simulated sensor error (attitude.py), never for a score.

Usage: python seq_surfaces.py --out DIR [--sites ...] [--every 2] [--workers 2] [--seed 0]     (dev sites only)
"""
import argparse
import csv
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
from evaluate_v2 import load
from frames import rot_x, rot_y, rot_z
from matcher_struct import CHANNELS, edge_channels
from matcher_v2 import lcn
from run_struct import PATCHES
from sites import GauntletSite
from trajectory import Loop, LoopParams

REACH_M = 125.0
CELL_M = 1.2
LCN_M = 4.0
SRC = eg.ROOT / "results" / "gauntlet_flights" / "f3_fused"


def dev_sites():
    lock = json.loads(eg.LOCK.read_text())["sites"]
    return [s for s, m in lock.items() if m["split"] == "dev"]


def ncc_surface(q, feat_map, energy_ok, r0, c0, reach, kind, border=4):
    """Correlation of patch q placed with its top-left at map pixel (r0 + i, c0 + j), i, j in -reach..reach.
    NaN where the patch would leave the map."""
    n = q.shape[0]
    if kind == "v2":
        t, b = q[..., None], 0
    else:
        t, b = q[border:n - border, border:n - border], border
    size = n - 2 * b
    H, W = feat_map.shape[:2]
    lo_r, hi_r = max(0, r0 + b - reach), min(H, r0 + b + reach + size)
    lo_c, hi_c = max(0, c0 + b - reach), min(W, c0 + b + reach + size)
    out = np.full((2 * reach + 1, 2 * reach + 1), np.nan, np.float32)
    if hi_r - lo_r < size or hi_c - lo_c < size:
        return out
    win = feat_map[lo_r:hi_r, lo_c:hi_c]
    if kind == "v2":
        s = cv2.matchTemplate(win[..., 0].copy(), t[..., 0].copy(), cv2.TM_CCOEFF_NORMED)
    else:
        num = sum(cv2.matchTemplate(win[..., c].copy(), t[..., c].copy(), cv2.TM_CCORR) for c in range(t.shape[2]))
        e = cv2.boxFilter((win ** 2).sum(2), -1, (size, size), anchor=(0, 0), normalize=False,
                          borderType=cv2.BORDER_CONSTANT)[:num.shape[0], :num.shape[1]]
        s = num / np.sqrt(np.maximum(e * float((t ** 2).sum()), 1e-9))
    i, j = lo_r - (r0 + b - reach), lo_c - (c0 + b - reach)
    out[i:i + s.shape[0], j:j + s.shape[1]] = s
    return out


def relevel_shift(c, centre, half, dem, s_axis, grid=5):
    """relevel.py for a whole grid of shifts s: how far (dx, dy) it moves the fix c + s when the match moved the patch
    by s. Zero on flat ground."""
    z = float(c[2])
    k = np.linspace(-1, 1, 2 * grid + 1)[1::2] * half
    gx, gy = np.meshgrid(centre[0] + k, centre[1] + k)
    x = np.stack([gx.ravel(), gy.ravel()], 1)
    before = dem.sample(x[:, 0], x[:, 1]).astype(float)
    w = (x - np.asarray(c[:2])) / (z - before)[:, None]
    sx, sy = np.meshgrid(s_axis, s_axis)
    dx = np.zeros(sx.shape); dy = np.zeros(sx.shape)
    for (px, py), (wx, wy) in zip(x, w):
        a = z - dem.sample((px + sx).astype(np.float32), (py + sy).astype(np.float32)).astype(float)
        dx += px - wx * a; dy += py - wy * a
    m = len(x)
    return (dx / m - c[0]).astype(np.float32), (dy / m - c[1]).astype(np.float32)


def to_offsets(surf, res, shift_xy, warp, origin_xy, odo_xy):
    """Resample a surface over match shifts s (res m pixels, centre = 0) to the CELL_M offset lattice.

    The drone position for shift s is origin + s + shift + warp(s). Returns (array, lattice index of [0, 0])."""
    reach = surf.shape[0] // 2
    # light smoothing: the lattice is 2 px wide; keeps a narrow peak from falling between cells
    bad = ~np.isfinite(surf)
    f = cv2.GaussianBlur(np.where(bad, 0.0, surf).astype(np.float32), (0, 0), 0.8)
    wt = cv2.GaussianBlur((~bad).astype(np.float32), (0, 0), 0.8)
    f = np.where(bad, np.nan, f / np.maximum(wt, 1e-3)).astype(np.float32)
    base = np.asarray(origin_xy) + np.asarray(shift_xy) - np.asarray(odo_xy)
    h = int((reach * res) / CELL_M) - 1
    c0 = np.round(base / CELL_M).astype(int)
    ax, ay = (np.arange(-h, h + 1) + c0[0]) * CELL_M - base[0], (np.arange(-h, h + 1) + c0[1]) * CELL_M - base[1]
    tx, ty = np.meshgrid(ax.astype(np.float32), ay.astype(np.float32))      # wanted s + warp(s)
    sx, sy = tx, ty
    if warp is not None:
        wx, wy, step = warp                                                    # warp sampled every `step` m
        half = wx.shape[0] // 2
        for _ in range(3):
            u, v = sx / step + half, sy / step + half
            sx = tx - cv2.remap(wx, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            sy = ty - cv2.remap(wy, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    out = cv2.remap(f, sx / res + reach, sy / res + reach, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                    borderValue=float("nan"))
    return out, (int(c0[0] - h), int(c0[1] - h))


_c = {}


def site_maps(site):
    if site not in _c:
        _c.clear()
        s = GauntletSite(site)
        m = s.map_tex.data * np.float32(255.0)
        _c[site] = (s, lcn(m, LCN_M / s.res)[..., None], edge_channels(m, s.res))
    return _c[site]


def job(a):
    site, loop, out, every, seed, decoy = a
    s, map_v2, map_st = site_maps(site)
    res, src = s.res, SRC / site / loop
    rows = load(src / "frames.csv")
    z = np.load(PATCHES / site / f"{loop}.npz"); data = z["data"]
    n_, rc_, cc_, off_, c_est, r_est = (z[k] for k in ("n", "rc", "cc", "off", "c_est", "r_est"))
    lp = Loop(LoopParams(**json.loads((src / "metrics.json").read_text())["loop"]["params"]))
    rng = np.random.default_rng([2718, int(loop[4:]), len(site), seed])      # attitude.rederive's stream
    err = attitude.persistent_errors([r["t"] for r in rows], rng)
    reach = int(math.ceil(REACH_M / res))
    warp_step = 6.0
    wa = np.arange(-math.ceil(REACH_M / warp_step), math.ceil(REACH_M / warp_step) + 1) * warp_step
    rec = dict(frame=[], org=[], shape=[], centre=[], sens=[], half=[], patch=[], std=[])
    S2, SS = [], []
    for i in range(0, len(rows), every):
        n = int(n_[i])
        if n == 0:
            continue
        q = data[off_[i]:off_[i + 1]].reshape(n, n).astype(np.float32)
        r0, c0 = int(rc_[i]) - n // 2, int(cc_[i]) - n // 2
        r0, c0 = r0 + int(round(decoy[1] / res)), c0 + int(round(decoy[0] / res))
        a2 = ncc_surface(lcn(q, LCN_M / res), map_v2, None, r0, c0, reach, "v2")
        a3 = ncc_surface(edge_channels(q, res), map_st, None, r0, c0, reach, "struct")
        g_est, _ = attitude.ground(c_est[i], r_est[i], s.map_dem)
        _, _, r = lp.state(rows[i]["t"])
        r_new = rot_z(err[i][2]) @ r @ rot_x(err[i][0]) @ rot_y(err[i][1])
        g_new, height = attitude.ground(c_est[i], r_new, s.map_dem)
        shift = g_est - g_new
        # relevel() sees the fix after the attitude substitution, i.e. the shift s + (g_est - g_new)
        wx, wy = relevel_shift(c_est[i], g_new, n * res / 2, s.map_dem, wa)     # as a function of that shift s'
        # to_offsets warps in s; express the correction at s = s' - shift
        M = np.float32([[1, 0, -shift[0] / warp_step], [0, 1, -shift[1] / warp_step]])
        wx = cv2.warpAffine(wx, M, wx.shape[::-1], borderMode=cv2.BORDER_REPLICATE)
        wy = cv2.warpAffine(wy, M, wy.shape[::-1], borderMode=cv2.BORDER_REPLICATE)
        odo = np.array([rows[i]["odo_x"], rows[i]["odo_y"]])
        o2, org = to_offsets(a2, res, shift, (wx, wy, warp_step), c_est[i][:2], odo)
        o3, _ = to_offsets(a3, res, shift, (wx, wy, warp_step), c_est[i][:2], odo)
        S2.append(o2.astype(np.float16)); SS.append(o3.astype(np.float16))
        rec["frame"].append(i); rec["org"].append(org); rec["shape"].append(o2.shape)
        rec["centre"].append(c_est[i][:2] - odo); rec["half"].append(n * res / 2)
        rec["patch"].append(g_new); rec["std"].append(float(q.std()))
        rec["sens"].append(attitude.sensitivity(r_new, height).ravel())
    d = Path(out) / site; d.mkdir(parents=True, exist_ok=True)
    np.savez(d / f"{loop}.npz", v2=np.array(S2), st=np.array(SS), **{k: np.array(v) for k, v in rec.items()})
    return site, loop, len(S2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--sites", nargs="+")
    ap.add_argument("--loops", nargs="+", type=int, default=list(range(6)))
    ap.add_argument("--every", type=int, default=2); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0, help="persistent attitude error, as rederive_flights.py --seed")
    ap.add_argument("--decoy", nargs=2, type=float, default=(0.0, 0.0), metavar=("EAST", "NORTH"),
                    help="match against map windows this far (m) from the right ones: every answer is then wrong")
    a = ap.parse_args(); t0, dev = time.time(), dev_sites()
    sites = a.sites or dev
    assert all(s in dev for s in sites), "dev sites only"
    jobs = [(s, f"loop{k:03d}", a.out, a.every, a.seed, tuple(a.decoy)) for s in sites for k in a.loops
            if not (Path(a.out) / s / f"loop{k:03d}.npz").exists()]
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        for r in pool.imap(job, jobs):
            print(*r, f"{time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
