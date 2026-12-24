"""Sequence fixes into the flights: where a frame has no usable single-frame fix, use the strip's (seq_match.py).

Order of the pipeline: matcher -> frontend.py -> rederive_flights.py --relevel -> THIS. The first three are run
here exactly as for the exam flights (same function, same random stream), so every frame without a sequence
fix is identical to results/gauntlet. The surfaces got the same attitude substitution and terrain lookup frame by
frame before they were added (seq_surfaces.py), so a sequence fix carries the persistent attitude error too.

A sequence fix goes into the ordinary v2_* columns with the gates' minimum passing values, like a frontend.py
agreement: the filter cannot tell it from a single-frame fix, and an injected wrong match replaces it. fix_d*
become the strip's weighted mean: that is how far a persistent attitude error moves the strip's fix.

SCORE_MIN = 1.0: worst wrong score on dev 0.87 (a decoy strip; real strips 0.27, flagged map of ozarks aside), padded.
See `--calibrate`.
EVERY_M: neighbouring strips share most of their ground, so their errors are nearly the same error. The filter
counts every fix as new evidence, so at most one is issued per EVERY_M metres flown. Measured at chandler: worst
error 3.0 of the filter's own sigma at 40 m, 4.3 at 20 m, 4.9 at 10 m (more availability, less honest).

Usage: python seq_fuse.py --surfaces DIR --ground DIR --decisions DIR --out DIR [--sites ...] [--score-min S] [--every-m M]
       python seq_fuse.py --decisions DIR --calibrate [--decoys DIR DIR]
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
from seq_surfaces import CELL_M, SRC, dev_sites
from stress_stuck import worse_vio

SEQ = SeqConfig(length_m=400.0, scale_sigma=0.01, turn_sigma=0.0175)
SCORE_MIN = 1.0
EVERY_M = 40.0
RULE = "any"                                # seq_ground.usable; "tiles" = frontend.StableGround
COLS = ["frame", "off_x", "off_y", "score", "h_old", "h_new", "patches", "margin", "scale", "turn", "spread"]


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
    """Sequence decision at every frame that has a surface and no usable single-frame fix.

    Stress options: rule "none" = every patch votes and every frame is decided (decoy runs); vio > 1 = VIO heading
    drift that many times the simulated one (stress_stuck.worse_vio)."""
    site, loop, sdir, ddir, cfg, gdir, rule, vio = a
    d = np.load(Path(sdir) / site / f"{loop}.npz")
    rows = load(SRC / site / loop / "frames.csv")
    odo0, path = path_length(rows)
    odo = odo0 if vio == 1 else path_length(worse_vio(rows, vio))[0]
    ground = None if rule == "none" else StableGround(site) if rule == "tiles" else HeldStill(site, gdir, rule)
    out, sens = [], []
    if ground is None or np.any(ground.ok):
        m = SequenceMatcher(cfg, ground and ground.stable)
        v2, st = d["v2"], d["st"]
        for n, i in enumerate(d["frame"]):
            if np.isfinite(v2[n]).mean() < 0.5:                  # mostly off the map (decoys only)
                continue
            moved = odo0[i] - odo[i]                             # 0 unless vio > 1: offsets are relative to the VIO
            ev = (rank_evidence(v2[n].astype(np.float32)) + rank_evidence(st[n].astype(np.float32))) / 2
            m.add(Look(int(i), path[i], odo[i], d["centre"][n] + moved, d["patch"][n], float(d["half"][n]), ev,
                       tuple(d["org"][n] + np.round(moved / CELL_M).astype(int))))
            if ground is not None and stage1(rows[i], V2)[0]:
                continue
            r = m.decide()
            if r is None:
                continue
            idx = {int(f): j for j, f in enumerate(d["frame"])}
            s = np.average([d["sens"][idx[q.frame]] for q in r["looks"]], axis=0, weights=r["weights"])
            out.append([i, *(r["offset"] - moved), r["score"], r["h_old"], r["h_new"], r["patches"], r["margin"], r["scale"], r["turn"], r["spread"]])
            sens.append(s)
    p = Path(ddir) / site; p.mkdir(parents=True, exist_ok=True)
    np.savez(p / f"{loop}.npz", table=np.array(out).reshape(-1, len(COLS)), sens=np.array(sens).reshape(-1, 8))
    return site, loop, len(out)


def fuse_loop(a):
    site, loop, ddir, out, score_min, every_m, seed, vio = a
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
    if vio != 1:                                                  # stored offsets refer to the logged VIO, so change it last
        rows = worse_vio(rows, vio)
    p = Path(out) / site / loop; p.mkdir(parents=True, exist_ok=True)
    with open(p / "frames.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    m = json.loads((SRC / site / loop / "metrics.json").read_text())
    m.update(attitude_error=dict(kind="persistent", seed=seed), relevelled=True,
             sequence=dict(score_min=score_min, every_m=every_m, fixes_added=n, config=SEQ.__dict__))
    (p / "metrics.json").write_text(json.dumps(m, indent=2))
    return site, n


def to_channel(base, strips):
    """The flight without strips, plus each strip fix in its own channel (estimator.strip_fix). A row is a strip's if strips changed it."""
    cols = ["v2_est_x", "v2_est_y", *attitude.FIELDS]
    return [dict(b, reason="strip:" + " ".join(repr(float(q[c])) for c in cols)) if (q["v2_est_x"], q["v2_reason"]) != (b["v2_est_x"], b["v2_reason"]) else b for b, q in zip(base, strips)]


