"""Stored flights through the version in use and through forms of nav_system_near1.py. Marks: results/near/PASS_MARKS.md. The search window follows the stored flight, not the new position; so what a better position would find again is not counted.
Usage: python near_replay.py choose | judge india|wide|us [--attack N] [--pull] [--workers 2]"""
import argparse
import json
import math
from collections import defaultdict
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import india_real as R
import loop
import nav_system
import nav_system_near1 as near

GRID = [dict(near_m=m, near_margin=g, near_pairs_s=p, near_longest_s=l) for m in (6.0, 10.0) for g in (0.02, 0.05) for p in (10.0,) for l in (30.0, 90.0)] + [dict(near_m=8.0, near_margin=0.03, near_pairs_s=10.0, near_longest_s=60.0), dict(near_m=8.0, near_margin=0.0, near_best=0.0, near_pairs_s=10.0, near_longest_s=60.0)]
MAP = dict(status="certified", map_bias_bound_m=4.0)


def stored(p, k):
    z = np.load(loop.ROOT / p); r = z[k]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; num = lambda v: None if math.isnan(v) else float(v)
    return [dict({x: num(c[x][i]) for x in R.COLS[15:-3]}, v2_reason=str(w), t=float(c["t"][i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i]), odo_lost=bool(int(c["lost"][i]) % 2), true_x=float(c["true_x"][i]), true_y=float(c["true_y"][i])) for i, w in enumerate(z[k[:-5] + "/reason"])], (c["prior_x"][0], c["prior_y"][0])


def swarm(p):
    import swarm_replay as S
    r = json.loads(open(p).read())
    if not r.get("flights") or r["map_status"] != "certified":
        return []
    z = np.load(p.replace(".json", ".npz")); out = []
    for f in r["flights"]:
        v = {k: z[f"{f['k']}/{k}"].astype(float) for k in S.COLS}; why = z[f"{f['k']}/v2_reason"]; rows = [dict({k: (None if np.isnan(v[k][i]) else v[k][i]) for k in S.COLS}, v2_reason=str(why[i])) for i in range(len(why))]; out.append((rows, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, dict(status="certified", map_bias_bound_m=r.get("map_bound_m", r.get("map_bias_bound_m", 4.0))), f["k"]))
    return out


def one(a):
    """[forms, None = in use] x (frames, trusted, hazardous, misleading, attacked trusted, attacked hazardous), largest error while trusted"""
    what, forms, attack = a[0], a[-2], a[-1]; F = [(*stored(a[1], a[2]), R.START_SIGMA_M, MAP, int(a[2].split("/")[1]))] if what != "us" else swarm(a[1]); T = np.zeros((len(forms), 7))
    for rows, start, sigma, info, k in F:
        strip = [{x: v for x, v in f.items() if x not in ("true_x", "true_y")} for f in rows]; J = []
        if attack:
            for j in range(attack):
                rng = np.random.default_rng([R.SEED, 11, k, j]); J += [eg.inject(rows, span, rng) for span in eg.INJECT.values()]
        for i, form in enumerate(forms):
            run = lambda q: (near.navigate(q, start, sigma, info, **form) if form is not None else nav_system.navigate(q, start, sigma, info)); m = lambda o: (np.array([math.hypot(x["est_x"] - f["true_x"], x["est_y"] - f["true_y"]) for x, f in zip(o, rows)]), np.array([x["pl"] for x in o])); e, p = m(run(strip)); t = p < 15; T[i, :4] += len(rows), t.sum(), (t & (e > 15)).sum(), (e > p).sum(); T[i, 6] = max(T[i, 6], e[t].max() if t.any() else 0)
            for q in J:
                e, p = m(run(q)); t = p < 15; T[i, 4:6] += t.sum(), (t & (e > 15)).sum()
    return a[0], T


PULLS = [(0.3, 60), (0.5, 60), (0.8, 30), (0.8, 60)]                               # m/s, s


