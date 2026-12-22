"""Fused front end: two matchers in, one fix (or none) out, in the format the filter already reads.

  A. matcher_v2 passes its frozen gates              -> its fix, exactly as before
  B. otherwise, matcher_v2 and matcher_struct agree  -> matcher_v2's location, marked as passing
       within 3 m of each other, on ground that held still in BOTH archive years, and with a combined
       margin over the runners-up above MARGIN_SUM
  C. otherwise                                       -> no fix
Calibrated on dev sites only (calibrate_fusion.py): the worst wrong agreement scored 0.082, so
MARGIN_SUM = 0.10, fixed before the second matcher was run on any test site.

Fusing here, before the filter, keeps the exam honest: an injected wrong match replaces the FUSED fix,
i.e. it stands for both matchers failing together. The second matcher is never shown to the filter
separately, where it would "catch" injections merely because the scorer does not touch it.

Usage: python frontend.py --flights DIR --struct DIR --out DIR   (rewrites frames.csv per loop)
"""

import argparse
import csv
import json
import math
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from gates import GateConfig, stage1
from sites import SITES_DIR

AGREE_M = 3.0
MARGIN_SUM = 0.10
V2 = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)      # frozen s0_v2 gates


class StableGround:
    """Which map tiles held still between the map and the archive years? (certificate.json, archive only)"""

    def __init__(self, site):
        c = json.loads((SITES_DIR / site / "certificate.json").read_text())
        m = json.loads((SITES_DIR / site / "manifest.json").read_text())
        self.res, self.n = m["res_m"], m["size_px"]
        self.tile, self.grid = c["method"]["tile_px"], c["method"]["grid"]
        pairs = [p["tiles"] for p in c["pairs"] if p.get("counted")]
        # Both archive years must have registered, and the tile must count in both.
        self.ok = [len(pairs) >= 2 and all(p[i]["counted"] for p in pairs) for i in range(self.grid ** 2)]

    def tile_ok(self, x, y):
        off = (self.n - self.grid * self.tile) // 2
        col = int((x / self.res - off) // self.tile)
        row = int((self.n - 1 - y / self.res - off) // self.tile)          # tiles run north to south
        inside = 0 <= col < self.grid and 0 <= row < self.grid
        return inside and self.ok[row * self.grid + col]

    def stable(self, x, y, half_m):
        """Every tile the matched patch touches (centre x, y, half-width half_m) held still."""
        return all(self.tile_ok(x + i * half_m, y + j * half_m) for i in (-1, 1) for j in (-1, 1))


def fuse(f, st, ground, patch_x, patch_y, half_m):
    """f: flight row (evaluate_v2.load). st: struct row (floats) or None. Returns (row, source)."""
    if stage1(f, V2)[0]:
        return f, "v2"
    if f["v2_reason"] or st is None or f["v2_raw_std"] < V2.noise_floor_dn:
        return f, ""
    if (math.hypot(f["v2_est_x"] - st["est_x"], f["v2_est_y"] - st["est_y"]) <= AGREE_M
            and f["v2_ncc_margin"] + st["margin"] > MARGIN_SUM and ground.stable(patch_x, patch_y, half_m)):
        return dict(f, v2_ncc_best=max(f["v2_ncc_best"], V2.ncc_best_min),
                    v2_ncc_margin=max(f["v2_ncc_margin"], V2.ncc_margin_min)), "agree"
    return f, ""


def job(a):
    from evaluate_v2 import load
    from run_struct import PATCHES
    fdir, sdir, odir, site, loop = a
    src = Path(fdir) / site / loop
    rows = load(src / "frames.csv")
    raw = list(csv.DictReader(open(src / "frames.csv")))
    st = list(csv.DictReader(open(Path(sdir) / site / f"{loop}.csv")))
    assert len(st) == len(rows), "struct run must cover every frame"
    z = {k: v for k, v in np.load(PATCHES / site / f"{loop}.npz").items() if k != "data"}
    ground, res, n_agree = StableGround(site), None, 0
    res = ground.res
    for i, f in enumerate(rows):
        s = None if st[i]["est_x"] == "" else {k: float(v) for k, v in st[i].items()}
        px = py = 0.0
        if s is not None and not f["v2_reason"]:
            px = z["cc"][i] * res + f["v2_est_x"] - z["c_est"][i][0]
            py = z["rc"][i] * res + f["v2_est_y"] - z["c_est"][i][1]
        g, source = fuse(f, s, ground, px, py, z["n"][i] * res / 2)
        if source == "agree":
            raw[i]["v2_ncc_best"], raw[i]["v2_ncc_margin"] = g["v2_ncc_best"], g["v2_ncc_margin"]
            n_agree += 1
        raw[i]["fix_source"] = source
    out = Path(odir) / site / loop
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "frames.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(raw[0]))
        w.writeheader(); w.writerows(raw)
    m = json.loads((src / "metrics.json").read_text())
    m["frontend"] = dict(agree_m=AGREE_M, margin_sum=MARGIN_SUM, fixes_added=n_agree)
    (out / "metrics.json").write_text(json.dumps(m, indent=2))
    return n_agree


def main():
    ap = argparse.ArgumentParser()
    for k in ("flights", "struct", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args()
    jobs = [(a.flights, a.struct, a.out, p.parent.name, p.stem) for p in sorted(Path(a.struct).glob("*/loop*.csv"))]
    with Pool(4) as pool:
        print(f"{len(jobs)} loops, {sum(pool.map(job, jobs))} fixes added by agreement")


if __name__ == "__main__":
    main()
