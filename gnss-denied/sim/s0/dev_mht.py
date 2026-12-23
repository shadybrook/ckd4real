"""DEV-ONLY comparison of navigation filters on the exam flights, with the locked scorer's own functions.

Never loads a test site. Exam injection = the locked one (same seeds). `--extra` adds conditions the exam does
not contain: wrong runs of 5 / 45 / 90 s with 8-150 m offsets, wrong runs that drift, noisy wrong runs, and a
VIO with 2 deg initial heading error and 3 % scale error.

Usage: python dev_mht.py [--extra] [--workers 2] [--seed N] [--flights DIR] champ 'mht: {"risk": 1e-3}' ...
"""
import argparse
import json
import math
import time
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import run_filter
from estimator_mht import run_mht
from evaluate_v2 import load
from gates import GateConfig

LOCKED = json.loads(eg.LOCK.read_text())["sites"]
DEV = [s for s, m in LOCKED.items() if m["split"] == "dev"]


def dev_loops(site, flights):
    assert LOCKED[site]["split"] == "dev", "dev sites only"
    return sorted((Path(flights) / site).glob("loop*"))


def make_system(kind, over):
    if kind.startswith("champ"):
        gates = {k[5:]: v for k, v in over.items() if k.startswith("gate_")}
        flt = {k: v for k, v in over.items() if not k.startswith("gate_")}

        def navigate(frames, init, sig, map_info=None):
            if map_info["status"] != "certified":
                frames = [dict(f, v2_reason="map_uncertified") for f in frames]
            return run_filter(frames, init, sig, replace(champ.FILTER, map_bias_bound_m=float(map_info["map_bias_bound_m"]), **flt),
                              replace(champ.GATES, **gates))
    else:
        import nav_system_mht as nm

        def navigate(frames, init, sig, map_info=None):
            return nm.navigate(frames, init, sig, map_info, **over)
    return SimpleNamespace(navigate=navigate)


def wrong_runs(rows, seconds, lo, hi, rng, drift=0.0, noise=0.0, gap=12.0, start=20.0, margin=0.3, every=1):
    """Confident wrong matches at truth + offset. drift: m/s in a random direction. noise: m per axis, white.
    margin: over the runner-up (below 0.15 the frozen gates ignore it). every: only each n-th frame is wrong."""
    rows = [dict(r) for r in rows]
    dt = rows[1]["t"] - rows[0]["t"]
    n = max(int(round(seconds / dt)), 1)
    t = rng.uniform(start, start + gap)
    while t + n * dt < rows[-1]["t"]:
        i0, ang, mag, da = int(round(t / dt)), rng.uniform(0, 2 * math.pi), rng.uniform(lo, hi), rng.uniform(0, 2 * math.pi)
        for j in range(i0, min(i0 + n, len(rows)), every):
            r, u = rows[j], drift * (j - i0) * dt
            e = rng.normal(0, noise, 2) if noise else (0.0, 0.0)
            r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang) + u * math.cos(da) + e[0],
                     v2_est_y=r["true_y"] + mag * math.sin(ang) + u * math.sin(da) + e[1],
                     v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0), v2_ncc_best=0.5, v2_ncc_second=0.2,
                     v2_ncc_margin=margin, v2_agree_m=0.0)
        t += n * dt + gap + rng.uniform(0, 4.0)
    return rows


EXTRA = {"5s 8-150": dict(seconds=5, lo=8, hi=150), "45s 8-150": dict(seconds=45, lo=8, hi=150),
         "90s 8-150": dict(seconds=90, lo=8, hi=150), "30s drift .5": dict(seconds=30, lo=10, hi=60, drift=0.5),
         "60s noise 1.5": dict(seconds=60, lo=10, hi=60, noise=1.5),
         "60s every 2nd": dict(seconds=60, lo=10, hi=60, noise=1.0, every=2)}
# Weak wrong runs: the champion's gates never pass them, so only a filter that listens to weak matches is exposed.
WEAK = {"weak .04 10s": dict(seconds=10, lo=10, hi=60, noise=1.0, margin=0.04),
        "weak .04 60s": dict(seconds=60, lo=10, hi=60, noise=1.0, margin=0.04),
        "weak .10 10s": dict(seconds=10, lo=10, hi=60, noise=1.0, margin=0.10),
        "weak .10 60s": dict(seconds=60, lo=10, hi=60, noise=1.0, margin=0.10)}
EXTRA.update(WEAK)


def bad_vio(rows, heading_deg=2.0, scale=0.03):
    """Rotate and stretch every odometry increment: the initial heading and scale error the simulator lacks."""
    c, s = math.cos(math.radians(heading_deg)) * (1 + scale), math.sin(math.radians(heading_deg)) * (1 + scale)
    out, x, y = [dict(rows[0])], rows[0]["odo_x"], rows[0]["odo_y"]
    for a, b in zip(rows[:-1], rows[1:]):
        dx, dy = b["odo_x"] - a["odo_x"], b["odo_y"] - a["odo_y"]
        x += c * dx - s * dy
        y += s * dx + c * dy
        out.append(dict(b, odo_x=x, odo_y=y))
    return out