def pulled(a):
    """A false speed of the odometry in one direction, not reported: three starts a flight. Returns per form and pull: runs, runs with a hazardous output, hazardous, misleading, trusted."""
    s, p, k, forms, _ = a; rows, start = stored(p, k); T = np.zeros((len(forms), len(PULLS), 5)); n = int(k.split("/")[1])
    for j in range(3):
        for q, (v, sec) in enumerate(PULLS):
            rng = np.random.default_rng([R.SEED, 12, n, j]); t0 = rng.uniform(20, max(rows[-1]["t"] - sec, 21)); w = rng.uniform(0, 2 * math.pi); off = lambda t: v * min(max(t - t0, 0), sec); Q = [dict({x: y for x, y in f.items() if x not in ("true_x", "true_y")}, odo_x=f["odo_x"] + off(f["t"]) * math.cos(w), odo_y=f["odo_y"] + off(f["t"]) * math.sin(w)) for f in rows]
            for i, form in enumerate(forms):
                o = near.navigate(Q, start, R.START_SIGMA_M, MAP, **form) if form is not None else nav_system.navigate(Q, start, R.START_SIGMA_M, MAP); e = np.array([math.hypot(x["est_x"] - f["true_x"], x["est_y"] - f["true_y"]) for x, f in zip(o, rows)]); l = np.array([x["pl"] for x in o]); h = ((l < 15) & (e > 15)).sum(); T[i, q] += 1, h > 0, h, (e > l).sum(), (l < 15).sum()
    return s, T


def pull(J, forms, workers):
    S = defaultdict(lambda: np.zeros((len(forms), len(PULLS), 5)))
    with Pool(workers) as pool:
        for s, T in pool.imap_unordered(pulled, J, chunksize=2):
            S[s] += T
    for s, T in S.items():
        print(f"\n{s}, false speed of the odometry\n| Speed, time | Form | Runs | with a hazardous output | Hazardous / misleading outputs | Trusted outputs |\n|---|---|---|---|---|---|")
        for q, (v, sec) in enumerate(PULLS):
            for i, f in enumerate(forms):
                r = T[i, q]; print(f"| {v:g} m/s, {sec} s | {'in use' if f is None else 'near'} | {r[0]:.0f} | {r[1]:.0f} | {r[2]:.0f} / {r[3]:.0f} | {r[4]:.0f} |")


def run(J, forms, workers):
    S = defaultdict(lambda: np.zeros((len(forms), 7)))
    with Pool(workers) as pool:
        for s, T in pool.imap_unordered(one, J, chunksize=2):
            S[s][:, :6] += T[:, :6]; S[s][:, 6] = np.maximum(S[s][:, 6], T[:, 6])
    for s, T in S.items():
        print(f"\n{s}: {T[0, 0]:.0f} outputs\n| Form | Trusted | Hazardous / misleading | Largest error while trusted | Attacked: hazardous | per 1,000 trusted |\n|---|---|---|---|---|---|")
        for f, r in zip(forms, T):
            print(f"| {'in use' if f is None else ', '.join(f'{k[5:]} {v:g}' for k, v in f.items())} | {100 * r[1] / r[0]:.1f} % | {r[2]:.0f} / {r[3]:.0f} | {r[6]:.1f} m | {r[5]:.0f} | {1000 * r[5] / max(r[4], 1):.1f} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("choose", "judge")); ap.add_argument("sets", nargs="*"); ap.add_argument("--attack", type=int, default=0); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--every", type=int, default=1); ap.add_argument("--pull", action="store_true"); ap.add_argument("--forms", type=int, nargs="+"); a = ap.parse_args(); early = ("VER-1", "VER-2", "VER-3", "VER-4")
    forms = [None, *(([GRID[i] for i in a.forms] if a.forms else GRID) if a.what == "choose" else [{}])]; J = []
    for s in ("day", "hard"):
        for p, k, _, _ in loop.flights(f"results/india_real/{s}") if a.what == "choose" or "india" in a.sets else ():
            if (p.split("/")[-1][:-4] in early) == (a.what == "choose"):
                J.append((s, p, k, forms, a.attack))
    if "wide" in a.sets:
        J += [("wide", p, k, forms, a.attack) for p, k, _, _ in loop.flights("results/india_wide/flights")]
    if "us" in a.sets:
        import swarm_replay as S
        J += [("us", str(p), forms, a.attack) for p in sorted(S.WAVE.glob("r*.json"))]
    (pull if a.pull else run)(J[::a.every], forms, a.workers)
