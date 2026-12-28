"""Everything at once: flights over Indian photos in which wind, light, haze, water, drops, camera delay and errors of gyro, compass, barometer and odometry act together. Marks: results/india_real/PASS_MARKS.md

Unlike the other Indian flights nothing is replayed or corrected afterwards: every picture goes through the software that flies (px4/chain.FrontEnd, px4/online.OnlineFilter), and the matcher looks where the FILTER
believes to be, not near the truth. Wrong matches, lost odometry and a wandering position can therefore feed each other, as in a real flight. No autopilot: the vehicle flies its loop whatever the filter says.
Weather in the picture: realism.py of sub-session A, unchanged. Levels: calm (the simulator's usual errors only), day, hard; every draw comes from (SEED, level, flight).
NOT in it: moving cars, people and crops, shadows of buildings and trees, a season gap over the monsoon, night, heat. Truth is the camera date's photo; no real flight. "Contains Satellogic EarthView data, CC BY 4.0."
Usage: python india_real.py fly --level calm|day|hard [--second] [--set dev] [--blocks VER-1 ...] [--first N] [--workers 4]      python india_real.py score [--second] [--set dev]      python india_real.py attack [--second]
--second: the front end's second way in, both matchers together, is open everywhere on the map; --second 2: only where the map does not repeat itself, repeats.py (results/second_door/PASS_MARKS.md); --second 0: shut, for want of older photos. Since the owner's decision of 2026-12-28 the default is 2, as in px4/chain.py (it was 0 before, but for 06:45 to 10:30 UTC on 2026-12-26); what imports this file says itself which it wants (SECOND, 0 unless set)."""
import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool

import india_height as H                                                         # first: thread limits, work folders, fast ray casting
import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
import gauntlet
import india
import realism
import repeats
from frames import Camera, rot_x, rot_y, rot_z
from gates import stage1
from run_s0 import BARO_BIAS_M, BARO_SIGMA_M, ODO_STEP_SIGMA_M, REAL_RAY_STEP_M
from sites import GauntletSite

sys.path.append(str(india.ROOT / "px4"))
import chain                                                                     # noqa: E402
import nav_system                                                                # noqa: E402
from online import OnlineFilter                                                  # noqa: E402

OUT, SEED, RATE, LONGEST_S, LIMIT_M = india.ROOT / "results" / "india_real", 20261225, 2.0, 300.0, 4.0
START_M, START_SIGMA_M = 2.0, 3.0                                               # GNSS until the flight begins: its error per axis, and what the filter is told (as px4/flight.py)
LEVELS = {
    "calm": dict(),
    "day": dict(wind_mps=(2, 8), exposure_ms=(0.5, 2, "log"), vibration_deg=(0.01, 0.05), k1=(-0.005, 0.005), visibility_km=(5, 20), sun_azimuth_deg=(-60, 60), sun_elevation_deg=(35, 65), cloud_cover=(0, 0.3), read_noise_gain=(1, 2),
                exposure_ev=(-0.3, 0.3), gamma=(0.9, 1.15), jpeg_quality=(80, 95), flooded_share=(0, 0.05), lens_drops=(0, 0.03),
                delay_ms=(5, 20), turn_deg_min=(0.5, 0.5), scale=(0.01, 0.01), bias_mps=(0.0, 0.05), baro_drift_m=(0, 2), losses=1, loss_s=(5, 5)),
    "hard": dict(wind_mps=(8, 12), exposure_ms=(2, 8, "log"), vibration_deg=(0.05, 0.1), rolling_us_per_line=(10, 30), k1=(-0.01, 0.01), visibility_km=(1, 5), sun_azimuth_deg=(-60, 60), sun_elevation_deg=(10, 35), cloud_cover=(0.2, 0.5),
                 read_noise_gain=(2, 4), exposure_ev=(-0.5, 0.5), gamma=(0.8, 1.25), jpeg_quality=(60, 90), flooded_share=(0.05, 0.2), lens_drops=(0.05, 0.2),
                 delay_ms=(20, 50), turn_deg_min=(2, 4), scale=(0.02, 0.05), bias_mps=(0.05, 0.05), baro_drift_m=(2, 4), losses=2, loss_s=(5, 30), baro_step_m=(3, 6), fog_km=(0.3, 1), compass=True)}
