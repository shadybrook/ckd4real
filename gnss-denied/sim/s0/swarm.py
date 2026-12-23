"""One shard of a many-machine flight campaign over the random sites (data/random_sites.json, set "wave").

Per site: fetch imagery, certify the map, fly LOOPS flights (every flight has its own loop shape, noise, drift and
attitude error), run both matchers, fuse, add the persistent attitude error, relevel, then score the champion with the
locked scorer's own functions. Same steps as the exam, new terrain. Results go to results/swarm/<wave>/<site>.json plus
the flights as compact .npz, so other filters can be tried on them later. Images and patches are deleted afterwards.
Re-running skips finished sites. Sealed sites are refused.

Also measured, because no injection can tell us: how often a fix that passes the front end is really wrong (match more than
10 m from where a perfect match would land), and how long such runs last.
Usage: python swarm.py --shard 0 --of 8 [--loops 4] [--workers 4] [--wave wave1]
"""
import argparse
import json
import math
import os
import shutil
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "data"))
WORK = ROOT / "data" / "swarm_work"

# One OpenCV thread, set before OpenCV loads: this process certifies maps with OpenCV and then forks workers, and a
# forked copy of OpenCV's thread pool can hang for ever (seen on several machines in wave 1).
os.environ["OPENCV_FOR_THREADS_NUM"] = "1"
import cv2                                                                      # noqa: E402

cv2.setNumThreads(1)
import numpy as np                                                              # noqa: E402

import certify_maps                                                             # noqa: E402
import fetch_sites as fs                                                        # noqa: E402
import sites                                                                    # noqa: E402

sites.SITES_DIR = fs.OUT = WORK / "sites"                                       # before the modules that copy the path
import attitude                                                                 # noqa: E402
import evaluate_gauntlet as eg                                                  # noqa: E402
import frontend                                                                 # noqa: E402
import gauntlet                                                                 # noqa: E402
import nav_system                                                               # noqa: E402
import run_struct                                                               # noqa: E402
from evaluate_v2 import load                                                    # noqa: E402
from gates import stage1                                                        # noqa: E402
from trajectory import Loop, LoopParams                                         # noqa: E402

eg.SITES, run_struct.PATCHES = WORK / "sites", WORK / "patches"
MAX_RELIEF_M = 300.0
KEEP = ["t", "true_x", "true_y", "odo_x", "odo_y", "prior_x", "prior_y", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best",
        "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", "agl_m", "match_err_m"] + attitude.FIELDS


def finish_flight(a):
    """Fuse, attitude error, relevel, score. Returns the flight's summary and compact arrays."""
    site, idx, k = a
    cv2.setNumThreads(1)
    loop = f"loop{k:03d}"
    run_struct.job((site, str(WORK / "patches" / site / f"{loop}.npz"), str(WORK / "struct"), 1))
    frontend.job((str(WORK / "raw"), str(WORK / "struct"), str(WORK / "fused"), site, loop))
    d = WORK / "fused" / site / loop
    rows = load(d / "frames.csv")
    z = {q: v for q, v in np.load(WORK / "patches" / site / f"{loop}.npz").items() if q != "data"}
    s = sites.GauntletSite(site)
    fly = Loop(LoopParams(**json.loads((d / "metrics.json").read_text())["loop"]["params"]))
    match_err = []
    for i, f in enumerate(rows):                              # against a perfect match, i.e. without attitude and height error
        if f["v2_est_x"] is None:
            match_err.append(math.nan); continue
        c, _, r = fly.state(f["t"])
        ideal = z["c_est"][i][:2] + attitude.ground(c, r, s.world_dem)[0] - attitude.ground(z["c_est"][i], z["r_est"][i], s.map_dem)[0]
        match_err.append(math.hypot(f["v2_est_x"] - ideal[0], f["v2_est_y"] - ideal[1]))
    rows = attitude.rederive(site, d, rows, z, True, 1000 + idx, True)
    passed = [stage1(f, frontend.V2)[0] for f in rows]
    wrong = [p and e > 10 for p, e in zip(passed, match_err)]
    runs, n = [], 0
    for w, p in zip(wrong + [False], passed + [True]):        # a run ends at the next fix that is right
        if w:
            n += 1
        elif p and n:
            runs.append(n); n = 0
    nat = eg.score_loop(nav_system, rows, site)
    rng = np.random.default_rng([eg.INJ_SEED, k])
    inj = {q: eg.score_loop(nav_system, eg.inject(rows, span, rng), site)["hmi"] for q, span in eg.INJECT.items()}
    e = nat.pop("errs_available")
    out = dict(k=k, seconds=rows[-1]["t"], **nat, err_p50=float(np.median(e)) if e else None, err_p95=float(np.percentile(e, 95)) if e else None,
               err_max=max(e) if e else None, injected_hmi=inj, fixes=int(sum(passed)), wrong_fixes=int(sum(wrong)), wrong_runs=runs,
               agl_median=float(np.median([float(f["agl_m"]) for f in rows])))
    cols = {q: np.array([np.nan if v is None or v == "" else float(v) for v in (m if q == "match_err_m" else f[q] for f, m in zip(rows, match_err))],
                        np.float32) for q in KEEP}
    cols["v2_reason"] = np.array([f["v2_reason"] for f in rows])
    return out, cols


