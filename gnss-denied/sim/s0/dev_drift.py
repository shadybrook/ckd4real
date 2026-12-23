"""Marks B4 and B5 of results/vio_drift/PASS_MARKS.md in one pass: the estimate is the same for every form of the protection level, so one run of the filter scores all of them.
Development only (exam dev split with the locked scorer's own flights and injections, or the 780 random development flights, natural). The decision itself is made by the locked scorer.
Usage: python dev_drift.py dev|random [--workers 1]"""
import argparse
import json
import math
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import run_filter
from evaluate_v2 import load
from swarm_replay import COLS, WAVE

V = 0.05
FORMS = {"champion": lambda k, a, b: k, "exact": lambda k, a, b: k + a, "simple": lambda k, a, b: k + b}
LEVEL = champ.FILTER.healthy_pl_m


def score(rows, info):
    fr = eg.hide_truth(rows)
    if info["status"] != "certified":
        fr = [dict(f, v2_reason="map_uncertified") for f in fr]
    cfg = replace(champ.FILTER, map_bias_bound_m=champ.map_bound(info), pl_vio_mps=V, pl_vio_age_mps=V)
    o = run_filter(fr, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, cfg, champ.GATES)
    e = np.array([math.hypot(q["est_x"] - r["true_x"], q["est_y"] - r["true_y"]) for q, r in zip(o, rows)])
    a, b = np.array([q["drift"] for q in o]).T; k = np.array([q["pl"] for q in o]) - a - b
    return {n: (int((f(k, a, b) < LEVEL).sum()), int(((f(k, a, b) < LEVEL) & (e > LEVEL)).sum()), int((e > f(k, a, b)).sum()), len(o)) for n, f in FORMS.items()}


def dev_job(a):
    site, path = a
    rows, info, rng = load(Path(path) / "frames.csv"), eg.map_info(site), np.random.default_rng([eg.INJ_SEED, int(path[-3:]), len(site)])
    return site, score(rows, info), {k: score(eg.inject(rows, n, rng), info) for k, n in eg.INJECT.items()}


def random_job(path):
    r = json.loads(Path(path).read_text())
    if not r.get("flights"):
        return None
    z, tot = np.load(path.replace(".json", ".npz")), {n: np.zeros(4, int) for n in FORMS}
    for f in r["flights"]:                                                      # loaded as in swarm_replay.job
        c = {q: z[f"{f['k']}/{q}"].astype(float) for q in COLS}; why = z[f"{f['k']}/v2_reason"]
        rows = [dict({q: (None if np.isnan(c[q][i]) else c[q][i]) for q in COLS}, v2_reason=str(why[i])) for i in range(len(why))]
        for n, x in score(rows, dict(map_bias_bound_m=r["map_bound_m"], status=r["map_status"])).items():
            tot[n] += x
    return r["site"], tot, {}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("dev", "random")); ap.add_argument("--workers", type=int, default=1); a = ap.parse_args()
    if a.what == "dev":
        lock = json.loads(eg.LOCK.read_text())["sites"]; terrain = {s: m["terrain"] for s, m in lock.items() if m["split"] == "dev"}
        J, f = [(s, str(p)) for s in terrain for p in sorted((eg.GAUNTLET / s).glob("loop*")) if (p / "metrics.json").exists()], dev_job
    else:
        J, f, terrain = [str(p) for p in sorted(WAVE.glob("r*.json"))], random_job, None
    with Pool(a.workers) as pool:
        R = [x for x in pool.map(f, J, chunksize=2) if x]
    print(f"{a.what}: {len(R)} {"flights" if terrain else "sites"}\n| Form | Available % | Natural hazardous / misleading | Injected: " + " / ".join(eg.INJECT) + " | Sum |\n|---|---|---|---|---|")
    for n in FORMS:
        S, inj = {}, Counter()
        for s, nat, i in R:
            q = S.setdefault(s, [0, 0]); q[0] += nat[n][0]; q[1] += nat[n][3]; inj.update({k: v[n][1] for k, v in i.items()})
        if terrain:
            av = np.mean([np.mean([S[s][0] / S[s][1] for s in S if terrain[s] == c]) for c in {terrain[s] for s in S}])
        else:
            av = np.mean([q[0] / q[1] for q in S.values()])
        print(f"| {n} | {100 * av:.2f} | {sum(x[1][n][1] for x in R)} / {sum(x[1][n][2] for x in R)} | " + " / ".join(str(inj[k]) for k in eg.INJECT) + f" | {sum(inj.values())} |")


if __name__ == "__main__":
    main()
