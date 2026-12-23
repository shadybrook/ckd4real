"""Dev-only scoring of flight directories with the champion filter: the exam's injections AND extra placements.

dev_grid.py uses the exam's one injection seed; a single 60 s event is up to 120 frames, so differences of a few
tens of frames between flight sets are mostly luck. This repeats the injected part with other seeds.
Same functions as the locked scorer (evaluate_gauntlet.inject / score_loop), nothing modified.
Usage: python seq_eval.py [--seeds 6] DIR [DIR ...]       first DIR is the reference; seed 0 = the exam's
"""
import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import nav_system as nav
from evaluate_v2 import load
from seq_surfaces import dev_sites


def job(a):
    site, path, seeds = a
    rows, k = load(Path(path) / "frames.csv"), int(path[-3:])
    nat = eg.score_loop(nav, rows, site)
    inj = []
    for q in range(seeds):
        rng = np.random.default_rng([eg.INJ_SEED + 1000 * q, k, len(site)])
        inj.append([eg.score_loop(nav, eg.inject(rows, n, rng), site)["hmi"] for n in eg.INJECT.values()])
    return site, nat["available"], nat["frames"], nat["hmi"], nat["mi"], np.array(inj)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("flights", nargs="+"); ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    lock = json.loads(eg.LOCK.read_text())["sites"]
    dev, ref = dev_sites(), None
    print("| Flights | Dev avail. | HMI / MI | Injected, exam seed: " + " / ".join(eg.INJECT) + f" | Sum | Mean sum over {a.seeds} placements (difference to first, +- s.e.) |")
    print("|---|---|---|---|---|---|")
    for fl in a.flights:
        with Pool(a.workers) as pool:
            R = pool.map(job, [(s, str(p), a.seeds) for s in dev for p in sorted((Path(fl) / s).glob("loop*"))], chunksize=1)
        cls = {}
        for s in dev:
            r = [x for x in R if x[0] == s]
            cls.setdefault(lock[s]["terrain"], []).append(sum(x[1] for x in r) / sum(x[2] for x in r))
        I = np.array([x[5] for x in R]).sum(0)                       # seeds x kinds
        tot = I.sum(1); ref = tot if ref is None else ref
        d = tot - ref; se = d.std(ddof=1) / np.sqrt(len(d)) if len(d) > 1 else 0.0
        print(f"| {Path(fl).name} | {100 * np.mean([np.mean(v) for v in cls.values()]):.2f}% | {sum(x[3] for x in R)} / {sum(x[4] for x in R)} | "
              f"{' / '.join(map(str, I[0]))} | {tot[0]} | {tot.mean():.0f} ({d.mean():+.0f} +- {se:.0f}); by kind {' / '.join(f'{v:.0f}' for v in I.mean(0))} |", flush=True)


if __name__ == "__main__":
    main()