def fly_site(pool, spec, loops, out):
    name, idx, t0 = spec["name"], int(spec["name"][1:]), time.time()
    assert spec["set"] == "wave", "sealed sites are not to be fetched or flown"
    fs.SITES[name] = (spec["lon"], spec["lat"], "random", "wave", "")
    res = dict(site=name, lon=spec["lon"], lat=spec["lat"], system=nav_system.NAME, scorer=eg.sha_file(eg.__file__)[:12])
    try:
        man = fs.fetch_site(name, spec["lon"], spec["lat"], "random", "wave", "")
        cert = certify_maps.certify(name)
        res.update(world=man["files"]["world"]["datetime"][:10], map=man["files"]["map"]["datetime"][:10], relief_m=man["dem_range_m"][1] - man["dem_range_m"][0],
                   map_status=cert["status"], map_bound_m=cert["map_bias_bound_m"])
        if res["relief_m"] > MAX_RELIEF_M:
            res["skipped"] = f"relief over {MAX_RELIEF_M:.0f} m"
        else:
            ks = [1000 + 100 * idx + j for j in range(loops)]           # own loop shape and noise for every flight
            st = pool.map(gauntlet.task, [(name, k, str(WORK / "raw"), 2.0, [80.0, 70.0, 60.0, 50.0], str(WORK / "patches")) for k in ks], chunksize=1)
            bad = [s for s in st if s[2] not in ("ok", "skipped")]
            if bad:
                res["error"] = (WORK / "raw" / name / f"loop{bad[0][1]:03d}" / "error.txt").read_text()[-600:]
            good = [s[1] for s in st if s[2] in ("ok", "skipped")]
            done = pool.map(finish_flight, [(name, idx, k) for k in good], chunksize=1)
            res["flights"] = [d[0] for d in done]
            np.savez_compressed(out / f"{name}.npz", **{f"{d[0]['k']}/{q}": v for d in done for q, v in d[1].items()})
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["wall_s"] = time.time() - t0
    (out / f"{name}.json").write_text(json.dumps(res))
    for sub in ("sites", "patches", "raw", "struct", "fused"):
        shutil.rmtree(WORK / sub / name, ignore_errors=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True); ap.add_argument("--of", type=int, required=True)
    ap.add_argument("--loops", type=int, default=4); ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--wave", default="wave1"); ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    out = ROOT / "results" / "swarm" / a.wave
    out.mkdir(parents=True, exist_ok=True)
    todo = [s for s in json.loads((ROOT / "data" / "random_sites.json").read_text())["sites"] if s["set"] == "wave"][a.shard::a.of]
    todo, t0 = [s for s in todo if not (out / f"{s['name']}.json").exists()][:a.limit], time.time()
    for i, s in enumerate(todo):
        with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            r = fly_site(pool, s, a.loops, out)
        f = r.get("flights", [])
        print(f"[{i + 1}/{len(todo)}] {s['name']} {r.get('skipped') or r.get('error', '')[-160:] or 'ok'}: {len(f)} flights, hazardous "
              f"{sum(x['hmi'] for x in f)}, wrong fixes {sum(x['wrong_fixes'] for x in f)}/{sum(x['fixes'] for x in f)}, {r['wall_s']:.0f} s "
              f"(elapsed {(time.time() - t0) / 60:.0f} min)", flush=True)
    print("SHARD FINISHED", flush=True)


if __name__ == "__main__":
    main()