def job(a):
    site, path, systems, extra, seed = a
    rows, out = load(path / "frames.csv"), []
    for kind, over in systems:
        sysm, t0 = make_system(kind, over), time.time()
        nat = eg.score_loop(sysm, rows, site)
        ms = 1000 * (time.time() - t0) / len(rows)
        rng = np.random.default_rng([eg.INJ_SEED if seed == 0 else seed, int(path.name[4:]), len(site)])
        inj = {k: eg.score_loop(sysm, eg.inject(rows, n, rng), site) for k, n in eg.INJECT.items()}
        ext = {}
        if extra:
            for i, (k, v) in enumerate(EXTRA.items()):
                r = np.random.default_rng([4242 + seed, i, int(path.name[4:]), len(site)])
                ext[k] = eg.score_loop(sysm, wrong_runs(rows, rng=r, **v), site)
            for sign in (1, -1):
                vio = bad_vio(rows, 2.0 * sign, 0.03 * sign)
                ext[f"VIO {2 * sign:+d}deg {3 * sign:+d}%"] = eg.score_loop(sysm, vio, site)
            r = np.random.default_rng([4242 + seed, 99, int(path.name[4:]), len(site)])
            ext["VIO+ 45s"] = eg.score_loop(sysm, wrong_runs(bad_vio(rows), 45, 8, 150, r), site)
        out.append(dict(nat=nat, inj=inj, ext=ext, ms=ms))
    return site, out


def class_mean(R, i, get):
    cls = {}
    for s, o in R:
        r = get(o[i]); q = cls.setdefault(LOCKED[s]["terrain"], {}).setdefault(s, [0, 0])
        q[0] += r["available"]; q[1] += r["frames"]
    return 100 * float(np.mean([np.mean([x / y for x, y in v.values()]) for v in cls.values()])), \
        {s: 100 * x / y for v in cls.values() for s, (x, y) in v.items()}


def evaluate(systems, flights=eg.GAUNTLET, workers=2, extra=False, seed=0, sites=DEV):
    jobs = [(s, p, systems, extra, seed) for s in sites for p in dev_loops(s, flights)]
    with Pool(workers) as pool:
        return pool.map(job, jobs, chunksize=1)


def report(names, R, extra):
    print("| System | Dev avail. | HMI / MI | Error med / p95 / max (m) | Injected HMI " + " / ".join(eg.INJECT)
          + " | Sum | Avail. under injection | ms/frame |\n|---|---|---|---|---|---|---|---|")
    for i, n in enumerate(names):
        av, _ = class_mean(R, i, lambda o: o["nat"])
        e = np.array([x for _, o in R for x in o[i]["nat"]["errs_available"]])
        h = {k: sum(o[i]["inj"][k]["hmi"] for _, o in R) for k in eg.INJECT}
        ai = np.mean([class_mean(R, i, lambda o, k=k: o["inj"][k])[0] for k in eg.INJECT])
        print(f"| {n} | {av:.2f}% | {sum(o[i]['nat']['hmi'] for _, o in R)} / {sum(o[i]['nat']['mi'] for _, o in R)} | "
              f"{np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} | {' / '.join(map(str, h.values()))} | {sum(h.values())} | "
              f"{ai:.1f}% | {np.mean([o[i]['ms'] for _, o in R]):.2f} |")
    for what, get in (("avail", None), ("injected HMI", 1)):
        print(what + " by site: " + "; ".join(
            f"{s} " + "/".join(f"{class_mean(R, i, lambda o: o['nat'])[1][s]:.0f}" if get is None else
                               str(sum(sum(v["hmi"] for v in o[i]["inj"].values()) for t, o in R if t == s)) for i in range(len(names)))
            for s in DEV))
    if extra:
        ks = list(R[0][1][0]["ext"])
        print("\n| System | " + " | ".join(ks) + " |\n|---" * 1 + "|---" * len(ks) + "|")
        for i, n in enumerate(names):
            print(f"| {n} | " + " | ".join(
                f"{sum(o[i]['ext'][k]['hmi'] for _, o in R)} (MI {sum(o[i]['ext'][k]['mi'] for _, o in R)}, {class_mean(R, i, lambda o, k=k: o['ext'][k])[0]:.1f}%)" for k in ks) + " |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("systems", nargs="+"); ap.add_argument("--extra", action="store_true")
    ap.add_argument("--workers", type=int, default=2); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--flights", default=str(eg.GAUNTLET))
    a = ap.parse_args()
    systems = [(x.split(":", 1)[0].strip(), json.loads(x.split(":", 1)[1]) if ":" in x else {}) for x in a.systems]
    report([x.replace('"', "") for x in a.systems], evaluate(systems, a.flights, a.workers, a.extra, a.seed), a.extra)


if __name__ == "__main__":
    main()
