"""Few matches, little trust (results/few/PASS_MARKS.md): round 17 against the same with few.py. Filter only, stored flights. Usage: python few_score.py day | onedate | wide | hard | random | dev | weather FILES... [--workers 1]"""
import argparse
import json
import math
from multiprocessing import Pool
from pathlib import Path

import india_real as R                                                          # first: thread limits, work folders
import numpy as np

import evaluate_gauntlet as eg
import few
import nav_system_memory1 as r17
from gates import stage1

CERT, NEW = dict(status="certified", map_bias_bound_m=4.0), ("VER-5", "VER-7", "VER-8")   # NEW: not used for the choice


def two(rows, init, sigma, info):
    """[(trusted, hazardous, misleading)] for round 17 and with few.py on top of it."""
    vis = [dict({k: v for k, v in f.items() if k in eg.VISIBLE}, **({"odo_lost": True} if f.get("odo_lost") else {})) for f in rows]; o = r17.navigate(vis, init, sigma, map_info=info); r = []
    e = np.array([math.hypot(q["est_x"] - f["true_x"], q["est_y"] - f["true_y"]) for q, f in zip(o, rows)])
    for x in (o, few.watch(vis, o, r17.GATES)):
        pl = np.array([q["pl"] for q in x]); ok = pl < eg.ALERT_M; r.append((int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())))
    return r


def flight(name, rows, sigma, info, key, strips=False, times=1):
    init = (rows[0]["prior_x"], rows[0]["prior_y"]); att = np.zeros((2, len(eg.INJECT)), int)
    for j in range(times):
        rng = np.random.default_rng([*key, j] if times > 1 else key)
        for i, span in enumerate(eg.INJECT.values()):
            b = eg.inject(rows, span, rng); q = two(eg.mislead_strips(rows, b) if strips else b, init, sigma, info); att[:, i] += [q[0][1], q[1][1]]
    return dict(name=name, n=len(rows), share=float(np.mean([stage1(f, r17.GATES)[0] for f in rows])), free=two(rows, init, sigma, info), att=att.tolist())


def real(a):
    p, key, idx = a; z = np.load(p); r = z[key]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; none = lambda v: None if math.isnan(v) else float(v); rows = []
    for i, why in enumerate(z[key[:-5] + "/reason"]):
        f = {x: none(c[x][i]) for x in R.COLS[15:-3]}; f.update(v2_reason=str(why), t=float(c["t"][i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i]), true_x=float(c["true_x"][i]), true_y=float(c["true_y"][i]), prior_x=float(c["prior_x"][i]), prior_y=float(c["prior_y"][i]), odo_lost=bool(int(c["lost"][i]) % 2)); rows.append(f)
    return [flight(Path(p).stem, rows, R.START_SIGMA_M, CERT, [R.SEED, 11, idx], times=3)]


def columns(a):
    p, key = a; z = np.load(p); c = {q.rsplit("/", 1)[1]: z[q] for q in z.files if q.startswith(key + "/")}; keep = [q for q in R.H.KEEP if q in c]; n = len(c["t"])
    rows = [dict({q: None if np.isnan(c[q][i]) else float(c[q][i]) for q in keep}, v2_reason=str(c["v2_reason"][i])) for i in range(n)]
    return [flight(f"{Path(p).stem}", rows, eg.INIT_SIGMA_M, CERT, [eg.INJ_SEED, int(key.split("/")[1])])]


def dev(a):
    import start_score as s
    site, loop = a; info = eg.map_info(site); return [flight(site, s.dev_rows(site, loop), eg.INIT_SIGMA_M, info, [eg.INJ_SEED, int(loop[4:]), len(site)], True)] if info["status"] == "certified" else []


def rand(a):
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound = a; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1"))
    return [flight(site, [dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))], eg.INIT_SIGMA_M, info, [eg.INJ_SEED, int(k)], True) for k in sorted({q.split("/")[0] for q in z.files})]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["day", "hard", "wide", "onedate", "random", "dev", "weather"]); ap.add_argument("files", nargs="*"); ap.add_argument("--workers", type=int, default=1); ap.add_argument("--save"); a = ap.parse_args()
    if a.what in ("day", "hard", "wide"):
        P = [R.OUT / a.what / f"{b}.npz" for b in NEW] if a.what != "wide" else sorted((R.india.ROOT / "results" / "india_wide" / "flights").glob("*.npz")); job, J = real, [(str(p), k, i) for i, (p, k) in enumerate((p, k) for p in P for k in np.load(p).files if k.endswith("/rows"))]
    elif a.what == "dev":
        import start_score as s
        job, J = dev, [(q, l.name) for q in s.dev_sites() for l in sorted((eg.GAUNTLET / q).glob("loop*"))]
    elif a.what == "random":
        from strip_eval import SWARM
        D = [json.loads(q.read_text()) for q in sorted((SWARM / "wave2_strips").glob("r*.json"))]; job, J = rand, [(d["site"], d["map_bound_m"]) for d in D if d.get("map_status") == "certified" and "error" not in d]
    else:
        P = a.files or sorted((R.india.ROOT / "results" / "india_sets" / "onedate" / "flights").glob("*.npz")); job, J = columns, [(str(p), k) for p in P for k in sorted({q.rsplit("/", 1)[0] for q in np.load(p).files if a.what == "weather" or "/0.5/" in q})]
    with Pool(a.workers) as p:
        F = [f for r in p.imap(job, J) for f in r]
    if a.save:
        Path(a.save).write_text(json.dumps(F))
    n = sum(f["n"] for f in F); K = list(eg.INJECT)
    print(f"{a.what}: {len(F)} flights, {n} frames\n\n| | Trusted | Hazardous / misleading | {' | '.join(K)} | Sum |\n|{'---|' * (len(K) + 4)}"); T = []
    for v, name in enumerate(("round 17", "+ few")):
        I = np.sum([f["att"][v] for f in F], 0); T.append((100 * sum(f["free"][v][0] for f in F) / n, I.sum())); print(f"| {name} | {T[-1][0]:.2f} % | {sum(f['free'][v][1] for f in F)} / {sum(f['free'][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum():,} |")
    print(f"\nTrusted {T[1][0] - T[0][0]:+.2f} points, hazardous under attack {100 * (T[1][1] / max(T[0][1], 1) - 1):+.1f} %. Flights that lose trusted time: {sum(f['free'][1][0] < f['free'][0][0] for f in F)}, the most {max((f['free'][0][0] - f['free'][1][0]) / f['n'] for f in F) * 100:.0f} points")


if __name__ == "__main__":
    main()
