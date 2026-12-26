"""Flights over real satellite photos of India in which the odometry is computed from the very pictures the drone sees (pic_odo.py), and seasons of an Indian year. Everything else as in india_real.py: gusts, sensors, light, water, delay, the software that flies.
Marks: results/india_live/MARKS.md. Development blocks only.
Usage: python india_live.py fly LEVEL seen|formula [--blocks VER-5 ...] [--workers 4] [--first N] [--most N] [--tag practice]"""
import argparse
import json
import math
import shutil
import time
from multiprocessing import Pool

import cv2
import numpy as np

import frontend
import india
import india_real as R
import sites
from pic_odo import PictureOdometry

H = R.H; OUT = india.ROOT / "results" / "india_live"; 
# Seasons. Ranges are assumptions, no measurements: visibility words as weather services use them (haze under 5 km, fog under 1 km, dense fog under 0.2 km), the rest from what day and hard in india_real.py span.
AIR = dict(exposure_ms=(0.5, 2, "log"), vibration_deg=(0.01, 0.05), k1=(-0.005, 0.005), read_noise_gain=(1, 2), exposure_ev=(-0.3, 0.3), gamma=(0.9, 1.15), jpeg_quality=(80, 95), delay_ms=(5, 20), turn_deg_min=(0.5, 0.5), scale=(0.01, 0.01), bias_mps=(0.0, 0.05))
LEVELS = {
    "monsoon": dict(AIR, wind_mps=(4, 10), visibility_km=(2, 8), sun_azimuth_deg=(-60, 60), sun_elevation_deg=(35, 65), cloud_cover=(0.4, 0.8), exposure_ms=(1, 5, "log"), flooded_share=(0.05, 0.3), lens_drops=(0.05, 0.4), baro_drift_m=(1, 4)),
    "winter": dict(AIR, wind_mps=(0, 4), visibility_km=(1.5, 6), sun_azimuth_deg=(-60, 60), sun_elevation_deg=(15, 40), cloud_cover=(0, 0.2), flooded_share=(0, 0.03), lens_drops=(0, 0.03), baro_drift_m=(0, 2), fog_km=(0.15, 0.8, "log")),      # a fog bank rolls in
    "summer": dict(AIR, wind_mps=(5, 12), visibility_km=(1.5, 5), sun_azimuth_deg=(-60, 60), sun_elevation_deg=(55, 80), cloud_cover=(0, 0.1), flooded_share=(0, 0.02), lens_drops=(0, 0), baro_drift_m=(1, 3)),                                 # dust haze, gusts
    "dusk": dict(AIR, wind_mps=(0, 6), visibility_km=(3, 10), sun_azimuth_deg=None, sun_elevation_deg=None, cloud_cover=(0, 0), exposure_ms=(8, 20, "log"), read_noise_gain=(4, 10), exposure_ev=(-1.5, -0.5), flooded_share=(0, 0.05), lens_drops=(0, 0.03), baro_drift_m=(0, 2))}   # no direct sun
NAMES = [*R.LEVELS, *LEVELS]


def draw(level, k):
    if level in R.LEVELS:
        return R.draw(level, k)
    rng, out = np.random.default_rng([R.SEED, NAMES.index(level), k]), {}
    for q, r in LEVELS[level].items():
        if r is not None:
            out[q] = math.exp(rng.uniform(math.log(r[0]), math.log(r[1]))) if len(r) > 2 else float(rng.uniform(r[0], r[1]))
    s = rng.choice([-1, 1], 4); u = rng.uniform(0, 1, 8); out.update(turn_deg_min=float(s[0]) * out["turn_deg_min"], scale=float(s[1]) * out["scale"], bias=[out["bias_mps"] * f(2 * math.pi * u[0]) for f in (math.cos, math.sin)], phase=2 * math.pi * u[1], loss=[], baro_step=None)
    out["bank"] = dict(at=float(rng.uniform(0.2, 0.5)), ramp=float(rng.uniform(20, 60)), s=float(rng.uniform(20, 90)), km=out.pop("fog_km")) if "fog_km" in out else None; out["fog"] = None
    return out


def sight(q, x, T, clear):
    """Visibility at second x, km: the fog bank comes and goes over ramp seconds, even steps in the logarithm."""
    b = q.get("bank")
    if b:
        a = x - b["at"] * T; w = np.clip(min(a / b["ramp"], (2 * b["ramp"] + b["s"] - a) / b["ramp"]), 0, 1); return float(math.exp((1 - w) * math.log(clear) + w * math.log(min(b["km"], clear))))
    return q["fog"][2] if q.get("fog") and q["fog"][0] * T <= x < q["fog"][0] * T + q["fog"][1] else clear


