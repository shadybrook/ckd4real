"""Measurement for the third try: every strip decision of the dev flights at four search radii, on the right map, on another dev site's map and on the own map turned by 180 deg (every place wrong). Nothing is decided here.
Usage: python way_back_study.py --patches DIR --ground DIR --out FILE.npz [--loops 0 3] [--sites ...]"""
import argparse
import sys
from dataclasses import replace
from multiprocessing import Pool

import cv2
import numpy as np

import recover
import recover_sim as rs
import way_back
from seq_fuse import SEQ
from seq_ground import HeldStill
from seq_match import Look
from seq_surfaces import LCN_M, dev_sites, ncc_surface
from matcher_struct import edge_channels
from matcher_v2 import lcn

RADII = (60.0, 120.0, 200.0, 300.0)
COLS = "site loop kind R frame score h_old h_new margin ev_old ev_new patches error".split()


def run(a):
    j, site, k, kind, opt = a; cv2.setNumThreads(1); D = dev_sites(); F = rs.Flight(site, k, opt["patches"], None if kind != 1 else D[(D.index(site) + 1) % len(D)]); rng = np.random.default_rng([20261226, k, j, kind]); out = []
    if kind == 2:
        s, g, _, _ = F.map; t = g[::-1, ::-1].copy(); F.map = (s, t, recover.map_features(t), None)
    s, _, feats, _ = F.map; res, Rm, m = s.res, max(RADII), len(F.rows); reach = int(np.ceil(Rm / res)); stable = HeldStill(site, opt["ground"], "any").stable if kind == 0 else None
    ang, far = rng.uniform(0, 2 * np.pi), rng.uniform(0.2, 0.8); side = np.array([np.cos(ang), np.sin(ang)]); L = {R: [] for R in RADII}; last = dict.fromkeys(RADII, -1e9); path = np.r_[0, np.cumsum(F.step)]
    for i in range(0, m, 2):
        q, n = F.patch(i)
        if not n:
            continue
        c, odo = F.c[i], F.odo[i]; shift, g, h = F.geometry(i); q = q.astype(np.float32); p = F.true[i] + side * far * min(RADII)                       # one centre for all radii: the truth is inside each of them
        dx, dy = (int(round((p[x] - c[x]) / res)) for x in (0, 1)); r0, c0 = int(F.rc[i]) + dy - n // 2, int(F.cc[i]) + dx - n // 2; warp = None
        x, y = ncc_surface(lcn(q, LCN_M / res), feats[0], None, r0, c0, reach, "v2"), ncc_surface(edge_channels(q, res), feats[1], None, r0, c0, reach, "struct")
        if kind != 1:
            w = int(np.ceil(Rm / rs.STEP)) + 2; ax = np.arange(-w, w + 1) * rs.STEP; wx, wy = rs.levelling(c, g, n * res / 2, F.s.map_dem, ax + dx * res + shift[0], ax + dy * res + shift[1]); warp = (wx, wy, rs.STEP)
        for R in RADII:
            e = recover.evidence(x, y, c[:2] + np.array([dx, dy]) * res, odo, p, R, shift, warp)
            if e is None:
                continue
            L[R] = [z for z in L[R] if path[i] - z.path < SEQ.length_m] + [Look(i, path[i], np.asarray(odo, float), p - odo, g + p - c[:2], n * res / 2, e[0], e[1])]
            if path[i] - last[R] < recover.DECIDE_M or path[i] - L[R][0].path < 0.5 * SEQ.length_m:
                continue
            M = way_back.Strip(replace(SEQ, search_m=R), stable); M.looks = L[R]; d = M.decide(); last[R] = path[i]
            if d:
                out.append((j, k, kind, R, i, d["score"], d["h_old"], d["h_new"], d["margin"], d["ev_old"], d["ev_new"], d["patches"], float(np.hypot(*(d["offset"] + odo - F.true[i]))) if kind == 0 else 1e4))
    return site, k, kind, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--patches", required=True); ap.add_argument("--ground", required=True); ap.add_argument("--out", required=True); ap.add_argument("--loops", type=int, nargs="+", default=[0, 3]); ap.add_argument("--sites", nargs="+"); ap.add_argument("--kinds", type=int, nargs="+", default=[0, 1, 2]); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    D = dev_sites(); S = a.sites or D; assert all(s in D for s in S), "dev sites only"; R = []
    with Pool(a.workers) as pool:
        for s, k, kind, o in pool.imap_unordered(run, [(D.index(s), s, k, q, vars(a)) for s in S for k in a.loops for q in a.kinds], chunksize=1):
            R += o; print(s, k, ("right map", "other site", "turned")[kind], len(o), "decisions", flush=True)
    np.savez_compressed(a.out, rows=np.array(R, float), cols=np.array(COLS))
