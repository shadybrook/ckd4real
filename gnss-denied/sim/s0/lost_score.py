"""Odometry faults with and without the input odo_lost (results/lost/PASS_MARKS.md). Usage: python lost_score.py dev | random | gusts | wave [--gusts DIR] [--workers 2] [--first N]"""
import argparse
import json
import math
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import nav_system
import nav_system_lost12
import nav_system_lost17
import nav_system_memory1
from lost import bridge

PAIRS = {"round 12": (nav_system, nav_system_lost12), "round 17": (nav_system_memory1, nav_system_lost17)}; SECONDS, HOW, MATCHES, WINDOW_M, SEED = (5, 10, 30), ("frozen", "carried on"), ("kept", "none", "wrong"), 60.0, 20261225
A = eg.ALERT_M


def fault(rows, i0, n, how, matches, late, rng):
    """The flight with n steps of odometry lost from frame i0 on; reported from frame i0 + late on."""
    o = np.array([[r["odo_x"], r["odo_y"]] for r in rows]); d = np.diff(o, axis=0); d[i0 - 1:i0 - 1 + n] = 0.0 if how == "frozen" else d[i0 - 3:i0 - 1].mean(0); o = o[0] + np.r_[np.zeros((1, 2)), np.cumsum(d, 0)]
    R = [dict(r, odo_x=float(o[i, 0]), odo_y=float(o[i, 1])) for i, r in enumerate(rows)]; ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
    for i in range(i0, min(len(R), i0 + (60 if matches == "wrong" else n))):
        if matches == "none":
            R[i].update(v2_reason="left_out", reason="")
        elif matches == "wrong":
            R[i].update(v2_reason="", v2_est_x=R[i]["true_x"] + mag * math.cos(ang), v2_est_y=R[i]["true_y"] + mag * math.sin(ang), v2_raw_std=max(R[i]["v2_raw_std"] or 0.0, 20.0), v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0, reason="")
    for i in range(i0 + late, i0 + n):
        R[i]["odo_lost"] = True
    return R


def fly(system, rows, info, tell):
    """Outputs (error, level), with the matches left out that the matcher would not have looked for (weather_vio.near)."""
    T = np.array([[r["true_x"], r["true_y"]] for r in rows]); off, usable = set(), [i for i, r in enumerate(rows) if not r["v2_reason"]]
    for _ in range(60):
        R = [dict({k: v for k, v in r.items() if k in eg.VISIBLE}, **({"odo_lost": True} if tell and r.get("odo_lost") else {}), **({"v2_reason": "left_out"} if i in off else {})) for i, r in enumerate(rows)]
        O = system.navigate(R, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info); E = np.array([[o["est_x"], o["est_y"]] for o in O]); B = np.array([[r["odo_x"], r["odo_y"]] for r in bridge(R)])
        pred = np.r_[0.0, np.hypot(*(E[:-1] + np.diff(B, axis=0) - T[1:]).T)]; new = {i for i in usable if pred[i] > WINDOW_M}
        if new == off:
            break
        off = new
    return np.hypot(*(E - T).T), np.array([o["pl"] for o in O]), new == off


def job(a):
    key, rows, info = a; res = []; t = np.array([r["t"] for r in rows]); hz = 1 / (t[1] - t[0]); rng = np.random.default_rng([SEED, *key]); b = t[-1] - 75.0; i0 = int(np.searchsorted(t, 20.0 + rng.uniform() * (b - 20.0))) if b > 20 else None
    for name, (old, new) in PAIRS.items():
        p = (rows[0]["prior_x"], rows[0]["prior_y"]); x, y = (s.navigate(eg.hide_truth(rows), p, eg.INIT_SIGMA_M, map_info=info) for s in (old, new)); same = x == y; pl0 = np.array([o["pl"] for o in x])
        if i0 is None:
            res.append(dict(system=name, same=same, frames=len(rows), run=False)); continue
        for sec in SECONDS:
            n = int(round(sec * hz)); e = i0 + n; later = np.arange(len(rows)) >= e + int(60 * hz)
            for how in HOW:
                for m in MATCHES:
                    for who, s, tell, late in (("today", old, False, 0), ("told", new, True, 0), ("told 1 s late", new, True, int(hz))):
                        if late and m == "wrong":
                            continue
                        err, pl, ok = fly(s, fault(rows, i0, n, how, m, late, np.random.default_rng([SEED, 1, *key])), info, tell); av = pl < A; back = np.flatnonzero(av[e:])
                        res.append(dict(system=name, same=same, run=True, sec=sec, how=how, matches=m, who=who, frames=len(rows), before=bool(pl[i0 - 1] < A), hmi=int((av & (err > A)).sum()), mi=int((err > pl).sum()), available=int(av.sum()), low=float(pl[i0 + late:e].min()),
                                        later=int(av[later].sum()), later0=int((pl0 < A)[later].sum()), back=float(back[0] / hz) if len(back) else None, settled=ok))
    return res


