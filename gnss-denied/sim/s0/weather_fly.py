"""Fly the stored clear flights again in bad weather. Marks, levels and sites: results/weather/PASS_MARKS.md. Filter, matchers and scorer unchanged.

Veraval (india.py's 48 flights at 100 m) and two flights on each of 24 random wave sites (swarm.py's first two loops), same seeds, so each flight has a clear twin.
Result: results/weather/<condition>/<level>/<block or site>.npz and .json, pushed by the caller. Finished files are skipped. `twin` flies without weather and compares with the stored flights.
Usage: python weather_fly.py twin | python weather_fly.py fly --condition gusts [--levels L1 L2 L3] [--places VER-1 r001 ...] [--workers 4] [--push]"""
import argparse
import fcntl
import json
import shutil
import subprocess
import time
from multiprocessing import Pool

import swarm                                                                    # first: one OpenCV thread, work folders
import cv2
import numpy as np

import certify_maps
import fetch_sites as fs
import india
import realism
import weather_sun

ROOT, WORK = swarm.ROOT, swarm.WORK
OUT, WAVE1 = ROOT / "results" / "weather", ROOT / "results" / "swarm" / "wave1"
CONDITIONS = {
    "gusts": {"L1": dict(wind_mps=0.0, exposure_ms=2.0, vibration_deg=0.1), "L2": dict(wind_mps=6.0, exposure_ms=8.0, vibration_deg=0.3), "L3": dict(wind_mps=12.0, exposure_ms=20.0, vibration_deg=0.5)},
    "fog": {f"V{v:g}": dict(visibility_km=v) for v in (5.0, 2.0, 1.0, 0.5, 0.3, 0.2)},
    "water": {f"F{100 * v:.0f}": dict(flooded_share=v) for v in (0.05, 0.15, 0.3)},
    "rain": {f"D{100 * v:.0f}": dict(lens_drops=v) for v in (0.05, 0.15, 0.3, 0.55)},
    "sun": {f"E{v}": dict(sun_deg=float(v)) for v in (45, 25, 15, 8)},               # weather_sun.py, Veraval only
}
BLOCKS = list(india.SITES["veraval"]["blocks"])
TRAILER = "Co-Authored-By: Claude <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01YZTstZDzyJfEVXiZQK3vWN"
N_SITES, LOOPS, PICK_SEED = 24, 2, 20261224


def wave_sites():
    """24 of wave 1's sites with a certified map, relief as flown, drawn once with a fixed seed. Nothing about their results is looked at."""
    pool = []
    for s in json.loads((ROOT / "data" / "random_sites.json").read_text())["sites"]:
        p = WAVE1 / f"{s['name']}.json"; w = json.loads(p.read_text()) if s["set"] == "wave" and p.exists() else {}
        if w.get("flights") and len(w["flights"]) >= LOOPS and w["map_status"] == "certified":
            pool.append(s)
    pick = sorted(np.random.default_rng(PICK_SEED).choice(len(pool), N_SITES, replace=False)); return {pool[i]["name"]: pool[i] for i in pick}


def prepare(place):
    """Photos, height and map check of a place, as the clear flights had them. Returns the flights: (name, k, height, idx)."""
    if place in BLOCKS:
        jobs, sums = india.build("veraval", place, 100); old = json.loads((india.OUT / "flights" / "veraval_100" / f"{place}.json").read_text())
        assert json.loads(json.dumps(sums)) == old, "Veraval photos differ from those of the clear flights"
        return jobs
    s = wave_sites()[place]; assert s["set"] == "wave"; fs.SITES[place] = (s["lon"], s["lat"], "random", "wave", ""); idx = int(place[1:]); w = json.loads((WAVE1 / f"{place}.json").read_text())
    man = fs.fetch_site(place, s["lon"], s["lat"], "random", "wave", ""); cert = certify_maps.certify(place)
    got = (man["files"]["world"]["datetime"][:10], man["files"]["map"]["datetime"][:10], cert["status"], round(cert["map_bias_bound_m"], 3)); want = (w["world"], w["map"], w["map_status"], round(w["map_bound_m"], 3))
    assert got == want, f"{place}: photos or map check differ from the clear flights: {got} {want}"
    return [(place, 1000 + 100 * idx + j, 100, idx) for j in range(LOOPS)]


