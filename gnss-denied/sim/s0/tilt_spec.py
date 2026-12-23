"""How accurate must attitude be? Availability and integrity against roll/pitch and heading error size.

A hardware question, not a tuning one: the champion is unchanged except that its filter is told the error
size the hardware guarantees ("told"), and the flights carry a persistent error of the size it really has
("real"). Same random draws at every size, so rows are comparable. Diagnostic, not the locked exam.
Usage: python tilt_spec.py [--split dev] [--seeds 0 1] told_tilt/real_tilt/told_yaw/real_yaw ...  (deg)
"""
import argparse
import json
from dataclasses import replace
from multiprocessing import Pool
from types import SimpleNamespace

import numpy as np

import importlib

import attitude
import evaluate_gauntlet as eg
from estimator import run_filter
from evaluate_v2 import load
from rederive_flights import SRC
from run_struct import PATCHES


champ = importlib.import_module("nav_system")


def system(tilt, yaw):
    flt = replace(champ.FILTER, tilt_sigma_deg=tilt, tilt_white_deg=tilt, yaw_sigma_deg=yaw, yaw_white_deg=yaw)

    def navigate(frames, init, sig, map_info=None):
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
        return run_filter(frames, init, sig, replace(flt, map_bias_bound_m=getattr(champ, "map_bound", lambda m: float(m["map_bias_bound_m"]))(map_info)), champ.GATES)
    return SimpleNamespace(navigate=navigate)


def job(a):
    global champ
    site, loop, seeds, configs, relevel, module = a
    champ = importlib.import_module(module)
    rows = load(SRC / site / loop / "frames.csv")
    z = {k: v for k, v in np.load(PATCHES / site / f"{loop}.npz").items() if k != "data"}
    k, out = int(loop[4:]), []
    for tt, rt, ty, ry in configs:
        for seed in seeds:
            fl, sysm = attitude.rederive(site, SRC / site / loop, rows, z, True, seed, relevel, tilt_deg=rt, yaw_deg=ry), system(tt, ty)
            r = eg.score_loop(sysm, fl, site)
            rng = np.random.default_rng([eg.INJ_SEED, k, len(site)])
            inj = {kind: eg.score_loop(sysm, eg.inject(fl, span, rng), site)["hmi"] for kind, span in eg.INJECT.items()}
            out.append((r, inj))
    return site, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+"); ap.add_argument("--split", default="dev")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0]); ap.add_argument("--sites-table", action="store_true")
    ap.add_argument("--system", default="nav_system")
    ap.add_argument("--relevel", action="store_true", help="fixes with terrain height at the matched patch (relevel.py)")
    a = ap.parse_args()
    lock = json.loads(eg.LOCK.read_text())["sites"]
    configs = [tuple(float(x) for x in c.split("/")) for c in a.configs]
    jobs = [(s, p.name, a.seeds, configs, a.relevel, a.system) for s, m in lock.items() if m["split"] == a.split for p in sorted((SRC / s).glob("loop*"))]
    with Pool(4) as pool:
        R = pool.map(job, jobs, chunksize=2)
    print(f"{a.split}, seeds {a.seeds}{', relevelled fixes' if a.relevel else ''}\n| Tilt told / real | Heading told / real | Avail. | Natural HMI / MI | Error med / p95 / max (m) | Injected: all kinds, per seed |\n|---|---|---|---|---|---|")
    per = {}
    for i, (tt, rt, ty, ry) in enumerate(configs):
        idx = range(i * len(a.seeds), (i + 1) * len(a.seeds)); cls, hmi, mi, inj, errs = {}, 0, 0, dict.fromkeys(eg.INJECT, 0), []
        for site, out in R:
            c = cls.setdefault(lock[site]["terrain"], {}).setdefault(site, [0, 0])
            for j in idx:
                r, n = out[j]
                c[0] += r["available"]; c[1] += r["frames"]; hmi += r["hmi"]; mi += r["mi"]; errs += r["errs_available"]
                for q in inj:
                    inj[q] += n[q]
        av = np.mean([np.mean([x / y for x, y in v.values()]) for v in cls.values()])
        e, n = np.percentile(errs, [50, 95, 100]), len(a.seeds)
        print(f"| {tt} / {rt} | {ty} / {ry} | {100 * av:.1f}% | {hmi} / {mi} | {e[0]:.2f} / {e[1]:.2f} / {e[2]:.1f} | {sum(inj.values()) / n:.0f} |")
        per[i] = {s: x / y for v in cls.values() for s, (x, y) in v.items()}
    if a.sites_table:
        print("\n| Site | " + " | ".join(a.configs) + " |\n|---|" + "---|" * len(configs))
        for s in per[0]:
            if max(p[s] for p in per.values()) > 0.005:
                print(f"| {s} | " + " | ".join(f"{100 * p[s]:.0f}%" for p in per.values()) + " |")


if __name__ == "__main__":
    main()
