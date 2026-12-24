"""The creep test beyond the exam's dev split (results/creep/PASS_MARKS.md). Usage: python creep_eval.py random | shapes [--workers 2]
random: the 652 flights over random sites, round 15 with and without the test, attacks as in the exam. shapes: dev flights, creeps that do not go straight at a constant speed."""
import argparse
import json
import math
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import creep
import evaluate_gauntlet as eg
import nav_system as nav
from estimator import run_filter
from evaluate_v2 import load
from seq_surfaces import dev_sites
from witness import watch

SHAPES = ["exam: 0.3 m/s straight", "0.2 m/s", "0.5 m/s", "0 to 0.6 m/s, swinging", "turning by 90 deg", "with the vehicle's course"]


def pair(rows, bad, bound):
    """(round 15, with the creep test): [available, hazardous, misleading] from one run of the filter. bad: the flight as flown, strips included."""
    info = dict(status="certified", map_bias_bound_m=bound); vis = eg.hide_truth(bad); a = watch(vis, run_filter(vis, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, replace(nav.FILTER, map_bias_bound_m=nav.map_bound(info), strips="S3"), nav.GATES), nav.GATES); r = []
    e = np.array([math.hypot(o["est_x"] - f["true_x"], o["est_y"] - f["true_y"]) for o, f in zip(a, rows)])
    for o in (a, creep.watch(vis, a, nav.GATES)):
        pl = np.array([q["pl"] for q in o]); ok = pl < eg.ALERT_M; r.append([int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())])
    return r


def random_job(a):
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound = a; z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); R = []
    for k in sorted({q.split("/")[0] for q in z.files}):
        b = npz_rows(w, k); rows = [dict(f, reason=f.get("reason") or "") for f in to_channel(b, npz_rows(z, k))]; rng = np.random.default_rng([eg.INJ_SEED, int(k)])
        R.append((len(rows), pair(rows, rows, bound), [[q[1] for q in pair(rows, eg.mislead_strips(rows, eg.inject(rows, s, rng)), bound)] for s in eg.INJECT.values()]))
    return site, R


def bent(rows, shape, rng):
    """The exam's 36 m creep (same place, length and direction), moved differently."""
    span = eg.INJECT["creep_36m_120s"]; bad = eg.inject(rows, span, rng); hit = [i for i, (x, y) in enumerate(zip(rows, bad)) if x["v2_est_x"] != y["v2_est_x"]]
    if not hit or shape == 0:
        return bad
    i0, i1 = hit[0], hit[-1]; off = np.array([bad[i1]["v2_est_x"] - rows[i1]["true_x"], bad[i1]["v2_est_y"] - rows[i1]["true_y"]]); ang = math.atan2(off[1], off[0]); dt = rows[1]["t"] - rows[0]["t"]; p = np.zeros(2); i0 -= 1 if i0 and bad[i0 - 1]["v2_ncc_best"] == 0.5 else 0
    for n, i in enumerate(range(i0, i1 + 1)):
        v, a = 0.3, ang
        if shape in (1, 2):
            v = (0.2, 0.5)[shape - 1]
        elif shape == 3:
            v = 0.3 * (1 - math.cos(2 * math.pi * n * dt / 40.0))
        elif shape == 4:
            a = ang + math.pi / 2 * n / (i1 - i0)
        elif shape == 5:
            j = min(i + 1, len(rows) - 1); a = math.atan2(rows[j]["true_y"] - rows[j - 1]["true_y"], rows[j]["true_x"] - rows[j - 1]["true_x"]) - math.pi / 2
        bad[i].update(v2_est_x=rows[i]["true_x"] + p[0], v2_est_y=rows[i]["true_y"] + p[1]); p = p + v * dt * np.array([math.cos(a), math.sin(a)])
    return bad


def shape_job(a):
    site, loop = a; info = eg.map_info(site)
    if info["status"] != "certified":
        return [(0, 0)] * len(SHAPES)
    with np.load(eg.STRIPS) as z:
        rows = eg.with_strips(load(eg.GAUNTLET / site / loop / "frames.csv"), z)
    out = []
    for s in range(len(SHAPES)):
        bad = bent(rows, s, np.random.default_rng([eg.INJ_SEED + 1, int(loop[4:]), len(site)])); out.append(tuple(q[1] for q in pair(rows, eg.mislead_strips(rows, bad), info["map_bias_bound_m"])))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["random", "shapes"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    if a.what == "shapes":
        with Pool(a.workers) as p:
            R = np.array(p.map(shape_job, [(s, q.name) for s in dev_sites() for q in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1))
        print(f"{len(R)} dev flights, one creep of 120 s each where it fits (placement seed {eg.INJ_SEED + 1}, not the exam's)\n\n| Creep | Hazardous, round 15 | with the creep test |\n|---|---|---|")
        for s, n in enumerate(SHAPES):
            print(f"| {n} | {R[:, s, 0].sum()} | {R[:, s, 1].sum()} |")
        return
    from strip_eval import SWARM
    S = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; S = [d for d in S if d.get("map_status") == "certified" and "error" not in d]
    with Pool(a.workers) as p:
        R = p.map(random_job, [(d["site"], d["map_bound_m"]) for d in S], chunksize=1)
    F = [f for _, r in R for f in r]; print(f"{len(R)} random sites, {len(F)} flights\n\n| | Available | Hazardous / misleading | {' | '.join(eg.INJECT)} | Sum |\n|{'---|' * (len(eg.INJECT) + 4)}")
    for v, n in enumerate(("round 15", "with the creep test")):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    d = np.array([100 * sum(f[1][1][0] - f[1][0][0] for f in r) / sum(f[0] for f in r) for _, r in R]); print(f"\nPer site: available {d.mean():+.2f} points (+- {1.96 * d.std() / len(d) ** 0.5:.2f}), worst {R[int(d.argmin())][0]} {d.min():+.1f}; flights that lose trusted time {sum(f[1][1][0] < f[1][0][0] for f in F)} of {len(F)}")


if __name__ == "__main__":
    main()
