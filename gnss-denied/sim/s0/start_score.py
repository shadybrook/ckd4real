"""The memory test with the start as evidence (results/stuck/PASS_MARKS.md, second try). Start as in the closed loop: true position plus 2 m per axis, told 3 m (px4/flight.py).
Usage: python start_score.py same | dev | shapes | random [--workers 2]
same: with the exam's start (25 m) nav_system_memory2 equals nav_system_memory1 in every number. dev: the exam's attacks. shapes: stuck_shapes.py's lengths. random: the 652 random flights."""
import argparse
import json
import math
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import memory
import nav_system_creep1 as champion
import nav_system_memory1 as m1
import nav_system_memory2 as m2
import stuck_shapes
from evaluate_v2 import load
from seq_surfaces import dev_sites

REAL_M, TOLD_M, SEED = 2.0, 3.0, 77
NAMES = ["round 16", "+ memory", "+ memory + start"]


def three(rows, init, info):
    """[(available, hazardous, misleading)] for round 16, with the memory test, with the start too."""
    vis = eg.hide_truth(rows); o = champion.navigate(vis, init, TOLD_M, map_info=info); e = np.array([math.hypot(q["est_x"] - f["true_x"], q["est_y"] - f["true_y"]) for q, f in zip(o, rows)]); r = []
    for x in (o, memory.watch(vis, o, champion.GATES), memory.watch(vis, o, champion.GATES, (init, TOLD_M))):
        pl = np.array([q["pl"] for q in x]); ok = pl < eg.ALERT_M; r.append((int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())))
    return r


def start(rows, *key):
    return tuple(np.array([rows[0]["true_x"], rows[0]["true_y"]]) + np.random.default_rng([SEED, *key]).normal(0, REAL_M, 2))


def dev_rows(site, loop):
    with np.load(eg.STRIPS) as z:
        return eg.with_strips(load(eg.GAUNTLET / site / loop / "frames.csv"), z)


def dev_job(a):
    site, loop, what = a; info = eg.map_info(site); rows = dev_rows(site, loop); n = int(loop[4:])
    if what == "same":
        rng = np.random.default_rng([eg.INJ_SEED, n, len(site)]); A = [rows, *(eg.mislead_strips(rows, eg.inject(rows, k, rng)) for k in eg.INJECT.values())]; p = (rows[0]["prior_x"], rows[0]["prior_y"])
        for r in A[::3]:
            v = eg.hide_truth(r); assert m1.navigate(v, p, eg.INIT_SIGMA_M, map_info=info) == m2.navigate(v, p, eg.INIT_SIGMA_M, map_info=info), (site, loop)
        return len(rows) * len(A[::3])
    if info["status"] != "certified":
        return None
    init = start(rows, n, len(site))
    if what == "shapes":
        B = [stuck_shapes.burst(rows, *k, np.random.default_rng([2025, j, n, len(site)])) for j, k in enumerate(stuck_shapes.KINDS)]
    else:
        rng = np.random.default_rng([eg.INJ_SEED, n, len(site)]); B = [eg.inject(rows, k, rng) for k in eg.INJECT.values()]
    return len(rows), three(rows, init, info), [[q[1] for q in three(eg.mislead_strips(rows, b), init, info)] if b else [0, 0, 0] for b in B]


def random_job(a):
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound = a; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); R = []
    for k in sorted({q.split("/")[0] for q in z.files}):
        rows = [dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))]; rng = np.random.default_rng([eg.INJ_SEED, int(k)]); init = start(rows, int(k), int(site[1:]))
        R.append((len(rows), three(rows, init, info), [[q[1] for q in three(eg.mislead_strips(rows, eg.inject(rows, s, rng)), init, info)] for s in eg.INJECT.values()]))
    return R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["same", "dev", "shapes", "random"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    with Pool(a.workers) as p:
        if a.what == "random":
            from strip_eval import SWARM
            D = [json.loads(q.read_text()) for q in sorted((SWARM / "wave2_strips").glob("r*.json"))]; F = [f for r in p.map(random_job, [(d["site"], d["map_bound_m"]) for d in D if d.get("map_status") == "certified" and "error" not in d], chunksize=1) for f in r]
        else:
            F = [f for f in p.map(dev_job, [(s, q.name, a.what) for s in dev_sites() for q in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1) if f]
    if a.what == "same":
        print(f"start known to 25 m, dev, without attack and with stuck_30s, creep_36m_120s: {sum(F)} frames, nav_system_memory2 = nav_system_memory1 in every number"); return
    K = [f"{s} s, {lo}-{hi} m" for s, lo, hi in stuck_shapes.KINDS] if a.what == "shapes" else list(eg.INJECT)
    print(f"{a.what}: {len(F)} flights, start {REAL_M:g} m wrong per axis, told {TOLD_M:g} m\n\n| | Available | Hazardous / misleading | {' | '.join(K)} | Sum |\n|{'---|' * (len(K) + 4)}")
    for v, n in enumerate(NAMES):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    print(f"\nFlights that lose trusted time to the start as evidence: {sum(f[1][2][0] < f[1][1][0] for f in F)} of {len(F)}")


if __name__ == "__main__":
    main()