PICTURE = set(realism.SPEC)
FINAL = {b for s in H.SETS["final"].values() for b in s["blocks"]}
SECOND = 0                                                                       # --second [2]
FOLDER = lambda level: level + ("", "_second", "_second2")[SECOND]
COLS = ["t", "true_x", "true_y", "est_x", "est_y", "pl", "used", "prior_x", "prior_y", "odo_x", "odo_y", "lost", "z_err", "yaw_err", "visibility", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", *attitude.FIELDS, "shot_x", "shot_y", "accepted"]


def draw(level, k):
    """All disturbances of a flight; signs and moments (as shares of the flight) too."""
    rng, out = np.random.default_rng([SEED, list(LEVELS).index(level), k]), {}
    for q, r in LEVELS[level].items():
        out[q] = r if isinstance(r, (int, bool)) else math.exp(rng.uniform(math.log(r[0]), math.log(r[1]))) if len(r) > 2 else float(rng.uniform(r[0], r[1]))
    s = rng.choice([-1, 1], 4); at = rng.uniform(0.15, 0.75, 6); u = rng.uniform(0, 1, 8); n = out.get("losses", 0)
    out.update(turn_deg_min=float(s[0]) * out.get("turn_deg_min", 0.5), scale=float(s[1]) * out.get("scale", 0.01), bias=[out.get("bias_mps", 0.0) * f(2 * math.pi * u[0]) for f in (math.cos, math.sin)], phase=2 * math.pi * u[1])
    # losses in the first and the second half; how the odometry fails; 0 or 1 pictures until it says so; in the last of two the camera fails too
    out["loss"] = [dict(at=float(0.15 + 0.35 * (i + u[2 + i]) if n > 1 else at[0]), s=float(rng.uniform(*LEVELS[level]["loss_s"])), frozen=bool(u[4 + i] < 0.5), late=int(u[6 + i] < 0.5), blind=i == 1) for i in range(n)]
    out["baro_step"] = [float(at[1]), float(s[2]) * out.pop("baro_step_m")] if "baro_step_m" in out else None
    out["fog"] = [float(at[2]), float(rng.uniform(20, 60)), out.pop("fog_km")] if "fog_km" in out else None
    if out.pop("compass", False):                                                 # half of the flights: 30 deg coming and going within 20 to 60 s; the others: 60 deg at once for 10 to 30 s
        slow = k % 2 == 0; out["compass"] = dict(at=float(at[3]), s=float(rng.uniform(20, 60) if slow else rng.uniform(10, 30)), deg=float(s[3]) * (30.0 if slow else 60.0), slow=slow)
    return out


def fly(a):
    name, k, level, idx, first = a; cv2.setNumThreads(1); q = draw(level, k); site = GauntletSite(name); rng = np.random.default_rng([SEED, 7, k]); gauntlet._cache.clear()
    p = H.height.follow_terrain(india.run_random(np.random.default_rng([gauntlet.BASE_SEED, k]), 0.0), site.world_dem, 100.0); spec = dict(realism.SPEC, **{x: v for x, v in q.items() if x in PICTURE}); clear = spec["visibility_km"]
    loop = realism.WeatherLoop(p, spec, k); T = min(loop.period_s, LONGEST_S); t = np.arange(0.0, T, 1 / RATE)[:first]; T = float(t[-1]); n = len(t); realism._now.clear(); realism._now.update(spec=spec, k=k, log=[], loop=loop)
    info = json.loads((H.WORK / "sites" / name / "certificate.json").read_text()); front, cam = chain.FrontEnd(site), Camera(); front.ground = repeats.Ground(site.map_tex) if SECOND == 2 else chain.StableGround(name); front.ground.ok = [True] * 99 if SECOND == 1 else getattr(front.ground, "ok", None); err = attitude.persistent_errors(t, rng)
    P = np.array([loop._state(x)[0] for x in t]); within = lambda x, at, s: at * T <= x < at * T + s
    f = OnlineFilter(P[0, :2] + rng.normal(0, START_M, 2), START_SIGMA_M, info); odo, last, rows, seen = P[0, :2].copy(), np.zeros(2), [], []; delay = q.get("delay_ms", 0.0) / 1000
    for i, x in enumerate(t):
        now = [l for l in q["loss"] if within(x, l["at"], l["s"]) and i]; lost = any(within(t[max(0, i - l["late"])], l["at"], l["s"]) for l in now); blind = any(l["blind"] for l in now)
        if i:
            th = math.radians(q["turn_deg_min"]) / 60 * x; c, s = math.cos(th), math.sin(th); d = (P[i, :2] - P[i - 1, :2]) * (1 + q["scale"]); d = np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]]) + np.array(q["bias"]) / RATE
            d = (np.zeros(2) if now[0]["frozen"] else last) if now else d; last = d; odo = odo + d + (0 if now else rng.normal(0, ODO_STEP_SIGMA_M, 2))
        r = loop._state(x)[2]; yaw = err[i, 2]; v = q.get("compass")
        if v and within(x, v["at"], v["s"]):
            yaw += math.radians(v["deg"]) * (math.sin(math.pi * (x - v["at"] * T) / v["s"]) if v["slow"] else 1.0)
        dz = BARO_BIAS_M + rng.normal(0, BARO_SIGMA_M) + q.get("baro_drift_m", 0.0) * math.sin(2 * math.pi * x / 300 + q["phase"]) + (q["baro_step"][1] if q["baro_step"] and x >= q["baro_step"][0] * T else 0.0)
        r_est = rot_z(yaw) @ r @ rot_x(err[i, 0]) @ rot_y(err[i, 1]); shot = max(0.0, x - delay + (rng.normal(0, 0.002) if delay else 0.0)); c0, _, r0 = loop.state(shot)
        spec["visibility_km"] = q["fog"][2] if q["fog"] and within(x, q["fog"][0], q["fog"][1]) else clear
        img, ri = realism.render_frame(site.world_tex, site.world_dem, cam, c0, r0, rng=rng, step_m=REAL_RAY_STEP_M); assert ri["max_abs_residual_m"] < 0.01
        prior = f.predict_xy(*odo, x, lost); g = dict(front.fix(img, np.array([*prior, P[i, 2] + dz]), r_est), t=float(x), odo_x=float(odo[0]), odo_y=float(odo[1]), **({"odo_lost": True} if lost else {}))
        if blind:
            g.update(v2_reason="no_picture", v2_est_x=None, v2_est_y=None)
        o = f.step(g); rows.append([x, *P[i, :2], o["est_x"], o["est_y"], o["pl"], o["used"], *prior, *odo, lost + 2 * bool(now), dz, math.degrees(yaw), spec["visibility_km"], *(math.nan if g.get(z) in (None, "") else float(g[z]) for z in COLS[15:-3]), *c0[:2], stage1(g, nav_system.GATES)[0]]); seen.append(g["v2_reason"])
    L = np.array(realism._now["log"], np.float32); w = dict(name=name, k=k, level=level, draws={x: v for x, v in q.items()}, speed_mps=loop.speed, seconds=T, tilt_max_deg=float(L[:, 0].max()), rate_p95_dps=float(np.percentile(L[:, 1], 95)), smear_median_px=float(np.median(L[:, 2])), blocked=float(L[:, 4].mean()))
    return w, np.array(rows, np.float64), np.array(seen)


