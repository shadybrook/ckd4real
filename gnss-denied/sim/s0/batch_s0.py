"""S0 batch: many random loops per scenario, to put confidence intervals on S0.

Each task = (scenario, loop index). Loop 0 is the original S0 loop with seed 11 and
the original prior drift, so it must reproduce run_s0.py's single run exactly.
Loops 1..N-1 randomise, from their own seed:
  - loop shape: centre, two harmonics per axis (amplitude, order, phase), climb term
  - speed 8-12 m/s, wind 0-5 m/s from any direction
  - prior drift: same amplitudes as run_s0.prior_offset, random phases (drift scenarios)
  - sensor noise: run_s0's noise models, new seed
Everything else (renderer, navfix, matcher, noise sizes) is run_s0.py, imported unchanged.
Gates are applied later by evaluate_batch.py; this only logs per-frame features.

Usage: python batch_s0.py --loops 20 --workers 4 --out ../../results/s0_batch [--scenarios ...]
Re-running skips tasks whose metrics.json already exists.
"""

import argparse
import json
import math
import os
import time
import traceback
from dataclasses import asdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import run_s0
from frames import Camera
from real import KelsoSite
from trajectory import Loop, LoopParams

BASE_SEED = 11
MAX_EXTENT_M = 340.0     # loop stays within +-340 m of the window centre (original loop: 330 m)

_site_cache = {}


def site(kind):
    if kind not in _site_cache:
        _site_cache.clear()
        _site_cache[kind] = run_s0.build_site(kind)
    return _site_cache[kind]


def random_loop_params(rng, altitude_m):
    ax1, ax2 = rng.uniform(220, 290), rng.uniform(20, 60)
    ay1, ay2 = rng.uniform(200, 270), rng.uniform(20, 60)
    kx, ky = int(rng.integers(2, 4)), int(rng.integers(2, 4))
    ex, ey = ax1 + ax2, ay1 + ay2
    # Extents can reach 350 m; then the centre stays at 500 m (no slack) and the loop spans 150-850 m.
    sx, sy = max(MAX_EXTENT_M - ex, 0.0), max(MAX_EXTENT_M - ey, 0.0)
    cx = 500.0 + rng.uniform(-sx, sx)
    cy = 500.0 + rng.uniform(-sy, sy)
    ph = rng.uniform(0, 2 * math.pi, 5)
    wind_speed, wind_dir = rng.uniform(0, 5), rng.uniform(0, 2 * math.pi)
    return LoopParams(center=(cx, cy), altitude_m=altitude_m,
                      terms_x=[(ax1, 1, ph[0]), (ax2, kx, ph[1])],
                      terms_y=[(ay1, 1, ph[0] + math.pi / 2 + rng.uniform(-0.3, 0.3)), (ay2, ky, ph[2])],
                      terms_z=[(rng.uniform(2, 8), 2, ph[3])],
                      mean_speed_mps=rng.uniform(8, 12),
                      wind_mps=(wind_speed * math.cos(wind_dir), wind_speed * math.sin(wind_dir)))


def make_prior(phases):
    a, b, c, d = phases

    def prior_offset(kind, t, rng):
        if kind == "gps":
            return rng.normal(0.0, 2.0, 2)
        off = np.array([22 * math.sin(2 * math.pi * t / 70 + a) + 10 * math.sin(2 * math.pi * t / 23 + b),
                        18 * math.cos(2 * math.pi * t / 55 + c) + 9 * math.sin(2 * math.pi * t / 31 + d)])
        return off + rng.normal(0.0, 1.0, 2)
    return prior_offset


ORIGINAL_PRIOR = run_s0.prior_offset


def task(args):
    name, k, out_root, rate = args
    out_dir = Path(out_root) / name / f"loop{k:03d}"
    if (out_dir / "metrics.json").exists():
        return name, k, "skipped", 0.0
    try:
        t0 = time.perf_counter()
        kind = run_s0.SCENARIOS[name]["desert"]
        desert = site(kind)
        base = run_s0.loop_for(desert)
        if k == 0:
            loop, seed, prior_desc = base, BASE_SEED, "original"
            run_s0.prior_offset = ORIGINAL_PRIOR
        else:
            rng = np.random.default_rng([BASE_SEED, k])     # same loop for every scenario at index k
            loop = Loop(random_loop_params(rng, base.p.altitude_m))
            phases = rng.uniform(0, 2 * math.pi, 4).tolist()
            run_s0.prior_offset = make_prior(phases)
            seed, prior_desc = BASE_SEED + 7919 * k, dict(phases=phases)
        out_dir.mkdir(parents=True, exist_ok=True)
        step = run_s0.REAL_RAY_STEP_M if isinstance(desert, KelsoSite) else None
        rows, tf = run_s0.run(name, desert, loop, Camera(), rate, out_dir, seed=seed, step_m=step)
        met = run_s0.metrics(rows, tf)
        met["loop_index"], met["seed"], met["prior_drift"] = k, seed, prior_desc
        met["loop"] = dict(length_m=loop.length_m, period_s=loop.period_s, params=asdict(loop.p))
        met["wall_time_s"] = time.perf_counter() - t0
        sample = out_dir / "sample_frame.npy"
        if sample.exists():
            sample.unlink()
        (out_dir / "metrics.json").write_text(json.dumps(met, indent=2))
        return name, k, "ok", met["wall_time_s"]
    except Exception:
        (out_dir / "error.txt").parent.mkdir(parents=True, exist_ok=True)
        (out_dir / "error.txt").write_text(traceback.format_exc())
        return name, k, "error", 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", nargs="+", default=list(run_s0.SCENARIOS))
    ap.add_argument("--loops", type=int, default=20)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--out", default=str(run_s0.HERE.parent.parent / "results" / "s0_batch"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Scenario-major order, so each worker mostly reuses the site it already built.
    tasks = [(n, k, str(out), args.rate) for n in args.scenarios for k in range(args.loops)]
    (out / "batch.json").write_text(json.dumps(dict(scenarios=args.scenarios, loops=args.loops, rate_hz=args.rate,
                                                    base_seed=BASE_SEED, max_extent_m=MAX_EXTENT_M), indent=2))
    t0 = time.perf_counter()
    done = 0
    with Pool(args.workers, maxtasksperchild=None) as pool:
        for name, k, status, wall in pool.imap_unordered(task, tasks, chunksize=1):
            done += 1
            print(f"[{done}/{len(tasks)}] {name} loop{k:03d} {status} {wall:.0f}s  "
                  f"(elapsed {(time.perf_counter() - t0) / 60:.1f} min)", flush=True)


if __name__ == "__main__":
    main()
