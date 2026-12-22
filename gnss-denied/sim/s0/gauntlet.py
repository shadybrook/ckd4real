"""Fly the gauntlet: L loops over every site, logging per-frame matcher features (no gating here).

Same flight, camera, noise and matcher as run_s0.py / batch_s0.py. Loop k at every site uses the
same shape seed as batch_s0 loop k (loop 0 = the original S0 loop), at highest terrain + 100 m.
Prior = run_s0's drifting prior (random phases for k > 0); only frame 0's prior is used by the
navigation filter. Outputs results/gauntlet/<site>/loopNNN/{frames.csv, metrics.json}.

Usage: python gauntlet.py --loops 6 --workers 4 [--sites ...]
Re-running skips finished loops.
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

import cv2
import numpy as np

import run_s0
from batch_s0 import BASE_SEED, make_prior, random_loop_params
from frames import Camera
from sites import GauntletSite, site_names
from trajectory import Loop, LoopParams

_cache = {}
ORIGINAL_PRIOR = run_s0.prior_offset


def task(args):
    site, k, out_root, rate, patch_sizes, patch_dir = args
    out_dir = Path(out_root) / site / f"loop{k:03d}"
    if (out_dir / "metrics.json").exists():
        return site, k, "skipped", 0.0
    try:
        t0 = time.perf_counter()
        if site not in _cache:
            _cache.clear()
            _cache[site] = GauntletSite(site)
        s = _cache[site]
        alt = float(s.world_dem.data.max()) + run_s0.AGL_OVER_HIGHEST_M
        name = f"gauntlet:{site}"
        run_s0.SCENARIOS[name] = dict(desert=f"site:{site}", prior="drift")
        if k == 0:
            loop, seed, prior = Loop(LoopParams(altitude_m=alt)), BASE_SEED, "original"
            run_s0.prior_offset = ORIGINAL_PRIOR
        else:
            rng = np.random.default_rng([BASE_SEED, k])
            loop = Loop(random_loop_params(rng, alt))
            phases = rng.uniform(0, 2 * math.pi, 4).tolist()
            run_s0.prior_offset = make_prior(phases)
            seed, prior = BASE_SEED + 7919 * k, dict(phases=phases)
        out_dir.mkdir(parents=True, exist_ok=True)
        fk = dict(patch_sizes_m=tuple(patch_sizes)) if patch_sizes else None
        cap = dict(off=[0], data=[], n=[], rc=[], cc=[], c_est=[], r_est=[])

        def capture(prep, c_est, r_est):
            ok = not isinstance(prep, str)
            patch = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8).ravel() if ok else np.zeros(0, np.uint8)
            cap["data"].append(patch); cap["off"].append(cap["off"][-1] + patch.size)
            for key in ("n", "rc", "cc"):
                cap[key].append(prep[key] if ok else 0)
            cap["c_est"].append(np.array(c_est, float)); cap["r_est"].append(np.array(r_est, float))

        if patch_dir:
            fk = dict(fk or {}, capture=capture)
        rows, tf = run_s0.run(name, s, loop, Camera(), rate, out_dir, seed=seed, step_m=run_s0.REAL_RAY_STEP_M,
                              fix_kwargs=fk)
        met = run_s0.metrics(rows, tf)
        if met["max_render_residual_m"] > 0.01:      # every pixel must land on the terrain (test_s0 bound)
            raise RuntimeError(f"render residual {met['max_render_residual_m']:.3f} m > 1 cm: render is wrong")
        met.update(patch_sizes_m=patch_sizes or [80.0], site=site, terrain=s.manifest["terrain"], split=s.manifest["split"], loop_index=k, seed=seed,
                   prior_drift=prior, desert=s.summary(),
                   loop=dict(length_m=loop.length_m, period_s=loop.period_s, params=asdict(loop.p)),
                   wall_time_s=time.perf_counter() - t0)
        (out_dir / "sample_frame.npy").unlink(missing_ok=True)
        if patch_dir:
            pd = Path(patch_dir) / site
            pd.mkdir(parents=True, exist_ok=True)
            np.savez(pd / f"loop{k:03d}.npz", data=np.concatenate(cap["data"]),
                     **{key: np.array(cap[key]) for key in ("off", "n", "rc", "cc", "c_est", "r_est")})
        (out_dir / "metrics.json").write_text(json.dumps(met, indent=2))
        return site, k, "ok", met["wall_time_s"]
    except Exception:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "error.txt").write_text(traceback.format_exc())
        return site, k, "error", 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", nargs="+", default=None)
    ap.add_argument("--loops", type=int, default=6)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--patch-sizes", type=float, nargs="+", default=None,
                    help="patch sizes (m) to try, largest first; default 80 only")
    ap.add_argument("--out", default=str(run_s0.HERE.parent.parent / "results" / "gauntlet"))
    ap.add_argument("--patch-dir", default=None, help="also save each frame's matcher input here (about 1 GB)")
    args = ap.parse_args()
    sites = args.sites or site_names()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [(s, k, str(out), args.rate, args.patch_sizes, args.patch_dir) for s in sites for k in range(args.loops)]
    t0, done = time.perf_counter(), 0
    with Pool(args.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        for site, k, status, wall in pool.imap_unordered(task, tasks, chunksize=1):
            done += 1
            print(f"[{done}/{len(tasks)}] {site} loop{k:03d} {status} {wall:.0f}s "
                  f"(elapsed {(time.perf_counter() - t0) / 60:.1f} min)", flush=True)


if __name__ == "__main__":
    main()