def measured(site, block):
    """The same shift, measured here (india_sentinel.direct), for blocks that are not in that table: {(block, date, date): metres}; no answer counts as too far."""
    import india_sentinel
    im, _ = india.block_images(site, block); return {(block, a, c): math.hypot(*k[:2]) if (k := india_sentinel.direct(im[a], im[c])) else math.inf for a, c in H.SETS["final" if block in FINAL else "dev"][site]["pairs"] if a in im and c in im}


def offsets():
    """Shift of the two photos of each pair against each other (results/india_sets/sentinel.md, measured without Sentinel-2)."""
    import re
    t = (india.ROOT / "results" / "india_sets" / "sentinel.md").read_text(); return {(b, a, c): math.hypot(float(x), float(y)) for b, a, c, x, y in re.findall(r"^\| ([A-Z]{3}-\d) \| (\d{4}) - (\d{4}) \| ([-+\d.]+) / ([-+\d.]+)", t, re.M)}


def fly_all(which, level, blocks, first, workers):
    if which == "final":
        f = "results/india_real/FREEZE.json"; assert (india.ROOT / f).exists() and not subprocess.run(["git", "status", "--porcelain", "--", f], cwd=india.ROOT, capture_output=True, text=True).stdout, "finals are locked"
    india.SITES.update(H.SETS[which]); t0 = time.time(); shift = offsets()
    for site, s in H.SETS[which].items():
        if site != "veraval":
            H.link(site)
        for block in s["blocks"]:
            d = OUT / FOLDER(level); p = d / f"{block}.npz"
            if p.exists() or (blocks and block not in blocks):
                continue
            if which == "final":
                m = measured(site, block); shift.update(m); print("shift of the photos, m:", {f"{a}-{c}": round(v, 1) for (_, a, c), v in m.items()}, flush=True)
            jobs = [j for j in H.build(site, block, 100)[0] if shift.get((block, *j[0].split("_")[1:3]), 9.9) <= LIMIT_M]
            try:
                if not jobs:
                    print(f"{block}: no pair of photos within {LIMIT_M:g} m, left out", flush=True); continue
                with Pool(workers) as pool:
                    R = pool.map(fly, [(n, k, level, b, first) for n, k, _, b in jobs], chunksize=1)
                if first is None:
                    d.mkdir(parents=True, exist_ok=True); np.savez_compressed(p, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z in R for x, v in (("rows", r), ("reason", z))}); p.with_suffix(".json").write_text(json.dumps([w for w, _, _ in R], indent=0))
                else:
                    for w, r, z in R:
                        print(w["name"], w["k"], measure(r), flush=True)
                print(f"{level} {block}: {len(R)} flights, total {time.time() - t0:.0f} s", flush=True)
            finally:
                for n in {f"{block}_{a}_{c}_H100{x}" for a, c in s["pairs"] for x in "abcd"}:
                    shutil.rmtree(H.WORK / "sites" / n, ignore_errors=True)


