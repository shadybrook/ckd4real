"""Does the front end lock onto the next field when the true place lies just outside its search window? Marks: results/next_plot/PASS_MARKS.md

Uses the rectified pictures stored from the exam flights (dev sites only). The search window is moved so that its centre is D away from the true place, the same D for a whole
loop, as if the filter were off by D and flew on. Every accepted match is then wrong. D = 0 is the control. Gates and fusion are those in use (frontend.py), nothing is changed.
Usage: python next_plot.py --patches DIR --flights DIR --out FILE [--every 2] [--workers 4] [--sites ...]"""
import argparse
import csv
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from frontend import AGREE_M, MARGIN_SUM, V2, StableGround
from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2
from sites import GauntletSite, site_names

RADIUS_M, OUTSIDE_M, DISTANCES = 60.0, 75.0, (90, 90, 130, 130, 180, 180, 250, 250)   # the window reaches 60 m each way; the truth lies at least 15 m outside it
_c = {}


def shifts(site, loop):
    """Eight displacements (east, north) in metres, drawn by a fixed seed, each with the truth outside the window."""
    r = np.random.default_rng([2512, sum(map(ord, site)), loop]); out = [(0.0, 0.0)]
    for d in DISTANCES:
        while True:
            a = r.uniform(0, 2 * math.pi); D = (d * math.cos(a), d * math.sin(a))
            if max(map(abs, D)) >= OUTSIDE_M:
                break
        out.append(D)
    return out


def job(a):
    site, path, frames, every = a; loop = int(Path(path).stem[4:])
    if site not in _c:
        _c.clear(); m = GauntletSite(site).map_tex; g = m.data * np.float32(255.0); _c[site] = (g, edge_channels(g, m.res), m.res, StableGround(site))
    g, feat, res, ground = _c[site]; z = np.load(path); data = z["data"]; F = list(csv.DictReader(open(frames))); assert len(F) == len(z["n"]); out = []
    for i in range(0, len(F), every):
        n = int(z["n"][i])
        if n == 0:
            continue
        assert abs(float(F[i]["prior_x"]) - z["c_est"][i][0]) < 1e-3, "pictures and flight record do not belong together"
        q = data[z["off"][i]:z["off"][i + 1]].reshape(n, n); half = n // 2 + int(math.ceil(RADIUS_M / res)); tc, tr = z["cc"][i] + (float(F[i]["true_x"]) - z["c_est"][i][0]) / res, z["rc"][i] + (float(F[i]["true_y"]) - z["c_est"][i][1]) / res      # true place of the patch on the map, pixels
        for k, D in enumerate(shifts(site, loop)):
            r0, c0 = int(round(tr + D[1] / res)) - half, int(round(tc + D[0] / res)) - half; s = 2 * half
            if r0 < 0 or c0 < 0 or r0 + s > g.shape[0] or c0 + s > g.shape[1]:
                continue
            f = match_v2(q, g[r0:r0 + s, c0:c0 + s], res); x, y = c0 + f["center_x"] - n / 2 + n // 2, r0 + f["center_y"] - n / 2 + n // 2; e = (x - tc) * res, (y - tr) * res; src = ""
            if f["raw_std"] >= V2.noise_floor_dn:
                if f["ncc_best"] >= V2.ncc_best_min and f["ncc_margin"] >= V2.ncc_margin_min:
                    src = "v2"
                else:
                    t = match_struct(q, feat[r0:r0 + s, c0:c0 + s], res)
                    if math.hypot(f["center_x"] - t["center_x"], f["center_y"] - t["center_y"]) * res <= AGREE_M and f["ncc_margin"] + t["margin"] > MARGIN_SUM and ground.stable(x * res, y * res, n * res / 2):
                        src = "agree"
            out.append([k, i, round(float(F[i]["t"]), 2), round(e[0], 1), round(e[1], 1), round(f["ncc_best"], 3), round(f["ncc_margin"], 3), src])
    return site, loop, [[round(v, 1) for v in D] for D in shifts(site, loop)], out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--patches", required=True); ap.add_argument("--flights", required=True); ap.add_argument("--out", required=True); ap.add_argument("--every", type=int, default=2); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--sites", nargs="+"); a = ap.parse_args(); t0 = time.time()
    dev = site_names("dev"); S = a.sites or dev; assert set(S) <= set(dev), "dev sites only"
    J = [(s, str(p), f"{a.flights}/{s}/{p.stem}/frames.csv", a.every) for s in S for p in sorted((Path(a.patches) / s).glob("loop*.npz"))]
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        R = pool.map(job, J, chunksize=2)
    json.dump([dict(site=s, loop=l, shifts=d, rows=r) for s, l, d, r in R], open(a.out, "w")); print(len(R), "loops,", sum(len(r[3]) for r in R), "windows,", round(time.time() - t0), "s")