def fly(a):
    """india_real.fly with this odometry. In "seen" the losses of the draw are left out: the odometry says itself when it is lost."""
    name, k, level, idx, first, how = a; cv2.setNumThreads(1); q = draw(level, k); site = R.GauntletSite(name); rng = np.random.default_rng([R.SEED, 7, k]); R.gauntlet._cache.clear(); re = R.realism; dt = 1 / R.RATE
    p = H.height.follow_terrain(india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED, k]), 0.0), site.world_dem, 100.0); spec = dict(re.SPEC, **{x: v for x, v in q.items() if x in R.PICTURE}); clear = spec["visibility_km"]
    loop = re.WeatherLoop(p, spec, k); T = min(loop.period_s, R.LONGEST_S); t = np.arange(0.0, T, dt)[:first]; re._now.clear(); re._now.update(spec=spec, k=k, log=[], loop=loop)
    info = json.loads((H.WORK / "sites" / name / "certificate.json").read_text()); cam = R.Camera(); front = R.chain.FrontEnd(site); front.ground = R.chain.StableGround(name); err = R.attitude.persistent_errors(t, rng); P = np.array([loop._state(x)[0] for x in t])
    f = R.OnlineFilter(P[0, :2] + rng.normal(0, R.START_M, 2), R.START_SIGMA_M, info); odo, last, rows, why = P[0, :2].copy(), np.zeros(2), [], []; delay = q.get("delay_ms", 0.0) / 1000; eye = PictureOdometry(cam); lost, steps = False, []
    for i, x in enumerate(t):
        dz = R.BARO_BIAS_M + rng.normal(0, R.BARO_SIGMA_M) + q.get("baro_drift_m", 0.0) * math.sin(2 * math.pi * x / 300 + q["phase"]); drift = math.radians(q["turn_deg_min"]) / 60 * x; r = loop._state(x)[2]; tilt = R.rot_x(err[i, 0]) @ R.rot_y(err[i, 1])
        shot = max(0.0, x - delay + (rng.normal(0, 0.002) if delay else 0.0)); c0, _, r0 = loop.state(shot); spec["visibility_km"] = sight(q, x, T, clear); img, ri = re.render_frame(site.world_tex, site.world_dem, cam, c0, r0, rng=rng, step_m=R.REAL_RAY_STEP_M); assert ri["max_abs_residual_m"] < 0.01
        true = P[i, :2] - P[i - 1, :2] if i else np.zeros(2)
        if how == "seen":
            here = f.predict_xy(*odo, x, lost); ground = float(site.map_dem.sample(np.array([here[0]], np.float32), np.array([here[1]], np.float32))[0]); d = eye.step(img, R.rot_z(drift) @ r @ tilt, P[i, 2] + dz - ground); lost = d is None; last = last if lost else d; odo = odo + last
        elif i:
            c, s = math.cos(drift), math.sin(drift); d = true * (1 + q["scale"]); odo = odo + np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]]) + np.array(q["bias"]) * dt + rng.normal(0, R.ODO_STEP_SIGMA_M, 2)
        steps.append([*true, *(eye.v if how == "seen" else (0, 0)), *(eye.log[-1] if eye.log else (0, 0))]); prior = f.predict_xy(*odo, x, lost); g = dict(front.fix(img, np.array([*prior, P[i, 2] + dz]), R.rot_z(err[i, 2]) @ r @ tilt), t=float(x), odo_x=float(odo[0]), odo_y=float(odo[1]), **({"odo_lost": True} if lost else {})); o = f.step(g)
        rows.append([x, *P[i, :2], o["est_x"], o["est_y"], o["pl"], o["used"], *prior, *odo, int(lost), dz, math.degrees(err[i, 2]), spec["visibility_km"], *(math.nan if g.get(z) in (None, "") else float(g[z]) for z in R.COLS[15:-3]), *c0[:2], R.stage1(g, R.nav_system.GATES)[0]]); why.append(g["v2_reason"])
    L = np.array(re._now["log"], np.float32); return dict(name=name, k=k, level=level, how=how, draws=q, speed_mps=loop.speed, seconds=float(t[-1]), blocked=float(L[:, 4].mean())), np.array(rows), np.array(why), np.array(steps)


def fly_all(level, how, blocks, workers, first, most, tag):
    H.WORK = india.WORK.parent / f"swarm_work_live_{tag}_{level}_{how}"; sites.SITES_DIR = frontend.SITES_DIR = H.WORK / "sites"; india.SITES.update(H.SETS["dev"]); shift = R.offsets(); t0 = time.time(); d = OUT / tag / f"{level}_{how}"; d.mkdir(parents=True, exist_ok=True)
    for site, s in H.SETS["dev"].items():
        if site != "veraval":
            H.link(site)
        for b in s["blocks"]:
            p = d / f"{b}.npz"
            if p.exists() or (blocks and b not in blocks):
                continue
            J = [j for j in H.build(site, b, 100)[0] if shift.get((b, *j[0].split("_")[1:3]), 9.9) <= R.LIMIT_M][:most]
            if J:
                with Pool(workers) as pool:
                    Q = pool.map(fly, [(n, k, level, i, first, how) for n, k, _, i in J], chunksize=1)
                np.savez_compressed(p, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z, c in Q for x, v in (("rows", r), ("reason", z), ("steps", c))}); p.with_suffix(".json").write_text(json.dumps([w for w, *_ in Q], indent=0)); print(f"{level} {how} {b}: {len(Q)} flights, {time.time() - t0:.0f} s", flush=True)
    shutil.rmtree(H.WORK, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly",)); ap.add_argument("level", nargs="?", choices=NAMES); ap.add_argument("how", nargs="?", choices=("seen", "formula")); ap.add_argument("--blocks", nargs="+"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--first", type=int); ap.add_argument("--most", type=int, help="at most this many flights a block"); ap.add_argument("--tag", default="", help="folder inside results/india_live, e.g. practice"); a = ap.parse_args()
    fly_all(a.level, a.how, a.blocks, a.workers, a.first, a.most, a.tag)
