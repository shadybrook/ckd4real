"""Every strip decision on the stored surfaces of ext/way_back_real.py, for any search radius and strip length: the same numbers as way_back_study.py, on real pictures. Nothing is decided here.
Usage: python way_back_read.py OUT.npz IN.npz... [--radii 60 120 200 300] [--length 400]"""
import argparse
import sys
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import recover
import way_back
from seq_fuse import SEQ
import seq_match
from seq_match import Look
from seq_surfaces import CELL_M

COLS = "kind R frame score h_old h_new margin ev_old ev_new patches error length known".split(); OLD = "--old" in sys.argv; rank_evidence = seq_match.rank_evidence if OLD else way_back.rank_evidence; KINDS = ["right", "turned", "east", "north", "about", "other"]


def run(a):
    path, R, length = a; z = np.load(path, mmap_mode=None); kind, L, last, out = KINDS.index(str(z["kind"])), [], -1e9, []; odo, true = z["odo"], z["true"]; step = np.r_[0, np.hypot(*np.diff(odo, axis=0).T)]; at = np.cumsum(step); A, B = z["a"], z["b"]
    K = {}; jump = np.r_[False, np.hypot(*np.diff(true - odo, axis=0).T) > 100]
    for i in range(len(odo)):
        if jump[i]:
            L, last = [], -1e9
        c = np.round((z["centre"][i] - odo[i]) / CELL_M).astype(int) - z["org"][i]; h = int(R / CELL_M); sl = tuple(slice(max(0, c[j] - h), max(0, c[j] + h + 1)) for j in (1, 0)); x, y = A[i][sl].astype(np.float32), B[i][sl].astype(np.float32)
        if min(x.shape) < 20 or np.isfinite(x).mean() < 0.25:
            continue
        K[i] = min(way_back.known(x), way_back.known(y)); L = [q for q in L if at[i] - q.path < length] + [Look(i, at[i], odo[i], z["centre"][i] - odo[i], z["g"][i], float(z["half"][i]), (rank_evidence(x) + rank_evidence(y)) / 2, (int(z["org"][i][0] + sl[1].start), int(z["org"][i][1] + sl[0].start)))]
        if at[i] - last < recover.DECIDE_M or at[i] - L[0].path < 0.5 * length:
            continue
        M = way_back.Strip(replace(SEQ, search_m=R, length_m=length)); M.looks = L; d = M.decide(); last = at[i]
        if d:
            out.append((kind, R, int(z["frame"][i]), d["score"], d["h_old"], d["h_new"], d["margin"], d["ev_old"], d["ev_new"], d["patches"], float(np.hypot(*(d["offset"] + odo[i] - true[i])) * z["k"]) if kind == 0 else 1e4, length, float(np.mean([K[q.frame] for q in d["looks"]]))))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("files", nargs="+"); ap.add_argument("--radii", type=float, nargs="+", default=[60, 120, 200, 300]); ap.add_argument("--length", type=float, nargs="+", default=[400]); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--old", action="store_true", help="equal scores ranked by their order, as until 2026-12-26"); a = ap.parse_args()
    with Pool(a.workers) as p:
        rows = sum(p.imap(run, [(f, R, l) for f in a.files for R in a.radii for l in a.length], chunksize=1), [])
    g = np.array(rows, float); np.savez_compressed(a.out, rows=g, cols=np.array(COLS)); c = {q: g[:, i] for i, q in enumerate(COLS)}; q = lambda v: " ".join("%6.2f" % x for x in np.percentile(v, [5, 50, 90, 99, 100])) if len(v) else "-"
    for l in a.length:
        for R in a.radii:
            for n, m in (("right", (c["kind"] == 0) & (c["error"] <= 34)), ("right map, wrong", (c["kind"] == 0) & (c["error"] > 34)), *((KINDS[j], c["kind"] == j) for j in (1, 2, 3, 4, 5))):
                m = m & (c["R"] == R) & (c["length"] == l)
                if m.any():
                    print(f"{l:.0f} {R:.0f} {n:17s} n {m.sum():4d} score {q(c['score'][m])} | ev_old {q(c['ev_old'][m])} | ev_new {q(c['ev_new'][m])} | over 1.0: {int((c['score'][m] > 1).sum())}")
