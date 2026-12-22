"""Sequence fixes into the flights: where a frame has no usable single-frame fix, use the strip's (seq_match.py).

Order of the pipeline: matcher -> frontend.py -> rederive_flights.py --relevel -> THIS. The first three are run
here exactly as for the exam flights (same function, same random stream), so every frame without a sequence
fix is identical to results/gauntlet. The surfaces got the same attitude substitution and terrain lookup frame by
frame before they were added (seq_surfaces.py), so a sequence fix carries the persistent attitude error too.

A sequence fix goes into the ordinary v2_* columns with the gates' minimum passing values, like a frontend.py
agreement: the filter cannot tell it from a single-frame fix, and an injected wrong match replaces it. fix_d*
become the strip's weighted mean: that is how far a persistent attitude error moves the strip's fix.

SCORE_MIN: worst score of a sequence more than 10 m wrong on dev, padded. See `seq_fuse.py --calibrate`.
EVERY_M: neighbouring strips share most of their ground, so their errors are nearly the same error. The filter
counts every fix as new evidence, so at most one is issued per EVERY_M metres flown.

Usage: python seq_fuse.py --surfaces DIR --decisions DIR --out DIR [--sites ...] [--score-min S] [--every-m M]
       python seq_fuse.py --decisions DIR --calibrate
"""
import argparse
import csv
import json
import math
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
from evaluate_v2 import load
from frontend import V2, StableGround
from gates import stage1
from run_struct import PATCHES
from seq_ground import HeldStill
from seq_match import Look, SeqConfig, SequenceMatcher, rank_evidence
from seq_surfaces import SRC, dev_sites

SEQ = SeqConfig(length_m=400.0, scale_sigma=0.01, turn_sigma=0.0175)
SCORE_MIN = 1.0
EVERY_M = 40.0
RULE = "any"                                # seq_ground.usable; "tiles" = frontend.StableGround
COLS = ["frame", "off_x", "off_y", "score", "h_old", "h_new", "patches", "margin", "scale", "turn"]


def exam_rows(site, loop, seed=0):
    """The exam flight, rebuilt with rederive_flights.py's own function."""
    src = SRC / site / loop
    z = {k: v for k, v in np.load(PATCHES / site / f"{loop}.npz").items() if k != "data"}
    return attitude.rederive(site, src, load(src / "frames.csv"), z, True, seed, True,
                             const_share=0.5, tau_s=60.0, scale=1.0)


def path_length(rows):
    odo = np.array([[r["odo_x"], r["odo_y"]] for r in rows])
    return odo, np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(odo, axis=0).T))])


def decide_loop(a):
    """Sequence decision at every frame that has a surface and no usable single-frame fix."""
    site, loop, sdir, ddir, cfg, gdir, rule = a
    d = np.load(Path(sdir) / site / f"{loop}.npz")
    rows = load(SRC / site / loop / "frames.csv")
    odo, path = path_length(rows)
    ground = StableGround(site) if rule == "tiles" else HeldStill(site, gdir, rule)
    out, sens = [], []
    if np.any(ground.ok):
        m = SequenceMatcher(cfg, ground.stable)
        v2, st = d["v2"], d["st"]
        for n, i in enumerate(d["frame"]):
            ev = (rank_evidence(v2[n].astype(np.float32)) + rank_evidence(st[n].astype(np.float32))) / 2
            m.add(Look(int(i), path[i], odo[i], d["centre"][n], d["patch"][n], float(d["half"][n]), ev, tuple(d["org"][n])))
            if stage1(rows[i], V2)[0]:
                continue
            r = m.decide()
            if r is None:
                continue
            idx = {int(f): j for j, f in enumerate(d["frame"])}
            s = np.average([d["sens"][idx[q.frame]] for q in r["looks"]], axis=0, weights=r["weights"])
            out.append([i, *r["offset"], r["score"], r["h_old"], r["h_new"], r["patches"], r["margin"], r["scale"], r["turn"]])
            sens.append(s)
    p = Path(ddir) / site; p.mkdir(parents=True, exist_ok=True)
    np.savez(p / f"{loop}.npz", table=np.array(out).reshape(-1, len(COLS)), sens=np.array(sens).reshape(-1, 8))
    return site, loop, len(out)


def fuse_loop(a):
    site, loop, ddir, out, score_min, every_m, seed = a
    rows = exam_rows(site, loop, seed)
    d = np.load(Path(ddir) / site / f"{loop}.npz")
    _, path = path_length(rows)
    last, n = -math.inf, 0
    for r, s in zip(d["table"], d["sens"]):
        i = int(r[0]); f = rows[i]
        if r[3] <= score_min or path[i] - last < every_m or stage1(f, V2)[0]:
            continue
        last, n = path[i], n + 1
        f.update(v2_reason="", v2_est_x=f["odo_x"] + r[1], v2_est_y=f["odo_y"] + r[2],
                 v2_raw_std=max(f["v2_raw_std"], V2.noise_floor_dn), v2_ncc_best=max(f["v2_ncc_best"], V2.ncc_best_min),
                 v2_ncc_margin=max(f["v2_ncc_margin"], V2.ncc_margin_min), fix_source="seq")
        f["v2_err_m"] = math.hypot(f["v2_est_x"] - f["true_x"], f["v2_est_y"] - f["true_y"])
        f.update(zip(attitude.FIELDS, s.tolist()))
    p = Path(out) / site / loop; p.mkdir(parents=True, exist_ok=True)
    with open(p / "frames.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    m = json.loads((SRC / site / loop / "metrics.json").read_text())
    m.update(attitude_error=dict(kind="persistent", seed=seed), relevelled=True,
             sequence=dict(score_min=score_min, every_m=every_m, fixes_added=n, config=SEQ.__dict__))
    (p / "metrics.json").write_text(json.dumps(m, indent=2))
    return site, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surfaces"); ap.add_argument("--decisions", required=True); ap.add_argument("--out")
    ap.add_argument("--ground", help="folder written by seq_ground.py"); ap.add_argument("--rule", default=RULE, choices=["tiles", "both", "any"])
    ap.add_argument("--sites", nargs="+"); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--score-min", type=float, default=SCORE_MIN); ap.add_argument("--every-m", type=float, default=EVERY_M)
    a = ap.parse_args(); dev = dev_sites(); sites = a.sites or dev
    assert all(s in dev for s in sites), "dev sites only"
    loops = [(s, f"loop{k:03d}") for s in sites for k in range(6)]
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        if a.surfaces:
            todo = [(s, l, a.surfaces, a.decisions, SEQ, a.ground, a.rule) for s, l in loops if not (Path(a.decisions) / s / f"{l}.npz").exists()]
            print(f"decided {sum(r[2] for r in pool.map(decide_loop, todo, chunksize=1))} sequences in {len(todo)} loops")
        if a.out:
            R = pool.map(fuse_loop, [(s, l, a.decisions, a.out, a.score_min, a.every_m, 0) for s, l in loops], chunksize=1)
            print("sequence fixes added:", {s: sum(n for t, n in R if t == s) for s in sites if any(n for t, n in R if t == s)})


if __name__ == "__main__":
    main()
