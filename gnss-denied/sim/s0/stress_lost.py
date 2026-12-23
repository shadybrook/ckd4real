"""Hover first, then a wrong match as the vehicle starts to move: the case that captured the filter in the closed loop. DEV sites only.

Each exam flight gets a HOVER_S long hover in front (the first frame's position, correct matches with that flight's own fix errors), then flies as
logged, with one wrong match OFFSET_M away for the first 10-120 s of motion. Diagnostic, not the exam.
Usage: python stress_lost.py 'name: {"field": value}' ...      (overrides of the champion's FilterConfig)
"""
import json
import sys
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import run_filter
from evaluate_v2 import load
from gates import stage1

HOVER_S, OFFSETS_M, SECONDS = 60.0, (15.0, 30.0, 60.0), (0, 10, 30, 60, 90, 120)


def job(a):
    site, path, settings = a
    rows, info, out = load(path), eg.map_info(site), []
    if info["status"] != "certified":
        return None
    good = [r for r in rows if stage1(r, champ.GATES)[0]]
    if len(good) < 0.5 * len(rows):
        return None                                                       # no matches in the hover either: nothing to remember
    rng, f0, n = np.random.default_rng(11), good[0], int(HOVER_S * 2)
    pre = []
    for i in range(n):
        g = good[rng.integers(len(good))]
        pre.append(dict(f0, t=rows[0]["t"] - (n - i) * 0.5, true_x=rows[0]["true_x"], true_y=rows[0]["true_y"], odo_x=rows[0]["odo_x"], odo_y=rows[0]["odo_y"],
                        v2_est_x=rows[0]["true_x"] + 0.3 * (g["v2_est_x"] - g["true_x"]) + 0.7 * (f0["v2_est_x"] - f0["true_x"]),
                        v2_est_y=rows[0]["true_y"] + 0.3 * (g["v2_est_y"] - g["true_y"]) + 0.7 * (f0["v2_est_y"] - f0["true_y"])))
    ang = rng.uniform(0, 2 * np.pi)
    for over in settings:
        res = {}
        for sec in SECONDS:
            hz = mi = 0; back = []
            for off in OFFSETS_M if sec else OFFSETS_M[:1]:
                fl = pre + [dict(r, v2_reason="", v2_est_x=r["true_x"] + off * np.cos(ang), v2_est_y=r["true_y"] + off * np.sin(ang), v2_raw_std=20.0, v2_ncc_best=0.5,
                                 v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0) if r["t"] - rows[0]["t"] < sec else r for r in rows]
                o = run_filter(eg.hide_truth(fl), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M,
                               replace(champ.FILTER, map_bias_bound_m=float(info["map_bias_bound_m"]), **over), champ.GATES)
                e = np.array([np.hypot(q["est_x"] - t["true_x"], q["est_y"] - t["true_y"]) for q, t in zip(o, fl)]); pl = np.array([q["pl"] for q in o])
                hz += int(((e > eg.ALERT_M) & (pl < eg.ALERT_M)).sum()); mi += int((e > pl).sum())
                ok = np.flatnonzero((pl < eg.ALERT_M) & (e < eg.ALERT_M) & (np.arange(len(e)) >= n)); back.append((ok[0] - n) / 2 if len(ok) else np.nan)
            res[sec] = (hz, mi, hz > 0, float(np.mean(back)))
        out.append(res)
    return site, out


def main():
    names, S = zip(*[(x.split(":", 1)[0], json.loads(x.split(":", 1)[1])) for x in sys.argv[1:]])
    dev = [s for s, m in json.loads(eg.LOCK.read_text())["sites"].items() if m["split"] == "dev"]
    with Pool(4) as pool:
        R = [r for r in pool.map(job, [(s, p / "frames.csv", S) for s in dev for p in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1) if r]
    print(f"{len(R)} flights at {sorted({r[0] for r in R})}, offsets {OFFSETS_M} m summed\n| Setting | " + " | ".join(f"{s} s" for s in SECONDS) + " |\n|---|" + "---|" * len(SECONDS))
    for i, n in enumerate(names):
        c = [[r[1][i][s] for r in R] for s in SECONDS]
        print(f"| {n}: hazardous outputs (flights) | " + " | ".join(f"{sum(q[0] for q in x)} ({sum(q[2] for q in x)})" for x in c) + " |")
        print(f"| {n}: misleading | " + " | ".join(str(sum(q[1] for q in x)) for x in c) + " |")
        print(f"| {n}: healthy after, s (median) | " + " | ".join(f"{np.nanmedian([q[3] for q in x]):.0f}" for x in c) + " |")


if __name__ == "__main__":
    main()
