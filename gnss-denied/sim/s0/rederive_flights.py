"""Write gauntlet flights with a persistent attitude error (or as logged) plus onboard sensitivity fields.

Usage: python rederive_flights.py --out DIR [--split dev] [--as-logged] [--seed 0] [--relevel]
"""
import argparse
import csv
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import attitude
import evaluate_gauntlet as eg
from evaluate_v2 import load
from run_struct import PATCHES


SRC = eg.ROOT / "results" / "gauntlet_flights" / "f3_fused"      # fused flights with the logged (white) error


def job(a):
    site, loop, out, persistent, seed, error, relevel = a
    src = SRC / site / loop
    z = {k: v for k, v in np.load(PATCHES / site / f"{loop}.npz").items() if k != "data"}
    rows = attitude.rederive(site, src, load(src / "frames.csv"), z, persistent, seed, relevel, **error)
    d = Path(out) / site / loop
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "frames.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    m = json.loads((src / "metrics.json").read_text())
    m["attitude_error"] = dict(kind="persistent", seed=seed, **error) if persistent else dict(kind="white, as logged")
    m["relevelled"] = relevel
    (d / "metrics.json").write_text(json.dumps(m, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--split", default="dev")
    ap.add_argument("--as-logged", action="store_true"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--const-share", type=float, default=0.5); ap.add_argument("--tau", type=float, default=60.0)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--relevel", action="store_true", help="terrain height at the matched patch (relevel.py)")
    a = ap.parse_args()
    lock = json.loads(eg.LOCK.read_text())["sites"]
    jobs = [(s, p.name, a.out, not a.as_logged, a.seed,
             dict(const_share=a.const_share, tau_s=a.tau, scale=a.scale), a.relevel) for s, m in lock.items() if a.split in (m["split"], "all")
            for p in sorted((SRC / s).glob("loop*"))]
    with Pool(4) as pool:
        pool.map(job, jobs, chunksize=3)
    print(f"{len(jobs)} loops -> {a.out}")


if __name__ == "__main__":
    main()
