"""Round 14 live against the exam. L1: Filter14 step by step equals nav_system_s3witness.navigate exactly. L2: LiveStrips on the exam's stored pictures makes the exam's strips.
Usage: python test_round14.py l1 [--workers 4] | l2 --patches DIR [--sites ...] [--loops 0 3] [--workers 4]     (dev sites only)"""
import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
import evaluate_gauntlet as eg                                                   # noqa: E402  (read only: injection and map_info)
import nav_system_s1strips as strips                                             # noqa: E402
import nav_system_s3witness as exam                                              # noqa: E402
import round14                                                                   # noqa: E402
from estimator import strip_fix                                                  # noqa: E402
from evaluate_v2 import load                                                     # noqa: E402
from seq_surfaces import dev_sites                                               # noqa: E402

KINDS = ["natural", "stuck_60s", "creep_36m_120s"]


def l1(a):
    site, k, kind = a; rows, info = load(eg.GAUNTLET / site / f"loop{k:03d}" / "frames.csv"), eg.map_info(site)
    if kind != "natural":
        rows = eg.inject(rows, eg.INJECT[kind], np.random.default_rng([1, k, len(site)]))
    rows, init = eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]); rows = strips.with_strips(rows); want = exam.navigate(rows, init, 25.0, map_info=info)
    f, n, raised = round14.Filter14(init, 25.0, info), 0, 0
    for r, w in zip(rows, want):
        g = f.step(r); assert all(g[q] == w[q] for q in ("est_x", "est_y", "pl", "used")), (site, k, kind, r["t"], g, w); n += 1; raised += g.get("witness", 0.0) >= g["pl"]
    return n, raised


def l2(a):
    site, k, patches = a; import cv2, recover_sim; cv2.setNumThreads(1); F = recover_sim.Flight(site, k, patches); s, _, feats, _ = F.map
    L = round14.LiveStrips(s.map_tex, s.map_dem, round14.HeldStill(site, round14.GROUND, round14.RULE).stable, feats); got, T = {}, []
    for i, f in enumerate(F.rows):
        f = dict(f, reason=""); q, n = F.patch(i); t = time.perf_counter()
        L.step(f, dict(patch=q, n=n, rc=int(F.rc[i]), cc=int(F.cc[i])) if n else "no patch", F.c[i], F.R[i], F.geometry(i)[0] if n else (0.0, 0.0)); T.append(time.perf_counter() - t)
        if f["reason"]:
            got[i] = strip_fix(f)
    with np.load(strips.TABLE) as z:
        W = {int(r[0]): (r[1:3], r[3:]) for r in z[strips.key(F.rows)]}
    both = sorted(set(W) & set(got)); far = max([float(np.hypot(*(np.asarray(got[i][0]) - W[i][0]))) for i in both], default=0.0); sens = max([float(np.abs(np.asarray(got[i][1]).ravel() - W[i][1]).max()) for i in both], default=0.0)
    return site, k, len(W), len(got), len(both), far, sens, float(np.median(T)), float(np.percentile(T, 99))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["l1", "l2"]); ap.add_argument("--patches"); ap.add_argument("--sites", nargs="+"); ap.add_argument("--loops", nargs="+", type=int, default=[0, 3]); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(); D = a.sites or dev_sites(); assert all(s in dev_sites() for s in D), "dev sites only"; assert round14.NAME == exam.NAME, (round14.NAME, exam.NAME)
    with Pool(a.workers) as p:
        if a.what == "l1":
            R = p.map(l1, [(s, k, q) for s in D for k in range(6) for q in KINDS], chunksize=1); print(f"L1: {len(R)} flights, {sum(r[0] for r in R)} frames, position, level and used matches identical; level raised by witnesses in {sum(r[1] for r in R)} frames"); return
        R = []
        for r in p.imap_unordered(l2, [(s, k, a.patches) for s in D for k in a.loops]):
            R.append(r); print(f"{r[0]:17s} loop {r[1]}: strips in the exam {r[2]:3d}, live {r[3]:3d}, same frame {r[4]:3d}, farthest apart {r[5]:.2g} m, sensitivity {r[6]:.2g}, time per frame {r[7]:.3f} s, 99 % {r[8]:.3f} s", flush=True)
    ok = all(r[2] == r[3] == r[4] and r[5] <= 0.05 for r in R); print(f"L2: {sum(r[2] for r in R)} strips in the exam, {sum(r[3] for r in R)} live, {sum(r[4] for r in R)} in the same frame, at most {max(r[5] for r in R):.2g} m apart: {'met' if ok else 'MISSED'}")


if __name__ == "__main__":
    main()