def fly(a):
    job, spec = a; name, k = job[:2]; loop = f"loop{k:03d}"; cv2.setNumThreads(1)
    for sub in ("raw", "fused"):
        shutil.rmtree(WORK / sub / name / loop, ignore_errors=True)
    low = bool(spec) and "sun_deg" in spec
    with (weather_sun if low else realism).flying(spec, k) as log:
        r = india.fly(job)
        if r[2]:
            return r[:3], None, None
        L = np.array(log, np.float32) if spec else None; w = realism._now.get("loop")
        info = dict(name=name, k=k, spec=spec, speed_mps=w.speed, clear_speed_mps=w.p.mean_speed_mps, tilt_max_deg=float(L[:, 0].max()), rate_p95_dps=float(np.percentile(L[:, 1], 95)),
                    smear_median_px=float(np.median(L[:, 2])), smear_max_px=float(L[:, 2].max()), light_left=float(np.median(L[:, 3])), blocked=float(L[:, 4].mean()), water=realism._now.get("water")) if spec else dict(name=name, k=k)
    if low:
        info["sun"] = dict(weather_sun._seen)
    cols = r[3]
    if spec:
        cols.update({q: L[:, i] for i, q in enumerate(("tilt_deg", "rate_dps", "smear_px", "light_left", "blocked"))})
    return (name, k, None), cols, info


def clean(jobs, keep_sites):
    for sub in ("patches", "raw", "struct", "fused") + (() if keep_sites else ("sites",)):
        for n in {j[0] for j in jobs}:
            shutil.rmtree(WORK / sub / n, ignore_errors=True)


def stored(name, k):
    """The clear twin's columns."""
    z, key = (np.load(india.OUT / "flights" / "veraval_100" / f"{name.split('_')[0]}.npz"), f"{name}/{k}") if name.startswith("VER") else (np.load(WAVE1 / f"{name}.npz"), str(k))
    return {q.rsplit("/", 1)[1]: z[q] for q in z.files if q.startswith(key + "/")}


def same(cols, old):
    bad = []
    for q, v in old.items():
        if not (np.array_equal(cols[q], v, equal_nan=v.dtype.kind == "f") and cols[q].dtype == v.dtype and cols[q].tobytes() == v.tobytes()):
            bad.append(q)
    return bad


def twin(workers):
    ok = True
    for place in (BLOCKS[0], next(iter(wave_sites()))):
        jobs = prepare(place)[:2]
        for label, spec in (("switch off", None), ("switch on, everything zero", {})):
            with Pool(workers) as pool:
                R = pool.map(fly, [(j, spec) for j in jobs], chunksize=1)
            for (n, k, e), cols, _ in R:
                bad = [e] if e else same(cols, stored(n, k)); ok &= not bad
                print(f"{n} flight {k}, {label}: " + (f"DIFFERENT {bad}" if bad else f"byte-identical in all {len(stored(n, k))} columns"), flush=True)
            clean(jobs, True)
    print("TWINS IDENTICAL" if ok else "TWINS DIFFER"); raise SystemExit(not ok)


def push(msg):
    g = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
    with open(WORK / "push.lock", "w") as lock:                                   # two lanes may fly at once
        fcntl.flock(lock, fcntl.LOCK_EX); g("add", "results/weather"); g("commit", "-m", msg, "-m", TRAILER)
        for i in range(4):
            r = g("push", "-u", "origin", "swarm/wave3-weather")
            if r.returncode == 0:
                return
            time.sleep(2 ** (i + 1))
    print("push failed:", r.stderr[-300:], flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["twin", "fly", "sites"]); ap.add_argument("--condition", choices=list(CONDITIONS)); ap.add_argument("--levels", nargs="+"); ap.add_argument("--places", nargs="+")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--push", action="store_true"); a = ap.parse_args(); t0 = time.time()
    if a.what == "sites":
        print(" ".join(wave_sites())); return
    if a.what == "twin":
        return twin(a.workers)
    levels = {q: v for q, v in CONDITIONS[a.condition].items() if not a.levels or q in a.levels}
    for place in a.places or BLOCKS + list(wave_sites()):
        todo = [q for q in levels if not (OUT / a.condition / q / f"{place}.json").exists()]
        if not todo:
            continue
        jobs = prepare(place)
        for q in todo:
            t1 = time.time()
            with Pool(a.workers) as pool:
                R = pool.map(fly, [(j, levels[q]) for j in jobs], chunksize=1)
            bad = [r[0] for r in R if r[0][2]]; assert not bad, bad[0]
            d = OUT / a.condition / q; d.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(d / f"{place}.npz", **{f"{r[0][0]}/{r[0][1]}/{c}": v for r in R for c, v in r[1].items()}); (d / f"{place}.json").write_text(json.dumps([r[2] for r in R], indent=0))
            clean(jobs, True); print(f"{place} {a.condition} {q}: {len(R)} flights, {time.time() - t1:.0f} s, total {(time.time() - t0) / 60:.0f} min", flush=True)
        if a.push:
            push(f"gnss-denied weather: {a.condition}, {place} flown")
    print("ALL FLOWN", flush=True)


if __name__ == "__main__":
    main()
