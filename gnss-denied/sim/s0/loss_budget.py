"""Where does trusted time go? Read from flights already logged (random development sites with a certified map, wave 1). Diagnosis only: none of the variants is a candidate, and those marked
"ceiling" are unsafe or use the truth on purpose. They say how much a repair could bring at most.

Usage: python loss_budget.py --out FILE.json [--loop 0] [--workers 2]"""
import argparse
import json
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import nav_system as nav
from estimator import run_filter
from gates import stage1
from strip_eval import SWARM, npz_rows

RIGHT_M = 10.0
KINDS = ["matches used, level still too high", "right matches there, proof still asked", "right matches there, refused as suspect", "ground passed the matcher only in part (gap under 160 m)", "nothing to match for 160 m or more"]


def right(f):
    return f["v2_est_x"] is not None and np.hypot(f["v2_est_x"] - f["true_x"], f["v2_est_y"] - f["true_y"]) < RIGHT_M


def budget(rows, out):
    """Each frame with the level at 15 m or more gets one cause, judged over the last 160 m flown."""
    xy = np.array([[f["odo_x"], f["odo_y"]] for f in rows]); path = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; ok = np.array([stage1(f, nav.GATES)[0] for f in rows]); why = [o["reason"] for o in out]; n = dict.fromkeys(KINDS, 0)
    for i, o in enumerate(out):
        if o["pl"] < eg.ALERT_M:
            continue
        w = [j for j in range(i, -1, -1) if path[i] - path[j] <= 160.0]; a = [j for j in w if ok[j]]
        if not a:
            n[KINDS[4]] += 1
        elif path[i] - path[a[0]] > 80.0:
            n[KINDS[3]] += 1
        elif any(out[j]["used"] for j in a):
            n[KINDS[0]] += 1
        elif sum(why[j] in ("suspect", "innovation_gate") for j in a) > len(a) / 2:
            n[KINDS[2]] += 1
        else:
            n[KINDS[1]] += 1
    return n


def job(a):
    site, bound, loop = a; z = np.load(SWARM / "wave1" / f"{site}.npz"); ks = sorted({q.split("/")[0] for q in z.files}); rows = npz_rows(z, ks[loop]); vis = eg.hide_truth(rows); init = (rows[0]["prior_x"], rows[0]["prior_y"]); cfg = replace(nav.FILTER, map_bias_bound_m=nav.map_bound(dict(map_bias_bound_m=bound)))
    base = run_filter(vis, init, 25.0, cfg, nav.GATES); n = len(rows); av = lambda o: sum(q["pl"] < eg.ALERT_M for q in o); err = lambda o: sum(q["pl"] < eg.ALERT_M and np.hypot(q["est_x"] - f["true_x"], q["est_y"] - f["true_y"]) > eg.ALERT_M for q, f in zip(o, rows))
    strict = [stage1(f, nav.GATES)[0] for f in rows]; loc = [f["v2_est_x"] is not None and not f["v2_reason"] for f in rows]; r = [right(f) for f in rows]
    oracle = [dict(f, v2_ncc_best=max(f["v2_ncc_best"], 0.5), v2_ncc_margin=max(f["v2_ncc_margin"], 0.3), v2_raw_std=max(f["v2_raw_std"], 20.0)) if q and l else dict(f, v2_reason=f["v2_reason"] or "wrong") for f, q, l in zip(vis, r, loc)]
    var = dict(no_proof=run_filter(vis, init, 25.0, replace(cfg, skeptic=0.0), nav.GATES), known_start=run_filter(vis, (rows[0]["true_x"], rows[0]["true_y"]), 3.0, cfg, nav.GATES), perfect_gate=run_filter(oracle, init, 25.0, cfg, nav.GATES), bound_2m=run_filter(vis, init, 25.0, replace(cfg, map_bias_bound_m=2.0), nav.GATES),
               perfect_gate_no_proof=run_filter(oracle, init, 25.0, replace(cfg, skeptic=0.0), nav.GATES))
    first = next((i for i, q in enumerate(base) if q["pl"] < eg.ALERT_M), None)
    return dict(site=site, frames=n, available=av(base), budget=budget(rows, base), first=first, bound=bound, variants={k: [av(o), err(o)] for k, o in var.items()}, passed_right=sum(s and q for s, q in zip(strict, r)), passed_wrong=sum(s and not q for s, q in zip(strict, r)), refused_right=sum(not s and q and l for s, q, l in zip(strict, r, loc)), refused_wrong=sum(not s and not q and l for s, q, l in zip(strict, r, loc)), no_patch=sum(not l for l in loc))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--loop", type=int, default=0); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    S = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; S = [d for d in S if d.get("map_status") == "certified" and "error" not in d]
    with Pool(a.workers) as pool:
        R = list(pool.imap_unordered(job, [(d["site"], d["map_bound_m"], a.loop) for d in S], chunksize=2))
    Path(a.out).write_text(json.dumps(R, indent=0, default=lambda q: q.item())); N = sum(r["frames"] for r in R); print(f"{len(R)} sites, {N} frames, available {100 * sum(r['available'] for r in R) / N:.1f} %")
    for k in KINDS:
        print(f"  {100 * sum(r['budget'][k] for r in R) / N:5.1f} %  {k}")
    for k in R[0]["variants"]:
        print(f"  {k}: available {100 * sum(r['variants'][k][0] for r in R) / N:.1f} %, hazardous {sum(r['variants'][k][1] for r in R)}")
    print("  frames: matcher right and passed {:.1f} %, right but refused {:.1f} %, wrong and refused {:.1f} %, wrong but passed {:.2f} %, no usable picture or window {:.1f} %".format(*(100 * sum(r[k] for r in R) / N for k in ("passed_right", "refused_right", "refused_wrong", "passed_wrong", "no_patch"))))


if __name__ == "__main__":
    main()