def jobs(what, gusts):
    import start_score as s
    if what == "dev":
        return [((n, int(l.name[4:])), s.dev_rows(q, l.name), eg.map_info(q)) for n, q in enumerate(s.dev_sites()) if eg.map_info(q)["status"] == "certified" for l in sorted((eg.GAUNTLET / q).glob("loop*"))]
    if what == "random":
        from strip_eval import SWARM, npz_rows, to_channel
        J = []
        for q in sorted((SWARM / "wave2_strips").glob("r*.json")):
            d = json.loads(q.read_text())
            if d.get("map_status") == "certified" and "error" not in d:
                z, w = (np.load(SWARM / x / f"{d['site']}.npz") for x in ("wave2_strips", "wave1")); k = sorted({x.split("/")[0] for x in z.files})[0]; J.append(((int(k),), [dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))], dict(status="certified", map_bias_bound_m=d["map_bound_m"])))
        return J
    chk, J = json.loads((Path(gusts) / "veraval_map_check.json").read_text()), []
    if what == "wave":                                                           # sub-session A's other gust flights: random US sites, bound from the site's certificate
        chk = {r["name"]: dict(status="certified", map_bias_bound_m=r["bounds"]["main"]) for r in json.loads((Path(gusts) / "gusts.json").read_text()) if r["name"].startswith("r")}
    for l, lv in enumerate(("L1", "L2", "L3")):
        for p in sorted((Path(gusts) / "gusts" / lv).glob("r*.npz" if what == "wave" else "VER-*.npz")):
            z = np.load(p)
            for f in json.loads(p.with_suffix(".json").read_text()):
                q = f"{f['name']}/{f['k']}/"; c = {x[len(q):]: z[x] for x in z.files if x.startswith(q)}
                J.append(((l, f["k"]), [{x: str(v[i]) if x == "v2_reason" else None if np.isnan(v[i]) else float(v[i]) for x, v in c.items() if v.ndim == 1 and len(v) == len(c["t"])} | {"reason": ""} for i in range(len(c["t"]))], chk[f["name"]]))
    return [j for j in J if j[2]["status"] == "certified"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["dev", "random", "gusts", "wave"]); ap.add_argument("--gusts"); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--first", type=int); ap.add_argument("--save"); a = ap.parse_args(); J = jobs(a.what, a.gusts)[:a.first]
    with Pool(a.workers) as p:
        R = [r for q in p.imap(job, J) for r in q]
    if a.save:
        Path(a.save).write_text(json.dumps(R))
    print(f"{a.what}: {len(J)} flights. N0, identical without a fault: {all(r['same'] for r in R)}. Runs not settled: {sum(not r.get('settled', True) for r in R)}\n\n| System | Matches | Filter | Runs (trusted before) | Hazardous outputs (runs) | Misleading (runs) | Lowest level without odometry | Trusted, all | From 60 s after, share of no fault | Seconds until trusted, median |\n|{'---|' * 10}")
    for s in PAIRS:
        for m in MATCHES:
            for w in ("today", "told", "told 1 s late"):
                q = [r for r in R if r["run"] and (r["system"], r["matches"], r["who"]) == (s, m, w)]
                if q:
                    S = lambda k: sum(r[k] for r in q); g = [r["back"] for r in q if r["before"] and r["back"] is not None]; print(f"| {s} | {m} | {w} | {len(q)} ({sum(r['before'] for r in q)}) | {S('hmi')} ({sum(r['hmi'] > 0 for r in q)}) | {S('mi')} ({sum(r['mi'] > 0 for r in q)}) | {min(r['low'] for r in q):.1f} m | {100 * S('available') / S('frames'):.1f} % | {100 * S('later') / max(S('later0'), 1):.0f} % | {np.median(g) if g else float('nan'):.0f} |")


if __name__ == "__main__":
    main()
