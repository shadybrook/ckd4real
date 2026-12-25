"""Systems on the DEV split with the locked exam's own functions; no test site, no score file. Usage: python dev_score.py nav_system_s3witness nav_system_creep1 [--workers 2] [--sites]"""
import argparse
import importlib
import json
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
from evaluate_v2 import load
from seq_surfaces import dev_sites


def job(a):
    name, site, loop = a; system = importlib.import_module(name)
    with np.load(eg.STRIPS) as z:
        rows = eg.with_strips(load(eg.GAUNTLET / site / loop / "frames.csv"), z)
    rng = np.random.default_rng([eg.INJ_SEED, int(loop[4:]), len(site)]); n = eg.score_loop(system, rows, site)
    return name, site, n["available"], n["frames"], n["hmi"], n["mi"], [eg.score_loop(system, eg.mislead_strips(rows, eg.inject(rows, k, rng)), site)["hmi"] for k in eg.INJECT.values()]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("systems", nargs="+"); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--sites", action="store_true"); a = ap.parse_args(); T = json.loads(eg.LOCK.read_text())["sites"]
    with Pool(a.workers) as p:
        R = p.map(job, [(m, s, q.name) for m in a.systems for s in dev_sites() for q in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1)
    print(f"72 dev flights, exam {json.loads(eg.LOCK.read_text())['scorer_sha256'][:12]}\n\n| System | Available | Hazardous / misleading | {' / '.join(eg.INJECT)} | Sum |\n|---|---|---|---|---|")
    for m in a.systems:
        q = [r for r in R if r[0] == m]; C = {}
        for s in dev_sites():
            r = [x for x in q if x[1] == s]; C.setdefault(T[s]["terrain"], []).append(sum(x[2] for x in r) / sum(x[3] for x in r))
        v = np.sum([x[6] for x in q], 0); print(f"| {m} | {100 * np.mean([np.mean(x) for x in C.values()]):.2f} % | {sum(x[4] for x in q)} / {sum(x[5] for x in q)} | {' / '.join(map(str, v))} | {v.sum()} |")
    if a.sites:
        print("\n| Site | " + " | ".join(a.systems) + " |\n|" + "---|" * (len(a.systems) + 1))
        for s in dev_sites():
            print(f"| {s} | " + " | ".join(f"{100 * sum(x[2] for x in q) / sum(x[3] for x in q):.1f} %, {sum(sum(x[6]) for x in q)}" for q in ([r for r in R if r[0] == m and r[1] == s] for m in a.systems)) + " |")


if __name__ == "__main__":
    main()
