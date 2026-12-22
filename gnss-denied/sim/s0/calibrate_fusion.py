"""Calibrate the agreement rule of frontend.py on DEV sites, holding out one site at a time.

A frame is a candidate when both matchers put the drone within AGREE_M of each other and the map tile
under the patch held still in the archive (certificate.json). One threshold is fitted: the sum of the
two matchers' margins over their runners-up. For each held-out site the threshold is the lowest one
that lets through no wrong agreement on the other sites, and is then tried on the held-out site.
Wrong = the MATCH is over 10 m from where a perfect matcher would land. That place is not the true
position: the 0.5 deg attitude error moves even a perfect match (4-5 m per axis at 500 m up). It is
computed from the true camera pose, i.e. calibration truth, which the system never sees. Sites whose map failed certification or was flagged (> 6 m bound)
are left out of the fit. Run: python calibrate_fusion.py        (python calibrate_fusion.py test: report the frozen rule on a split)
"""
import csv
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
from evaluate_v2 import load
from frames import Camera
from frontend import AGREE_M, MARGIN_SUM, V2, StableGround
from gates import stage1
from run_struct import PATCHES
from sites import GauntletSite
from trajectory import Loop, LoopParams

FLIGHTS = eg.ROOT / "results" / "gauntlet_flights" / "f2_patchfb"      # flights before fusion
STRUCT = eg.ROOT / "results" / "struct_f2"


def perfect_match(site, k, rows, z):
    """Fix a perfect matcher would return per frame: c_est + (true - estimated boresight ground point)."""
    s, cam = GauntletSite(site), Camera()
    lp = json.loads((FLIGHTS / site / f"loop{k:03d}" / "metrics.json").read_text())["loop"]["params"]
    loop, out = Loop(LoopParams(**lp)), []
    axis = np.array([[cam.cx]], np.float32), np.array([[cam.cy]], np.float32)

    def ground(c, r, dem):
        d = cam.rays_world(r, *axis)[0, 0].astype(float)
        h = float(dem.sample(np.array([c[0]]), np.array([c[1]]))[0])
        for _ in range(40):
            q = c + d * (c[2] - h) / -d[2]
            h = 0.5 * h + 0.5 * float(dem.sample(np.array([q[0]]), np.array([q[1]]))[0])
        return q[:2]
    for i, f in enumerate(rows):
        c, _, r = loop.state(f["t"])
        out.append(z["c_est"][i][:2] + ground(c, r, s.world_dem) - ground(z["c_est"][i], z["r_est"][i], s.map_dem))
    return np.array(out)


def table(site):
    ground, out = StableGround(site), []
    res = ground.res
    for p in sorted((STRUCT / site).glob("loop*.csv")):
        rows = load(FLIGHTS / site / p.stem / "frames.csv")
        z = {k: v for k, v in np.load(PATCHES / site / f"{p.stem}.npz").items() if k != "data"}
        ideal = perfect_match(site, int(p.stem[4:]), rows, z)
        for r in csv.DictReader(open(p)):
            i = int(r["frame"]); f = rows[i]
            if r["est_x"] == "" or f["v2_reason"]:
                continue
            sx, sy = float(r["est_x"]), float(r["est_y"])
            agree = math.hypot(f["v2_est_x"] - sx, f["v2_est_y"] - sy) <= AGREE_M and f["v2_raw_std"] >= V2.noise_floor_dn
            out.append((agree, ground.stable(z["cc"][i] * res + f["v2_est_x"] - z["c_est"][i][0],
                                             z["rc"][i] * res + f["v2_est_y"] - z["c_est"][i][1], z["n"][i] * res / 2), f["v2_ncc_margin"] + float(r["margin"]),
                        math.hypot(f["v2_est_x"] - ideal[i][0], f["v2_est_y"] - ideal[i][1]), 10.0, stage1(f, V2)[0]))
    return np.array(out, float)


def report(split):
    """What the FROZEN rule (frontend.MARGIN_SUM) did on a split. For test this is a report, not a fit."""
    lock = json.loads(eg.LOCK.read_text())["sites"]
    names = [s for s, m in lock.items() if m["split"] == split and eg.map_info(s)["status"] == "certified"]
    with Pool(4) as pool:
        T = pool.map(table, names)
    print(f"| {split} site | v2 alone | fused | added | added and > 10 m wrong |\n|---|---|---|---|---|")
    for s, a in zip(names, T):
        v2 = a[:, 5] > 0
        add = (a[:, 0] > 0) & (a[:, 1] > 0) & (a[:, 2] > MARGIN_SUM) & ~v2
        print(f"| {s} | {100 * v2.mean():.1f}% | {100 * (v2 | add).mean():.1f}% | {add.sum()} | {(add & (a[:, 3] > a[:, 4])).sum()} |")


def main():
    if len(sys.argv) > 1:
        return report(sys.argv[1])
    lock = json.loads(eg.LOCK.read_text())["sites"]
    names = [s for s, m in lock.items() if m["split"] == "dev" and eg.map_info(s)["status"] == "certified"]
    with Pool(4) as pool:
        T = dict(zip(names, pool.map(table, names)))
    fit = [s for s in T if eg.map_info(s)["map_bias_bound_m"] <= 6.0]

    def threshold(sites):
        bad = [x[2] for s in sites for x in T[s] if x[0] and x[1] and x[3] > x[4]]
        return max(bad) if bad else 0.0
    for s in T:
        e = T[s][T[s][:, 5] > 0, 3]
        print(f"  {s:15s} frames v2 accepts: match error median {np.median(e):.2f}, 95% {np.percentile(e, 95):.2f}, max {e.max():.1f} m")
    print("| Held-out site | Threshold from the others | v2 alone passes | + agreement passes | Added | Added and wrong | v2 passes and wrong |")
    print("|---|---|---|---|---|---|---|")
    for s in T:
        th = threshold([q for q in fit if q != s]); a = T[s]
        ok = (a[:, 0] > 0) & (a[:, 1] > 0) & (a[:, 2] > th); v2 = a[:, 5] > 0; wrong = a[:, 3] > a[:, 4]
        add = ok & ~v2
        print(f"| {s} | {th:.3f} | {100 * v2.mean():.1f}% | {100 * (v2 | ok).mean():.1f}% | {add.sum()} | {(add & wrong).sum()} | {(v2 & wrong).sum()} |")
    print(f"\nthreshold from all {len(fit)} fitted dev sites: {threshold(fit):.4f}; worst agreement per site:",
          {s: round(threshold([s]), 3) for s in T})


if __name__ == "__main__":
    main()
