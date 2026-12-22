"""Run matcher_struct on captured patches (gauntlet.py --patch-dir) without re-rendering.

Writes one CSV per loop (t, est_x, est_y, best, second, margin), same frames as the flight. Truth is not read.
Usage: python run_struct.py --out DIR [--sites ...] [--every 1] [--workers 4]
"""
import argparse
import csv
import math
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from matcher_struct import edge_channels, match_struct
from navfix import _to_world
from sites import GauntletSite, site_names

PATCHES = Path(__file__).resolve().parents[2] / "data" / "patches"
RADIUS_M = 60.0
_c = {}


def job(a):
    site, path, out, every = a
    if site not in _c:
        _c.clear()
        m = GauntletSite(site).map_tex
        _c[site] = (edge_channels(m.data * np.float32(255.0), m.res), m.res)
    feat, res = _c[site]
    z = np.load(path); data = z["data"]; rows = []
    for i in range(0, len(z["n"]), every):
        n, rc, cc = int(z["n"][i]), int(z["rc"][i]), int(z["cc"][i])
        if n == 0:
            rows.append((i, "", "", "", "", "")); continue
        q = data[z["off"][i]:z["off"][i + 1]].reshape(n, n)
        s = n + 2 * int(math.ceil(RADIUS_M / res)); r0, c0 = rc - s // 2, cc - s // 2
        f = match_struct(q, feat[r0:r0 + s, c0:c0 + s], res)
        e = _to_world(dict(n=n, res=res, rc=rc, cc=cc, r0=r0, c0=c0), z["c_est"][i], f["center_x"], f["center_y"])
        rows.append((i, *e, f["best"], f["second"], f["margin"]))
    d = Path(out) / site; d.mkdir(parents=True, exist_ok=True)
    with open(d / (Path(path).stem + ".csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["frame", "est_x", "est_y", "best", "second", "margin"]); w.writerows(rows)
    return site


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--sites", nargs="+"); ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(); t0 = time.time()
    jobs = [(s, str(p), a.out, a.every) for s in (a.sites or site_names()) for p in sorted((PATCHES / s).glob("loop*.npz"))]
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        n = len(list(pool.imap_unordered(job, jobs, chunksize=2)))
    print(f"{n} loops in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
