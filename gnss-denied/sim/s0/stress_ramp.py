"""Slow-drift wrong fixes ("ramps"): does the filter follow a wrong match that creeps away? DEV flights only, not the exam.

The exam injects constant offsets only. An independent review (research, 2026-12-23) found in synthetic flights that a wrong match reaching 30 m as a slow
drift is followed while healthy. Here ramps go into the real dev logs. Each event: every frame gives a confident wrong fix at truth + rate x elapsed time in a random
direction, for its duration, then the logged fixes return. "sparse" ramps replace only frames that had a usable fix.
Usage: python stress_ramp.py 'name: {"field": value}' ...    (overrides of the champion's FilterConfig)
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

RAMPS = [(0.1, 60), (0.1, 120), (0.3, 60), (0.3, 120), (1.0, 30), (1.0, 60)]                   # m/s, s


def ramp(rows, rate, seconds, rng, sparse=False):
    n = int(seconds * 2); s = int(rng.integers(40, max(41, len(rows) - n - 20))); a = rng.uniform(0, 2 * np.pi); out = []
    for i, r in enumerate(rows):
        if s <= i < s + n and (not sparse or stage1(r, champ.GATES)[0]):
            d = rate * (i - s) / 2
            r = dict(r, v2_reason="", v2_est_x=r["true_x"] + d * np.cos(a), v2_est_y=r["true_y"] + d * np.sin(a), v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2,
                     v2_ncc_margin=0.3, v2_agree_m=0.0)
        out.append(r)
    return out


def job(a):
    site, path, S = a
    rows, info, k = load(path), eg.map_info(site), int(path.parent.name[4:])
    if info["status"] != "certified":
        return None
    out = []
    for over in S:
        cfg, res = replace(champ.FILTER, map_bias_bound_m=champ.map_bound(info), **over), []
        for j, (rate, sec) in enumerate(RAMPS):
            for sparse in (False, True):
                fl = ramp(rows, rate, sec, np.random.default_rng([31, k, len(site), j]), sparse)
                o = run_filter(eg.hide_truth(fl), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, cfg, champ.GATES)
                e = np.array([np.hypot(q["est_x"] - t["true_x"], q["est_y"] - t["true_y"]) for q, t in zip(o, fl)]); pl = np.array([q["pl"] for q in o])
                res.append((int(((e > eg.ALERT_M) & (pl < eg.ALERT_M)).sum()), int((e > pl).sum())))
        out.append(res)
    return site, out


def main():
    names, S = zip(*[(x.split(":", 1)[0], json.loads(x.split(":", 1)[1])) for x in sys.argv[1:]])
    dev = [s for s, m in json.loads(eg.LOCK.read_text())["sites"].items() if m["split"] == "dev"]
    with Pool(3) as pool:
        R = [r for r in pool.map(job, [(s, p / "frames.csv", S) for s in dev for p in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1) if r]
    print(f"{len(R)} dev flights on certified maps; hazardous outputs (flights with any) / misleading outputs")
    print("| Setting | Ramp fixes | " + " | ".join(f"{r:g} m/s x {t} s = {r * t:.0f} m" for r, t in RAMPS) + " |\n|---|---|" + "---|" * len(RAMPS))
    for i, n in enumerate(names):
        for sp in (0, 1):
            c = [[r[1][i][2 * j + sp] for r in R] for j in range(len(RAMPS))]
            print(f"| {n} | {'only where a fix existed' if sp else 'every frame'} | " + " | ".join(f"{sum(q[0] for q in x)} ({sum(q[0] > 0 for q in x)}) / {sum(q[1] for q in x)}" for x in c) + " |")
    good = [s for s in {r[0] for r in R} if s in ("amboy", "west_texas", "garden_city", "kelso_mixed")]
    print("flights with a hazard, first setting, every frame, by site:", {s: [sum(r[1][0][2 * j][0] > 0 for r in R if r[0] == s) for j in range(len(RAMPS))] for s in sorted({r[0] for r in R})})


if __name__ == "__main__":
    main()