def measure(r):
    c = {x: r[:, i] for i, x in enumerate(COLS)}; e = np.hypot(c["est_x"] - c["true_x"], c["est_y"] - c["true_y"]); ok = c["accepted"] > 0; m = np.hypot(c["v2_est_x"] - c["shot_x"], c["v2_est_y"] - c["shot_y"]); a = c["pl"] < 15; told = c["lost"].astype(int) % 2 == 1; back = []
    for i in np.flatnonzero(np.diff(told.astype(int)) == -1) + 1:                 # seconds from the end of a loss to the next trusted output; only if trusted just before it
        j = i - 1
        while j >= 0 and told[j]:
            j -= 1
        if j >= 0 and a[j]:
            b = np.flatnonzero(a[i:]); back.append(float(b[0] / RATE) if len(b) else None)
    return dict(frames=len(r), trusted=int(a.sum()), under10=int((c["pl"] < 10).sum()), hazardous=int((a & (e > 15)).sum()), hazardous10=int(((c["pl"] < 10) & (e > 10)).sum()), misleading=int((e > c["pl"]).sum()), accepted=int(ok.sum()), wrong=int((m[ok] > 10).sum()),
                trusted_lost=int((a & told).sum()), far=int((np.hypot(c["prior_x"] - c["true_x"], c["prior_y"] - c["true_y"]) > 60).sum()), err=[round(float(x), 2) for x in e[a]], worst=round(float((e - c["pl"]).max()), 2), back=back)


def score(which):
    print("| Level | Flights, hours | Pictures matched | At a wrong place | Trusted (15 m) | under 10 m | Hazardous 15 m / 10 m | Misleading (flights) | Trusted while lost | Error while trusted, median / 95 % / largest | Search over 60 m off | Back after a loss, median, share |\n|" + "---|" * 12)
    names = {b for s in H.SETS[which].values() for b in s["blocks"]}; per = {}
    for level in LEVELS:
        F = [p for p in sorted((OUT / FOLDER(level)).glob("*.npz")) if p.stem in names]; M = []
        for p in F:
            z = np.load(p); M += [dict(measure(z[x]), block=p.stem, key=x[:-5]) for x in z.files if x.endswith("/rows")]
        if not M:
            continue
        S = lambda k, q=M: sum(m[k] for m in q); n = S("frames"); e = np.array([x for m in M for x in m["err"]] or [math.nan]); b = [x for m in M for x in m["back"]]; g = [x for x in b if x is not None]; per[level] = M
        print(f"| {level} | {len(M)}, {n / RATE / 3600:.1f} | {100 * S('accepted') / n:.1f} % | {S('wrong')} of {S('accepted')} | {100 * S('trusted') / n:.1f} % | {100 * S('under10') / n:.1f} % | {S('hazardous')} / {S('hazardous10')} | {S('misleading')} ({sum(m['misleading'] > 0 for m in M)}) | {S('trusted_lost')} | "
              f"{np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m | {S('far')} | " + (f"{np.median(g):.0f} s, {len(g)} of {len(b)} |" if g else "- |"))
    for level, M in per.items():
        print(f"\n{level}, trusted per block: " + ", ".join(f"{b} {100 * sum(m['trusted'] for m in M if m['block'] == b) / sum(m['frames'] for m in M if m['block'] == b):.0f} %" for b in dict.fromkeys(m["block"] for m in M))); bad = sorted((m for m in M if m["misleading"]), key=lambda m: -m["worst"])
        for m in bad[:12]:
            print(f"- {m['key']}: {m['misleading']} misleading, {m['hazardous']} hazardous, {m['wrong']} wrong matches, error above the level by at most {m['worst']} m")