def errors(ddir, site):
    """(score, distance to the true position) of every stored decision. Truth: scoring and calibration only."""
    out = []
    for p in sorted((Path(ddir) / site).glob("loop*.npz")):
        rows = load(SRC / site / p.stem / "frames.csv")
        for r in np.load(p)["table"]:
            f = rows[int(r[0])]
            out.append((r[3], math.hypot(f["odo_x"] + r[1] - f["true_x"], f["odo_y"] + r[2] - f["true_y"])))
    return np.array(out).reshape(-1, 2)


def calibrate(ddir, decoys, sites):
    """Leave one site out: threshold = worst score of a wrong (> 10 m) sequence on the OTHER sites, real strips and
    decoys alike, then tried on the site left out. As in calibrate_fusion.py, sites whose map is flagged (bound > 6 m:
    ozarks) are tried but do not enter the fit: there a right match is already metres off."""
    E = {s: errors(ddir, s) for s in sites}
    D = {s: np.concatenate([np.load(p)["table"][:, 3] for q in decoys for p in sorted((Path(q) / s).glob("loop*.npz"))] or [np.zeros(0)]) for s in sites}
    worst = {s: max([0.0, *E[s][E[s][:, 1] > 10, 0], *D[s]]) for s in sites}
    print("| Site | Strips decided | Worst wrong score: real / decoy (decoy strips) | Threshold from others | Accepted, > 10 m wrong; decoys accepted | At SCORE_MIN: accepted, error median / 95% / max, > 10 m; decoys |")
    print("|---|---|---|---|---|---|")
    for s in sites:
        th = max(v for q, v in worst.items() if q != s and eg.map_info(q)["map_bias_bound_m"] <= 6.0); e, d = E[s], D[s]
        real = max([0.0, *e[e[:, 1] > 10, 0]])
        a, b = e[e[:, 0] > th, 1], e[e[:, 0] > SCORE_MIN, 1]
        q = f"{np.median(b):.1f} / {np.percentile(b, 95):.1f} / {b.max():.1f}" if len(b) else "-"
        print(f"| {s} | {len(e)} | {real:.2f} / {max([0.0, *d]):.2f} ({len(d)}) | {th:.2f} | {len(a)}, {(a > 10).sum()}; {(d > th).sum()} | {len(b)}, {q}, {(b > 10).sum()}; {(d > SCORE_MIN).sum()} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surfaces"); ap.add_argument("--decisions", required=True); ap.add_argument("--out")
    ap.add_argument("--ground", help="folder written by seq_ground.py"); ap.add_argument("--rule", default=RULE, choices=["tiles", "both", "any", "none"])
    ap.add_argument("--sites", nargs="+"); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--score-min", type=float, default=SCORE_MIN); ap.add_argument("--every-m", type=float, default=EVERY_M)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--vio", type=float, default=1.0)
    ap.add_argument("--calibrate", action="store_true"); ap.add_argument("--decoys", nargs="*", default=[])
    a = ap.parse_args(); dev = dev_sites(); sites = a.sites or dev
    assert all(s in dev for s in sites), "dev sites only"
    if a.calibrate:
        return calibrate(a.decisions, a.decoys, sites)
    loops = [(s, f"loop{k:03d}") for s in sites for k in range(6)]
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        if a.surfaces:
            todo = [(s, l, a.surfaces, a.decisions, SEQ, a.ground, a.rule, a.vio) for s, l in loops if not (Path(a.decisions) / s / f"{l}.npz").exists()]
            print(f"decided {sum(r[2] for r in pool.map(decide_loop, todo, chunksize=1))} sequences in {len(todo)} loops")
        if a.out:
            R = pool.map(fuse_loop, [(s, l, a.decisions, a.out, a.score_min, a.every_m, a.seed, a.vio) for s, l in loops], chunksize=1)
            print("sequence fixes added:", {s: sum(n for t, n in R if t == s) for s in sites if any(n for t, n in R if t == s)})


if __name__ == "__main__":
    main()
