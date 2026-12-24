"""Two systems on the 652 random flights (wave pool, no test site) with the locked exam's own attacks. Usage: python random_score.py nav_system_creep1 nav_system_memory1 [--workers 2]"""
import argparse
import importlib
import json
import math
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
from strip_eval import SWARM, npz_rows, to_channel


def score(S, rows, bound):
    """For both systems (available, hazardous, misleading). The second is the first plus a watch on its outputs, so the filter runs once."""
    vis = eg.hide_truth(rows); o = S[0].navigate(vis, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=dict(status="certified", map_bias_bound_m=bound)); r = []
    e = np.array([math.hypot(q["est_x"] - f["true_x"], q["est_y"] - f["true_y"]) for q, f in zip(o, rows)])
    for x in (o, S[1].watch(vis, o, S[1].GATES)):
        pl = np.array([q["pl"] for q in x]); ok = pl < eg.ALERT_M; r.append((int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())))
    return r


def job(a):
    names, site, bound = a; S = [importlib.import_module(n) for n in names]; assert S[1].champion is S[0]; z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); R = []
    for k in sorted({q.split("/")[0] for q in z.files}):
        rows = [dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))]; rng = np.random.default_rng([eg.INJ_SEED, int(k)]); A = [eg.mislead_strips(rows, eg.inject(rows, s, rng)) for s in eg.INJECT.values()]
        R.append((len(rows), score(S, rows, bound), [[q[1] for q in score(S, b, bound)] for b in A]))
    return site, R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("systems", nargs=2); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    D = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; D = [d for d in D if d.get("map_status") == "certified" and "error" not in d]
    with Pool(a.workers) as p:
        R = p.map(job, [(a.systems, d["site"], d["map_bound_m"]) for d in D], chunksize=1)
    F = [f for _, r in R for f in r]; print(f"{len(R)} random sites, {len(F)} flights\n\n| | Available | Hazardous / misleading | {' | '.join(eg.INJECT)} | Sum |\n|{'---|' * (len(eg.INJECT) + 4)}")
    for v, n in enumerate(a.systems):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    d = np.array([100 * sum(f[1][1][0] - f[1][0][0] for f in r) / sum(f[0] for f in r) for _, r in R]); print(f"\nPer site, second against first: available {d.mean():+.2f} points (+- {1.96 * d.std() / len(d) ** 0.5:.2f}), worst {R[int(d.argmin())][0]} {d.min():+.1f}; flights that lose trusted time {sum(f[1][1][0] < f[1][0][0] for f in F)} of {len(F)}")


if __name__ == "__main__":
    main()