def attack_one(a):
    """The seven attacks of the exam over one recorded flight, filter only (the search window does not follow). Three placements each."""
    p, key, idx = a; z = np.load(p); r = z[key]; c = {x: r[:, i] for i, x in enumerate(COLS)}; none = lambda v: None if math.isnan(v) else float(v); rows = []
    for i, why in enumerate(z[key[:-5] + "/reason"]):
        f = {x: none(c[x][i]) for x in COLS[15:-3]}; f.update(v2_reason=str(why), t=float(c["t"][i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i]), true_x=float(c["true_x"][i]), true_y=float(c["true_y"][i]), odo_lost=bool(int(c["lost"][i]) % 2)); rows.append(f)
    run = lambda q: nav_system.navigate([{k: v for k, v in f.items() if k not in ("true_x", "true_y")} for f in q], (c["prior_x"][0], c["prior_y"][0]), START_SIGMA_M, dict(status="certified", map_bias_bound_m=4.0)); out = {}
    e = lambda o: (np.array([math.hypot(x["est_x"] - f["true_x"], x["est_y"] - f["true_y"]) for x, f in zip(o, rows)]), np.array([x["pl"] for x in o])); base = e(run(rows)); same = float(np.abs(np.array(base[1]) - c["pl"]).max())
    for j in range(3):
        rng = np.random.default_rng([SEED, 11, idx, j])
        for q, span in eg.INJECT.items():
            err, pl = e(run(eg.inject(rows, span, rng))); out[q] = out.get(q, 0) + int(((pl < 15) & (err > 15)).sum())
    return dict(block=p.stem, key=key, frames=3 * len(rows), same=same, trusted=int((base[1] < 15).sum()), att=out)


def attack(workers):
    J = [(p, k, i) for i, (p, k) in enumerate((p, k) for p in sorted((OUT / FOLDER("day")).glob("*.npz")) for k in np.load(p).files if k.endswith("/rows"))]
    with Pool(workers) as pool:
        Q = pool.map(attack_one, J, chunksize=1)
    print(f"{len(Q)} flights, 3 placements, second way {('shut', 'open', 'open where the map does not repeat')[SECOND]}; largest difference of the level between the flight and its replay without attack {max(q['same'] for q in Q):.2g} m\n"); print("| | " + " | ".join(eg.INJECT) + " | Sum of | frames |\n|" + "---|" * (len(eg.INJECT) + 3)); S = {q: sum(r["att"][q] for r in Q) for q in eg.INJECT}
    print("| hazardous | " + " | ".join(str(v) for v in S.values()) + f" | {sum(S.values()):,} | {sum(q['frames'] for q in Q):,} |"); print("\nper block: " + ", ".join(f"{b} {sum(sum(r['att'].values()) for r in Q if r['block'] == b)}" for b in dict.fromkeys(r["block"] for r in Q)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly", "score", "attack")); ap.add_argument("--second", type=int, nargs="?", const=1, default=2, choices=(0, 1, 2)); ap.add_argument("--level", choices=list(LEVELS)); ap.add_argument("--set", choices=("dev", "final"), default="dev"); ap.add_argument("--blocks", nargs="+"); ap.add_argument("--first", type=int); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args(); SECOND = a.second
    fly_all(a.set, a.level, a.blocks, a.first, a.workers) if a.what == "fly" else attack(a.workers) if a.what == "attack" else score(a.set)
