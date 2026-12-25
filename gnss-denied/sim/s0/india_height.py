"""Test H: flights at a set height above the GROUND over Indian photos (not above the highest hill, as india.py flies). Marks: results/india_sets/PASS_MARKS.md, part 3.

Everything but the height profile is india.py's chain: its photos, camera, matchers, front end, filter, scorer functions. india.py itself is not touched (its checksum belongs to the iDEX freeze).
The flight follows the ground: the first 8 harmonics of the ground height along the loop (height.follow_terrain). Patch, loop and search: patch 80 m x height / 100 m, loop as large as the
1.5 km block allows, search 60 m to each side at every height, as in flight. 100 m: 0.6 m pixels, four windows; higher: the photo's own 1 m pixels, the whole block, four loops.
Tilt error: each flight is drawn once and scored twice, with 0.5 / 2 deg (today's assumption: roll and pitch / heading) and 0.2 / 0.8 deg; the filter is told which.
Truth is the camera date's photo. No flight in India. "Contains Satellogic EarthView data, CC BY 4.0." Height: Copernicus GLO-30.
Usage: python india_height.py fly --set dev|final --heights 100 150 200 300 400 [--blocks VER-5 ...] [--workers 4]      python india_height.py score [--set dev]"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import india                                                                     # first: one OpenCV thread, work folders, paths
import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
import frontend
import gauntlet
import height
import nav_system
import navfix
import render
import run_struct
import sites
import swarm
import tilt_spec
from evaluate_v2 import load
from gates import stage1
from trajectory import Loop, LoopParams

sys.path.append(str(india.ROOT / "data"))
import fetch_india_sets as sets                                                  # noqa: E402

OUT, WORK = india.ROOT / "results" / "india_sets" / "height", india.WORK
TILTS, KEEP = ((0.5, 2.0), (0.2, 0.8)), swarm.KEEP + ["match_dx", "match_dy", "ground_e", "ground_n"]
SCALE = {100: 1.0, 150: 1.4, 200: 1.3, 300: 1.0, 400: 0.85}                      # loop size against the exam's, so that the camera's footprint stays inside the block
OLD = india.SITES["veraval"]
SETS = {"dev": {"veraval": OLD, "ver2": dict(OLD, blocks={b: sets.BLOCKS[b][2:4] for b in ("VER-5", "VER-6", "VER-7", "VER-8")})},
        "final": {"por2": dict(india.SITES["porbandar"], blocks={b: sets.BLOCKS[b][2:4] for b in ("POR-7", "POR-8")}, dates={k: v for k, v in india.SITES["porbandar"]["dates"].items() if k != "1227"}, pairs=[("1011", "1112"), ("1011", "1220")]),
                  "vis2": dict(india.SITES["visakhapatnam"], blocks={b: sets.BLOCKS[b][2:4] for b in ("VIS-7", "VIS-8", "VIS-9")})}}


_march = render.raycast


def raycast(dem, c_w, d_w, step_m=None, bisections=20):
    """render.raycast, faster where it is certain that a ray meets the ground only once: steepest ground times flattest ray under 0.95, so the height above the ground falls all along the ray.
    Then a secant search for the zero instead of a march in steps of one pixel. If any ray is not within 0.05 mm after 12 steps, the original does the picture."""
    g = getattr(dem, "_steep", None)
    if g is None or g[1] is not dem.data:
        g = dem._steep = (math.hypot(float(np.abs(np.diff(dem.data, axis=0)).max()), float(np.abs(np.diff(dem.data, axis=1)).max())) / dem.res, dem.data)
    dz = -d_w[..., 2].astype(np.float64); dx, dy = d_w[..., 0].astype(np.float64), d_w[..., 1].astype(np.float64)
    if dz.min() <= 1e-6 or g[0] * float((np.hypot(dx, dy) / dz).max()) >= 0.95:
        return _march(dem, c_w, d_w, step_m, bisections) if dz.min() <= 1e-6 or c_w[2] > render._dem_range(dem)[1] else _careful(dem, c_w, dx, dy, dz, g[0])
    above = lambda t: c_w[2] - t * dz - dem.sample((c_w[0] + t * dx).astype(np.float32), (c_w[1] + t * dy).astype(np.float32))
    t0 = (c_w[2] - float(np.median(dem.data))) / dz; f0 = above(t0); t1 = t0 + f0 / dz; slope = -dz
    for _ in range(12):
        f1 = above(t1)
        if float(np.abs(f1).max()) < 5e-5:
            x, y = (c_w[0] + t1 * dx).astype(np.float32), (c_w[1] + t1 * dy).astype(np.float32); z = (c_w[2] - t1 * dz).astype(np.float32); return x, y, z, z - dem.sample(x, y)
        d = t1 - t0; far = np.abs(d) * dz > 1e-3; slope = np.where(far, (f1 - f0) / np.where(far, d, 1.0), slope); slope = np.clip(slope, -1.96 * dz, -0.04 * dz); t0, f0, t1 = t1, f1, t1 - f1 / slope
    return _march(dem, c_w, d_w, step_m, bisections)


def _careful(dem, c_w, dx, dy, dz, steep, least=0.05):
    """For a drone lower than a summit nearby (the original refuses that). The height above the ground falls by at most dz + steep * |dxy| per unit of t, so a step of height / that rate
    can never pass the first place where the ray meets the ground. Steps are at least 5 cm long (the grid's cells are 0.6 m or more); the first step below the ground is then halved."""
    shape = dz.shape; dx, dy, dz = dx.ravel(), dy.ravel(), dz.ravel(); size = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2); rate = dz + steep * np.hypot(dx, dy); lo, hi = np.zeros_like(dz), np.full_like(dz, np.nan); act = np.arange(dz.size); w = shape[-1]

    def above(t, i):
        pad = -len(i) % w; h = dem.sample(np.pad((c_w[0] + t * dx[i]).astype(np.float32), (0, pad)).reshape(-1, w), np.pad((c_w[1] + t * dy[i]).astype(np.float32), (0, pad)).reshape(-1, w)).ravel()[:len(i)]; return c_w[2] - t * dz[i] - h
    f = above(lo, act); assert f.min() > 0, "the camera is inside the ground"
    for _ in range(20000):
        t = lo[act] + np.maximum(f / rate[act], least / size[act]); f = above(t, act); hit = f <= 0; hi[act[hit]] = t[hit]; lo[act[~hit]] = t[~hit]; act, f = act[~hit], f[~hit]
        if not len(act):
            break
    assert not len(act), "a ray never meets the ground"; every = np.arange(dz.size)
    for _ in range(16):
        t = (lo + hi) / 2; under = above(t, every) <= 0; hi = np.where(under, t, hi); lo = np.where(under, lo, t)
    t = (lo + hi) / 2; x, y, z = ((c + t * q).astype(np.float32).reshape(shape) for c, q in zip(c_w, (dx, dy, -dz))); return x, y, z, z - dem.sample(x, y)


render.raycast = navfix.raycast = raycast


def ground_height(zone, e0, n1, res, n):
    """india.ground_height with the height files joined before the interpolation. The original repeats a file's last row and column over the 30 m to the next one: where a window crosses a full degree this left a step
    (21 deg north, through VER-2 and VER-4: nearly everywhere under 0.2 m, at worst 5.5 m; found 2026-12-25). Elsewhere the same within 1 mm. india.py stays as frozen for iDEX."""
    seen = {}; old = cv2.remap

    def remap(d, u, v, *a, **k):                                                 # the original's own call: catches each file with the window's places in it
        seen[len(seen)] = (d, u, v); return old(d, u, v, *a, **k)
    cv2.remap = remap
    try:
        out = india.ground_height(zone, e0, n1, res, n)
    finally:
        cv2.remap = old
    if len(seen) == 1:
        return out
    top, left = max(float(v.min()) for _, _, v in seen.values()), max(float(u.min()) for _, u, _ in seen.values()); d0, u0, v0 = next(q for q in seen.values() if float(q[2].min()) == top and float(q[1].min()) == left)
    rows, cols = {round(float((v0 - v).mean())) // 3600 for _, _, v in seen.values()}, {round(float((u0 - u).mean())) // 3600 for _, u, _ in seen.values()}; big = np.zeros((3600 * len(rows), 3600 * len(cols)), np.float32)
    for d, u, v in seen.values():
        i, j = round(float((v0 - v).mean())), round(float((u0 - u).mean())); big[i:i + 3600, j:j + 3600] = d
    y, x = max(0, int(v0.min()) - 4), max(0, int(u0.min()) - 4); return cv2.remap(big[y:int(v0.max()) + 6, x:int(u0.max()) + 6], u0 - np.float32(x), v0 - np.float32(y), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def link(site):
    """The set's photos under the names india.block_images looks for."""
    s = india.SITES[site]
    for b in s["blocks"]:
        for d, st in s["dates"].items():
            for e, n, _, _ in india.tile_keys(site, b):
                p = india.TILES / site / f"{st}_{e}_{n}.tif"; q = sets.ev(s["zone"], e, n, st)[1]; assert q.exists(), q
                if not p.exists():
                    p.parent.mkdir(parents=True, exist_ok=True); os.link(q, p)


def build(site, block, h):
    """One folder per window and pair of dates. Returns the flights (name, k, height, number)."""
    im, sums = india.block_images(site, block); s = india.SITES[site]; e0, n0 = s["blocks"][block]; n1 = n0 + 3 * india.N; res, n = (0.6, 1666) if h == 100 else (1.0, india.BLOCK_M); jobs = []; bi = int(hashlib.sha256(block.encode()).hexdigest()[:6], 16) % 9000
    for wi, (ox, oy) in enumerate(india.windows(100 if h == 100 else 167)):
        dem = ground_height(s["zone"], e0 + ox, n1 - oy, res, n); c = ((np.arange(n) + 0.5) * res - 0.5).astype(np.float32); U, V = np.meshgrid(c + ox, c + oy)
        cut = {d: np.clip(np.round(cv2.remap(g, U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)), 0, 255).astype(np.uint8) for d, g in im.items()}
        for pi, (mp, cam) in enumerate(s["pairs"]):
            if mp not in cut or cam not in cut:
                continue
            name = f"{block}_{mp}_{cam}_H{h}{'abcd'[wi]}"; d = WORK / "sites" / name; d.mkdir(parents=True, exist_ok=True)
            for role, q in (("world", cam), ("map", mp)):
                cv2.imwrite(str(d / f"{role}.png"), np.dstack([cut[q]] * 3 + [np.full((n, n), 255, np.uint8)]))
            np.save(d / "dem_m.npy", dem); (d / "manifest.json").write_text(json.dumps(dict(name=name, terrain="india", split=s["split"], res_m=res, size_px=n, top_left_utm=[e0 + ox, n1 - oy], epsg=32600 + int(s["zone"][:2]),
                       files=dict(world=dict(item=s["dates"][cam]), map=dict(item=s["dates"][mp])), dem_range_m=[float(dem.min()), float(dem.max())])))
            (d / "certificate.json").write_text(json.dumps(dict(status="certified", map_bias_bound_m=4.0, pairs=[], method=dict(tile_px=416, grid=4 if h == 100 else 3))))
            jobs += [(name, 300000 + 10 * bi + 4 * pi + (wi if h == 100 else j), h, bi) for j in range(1 if h == 100 else 4)]
    return jobs, sums


def fly(a):
    name, k, h, idx = a; f = h / 100.0; s = sites.GauntletSite(name); mid = s.world_dem.data.shape[0] * s.res / 2
    if h > 100:
        s.world_tex = height.Mirror(s.world_tex.data, s.res)                     # past the block's edge the ground goes on mirrored, so that the exposure stays normal

    def path(rng, alt):
        p = india.run_random(rng, alt); g = SCALE[h]; big = mid / 500.0 if h > 100 else 1.0; p = replace(p, center=tuple(mid + (c - 500) * (big if h <= 200 else 0.5) for c in p.center), terms_x=[(q * g, i, b) for q, i, b in p.terms_x], terms_y=[(q * g, i, b) for q, i, b in p.terms_y])
        return height.follow_terrain(p, s.world_dem, float(h))
    gauntlet._cache.clear(); gauntlet._cache[name] = s; gauntlet.random_loop_params = path
    st = gauntlet.task((name, k, str(WORK / "raw"), 2.0, [round(q * f) for q in (80.0, 70.0, 60.0, 50.0)], str(WORK / "patches")))
    if st[2] not in ("ok", "skipped"):
        return name, k, (WORK / "raw" / name / f"loop{k:03d}" / "error.txt").read_text()[-900:], None
    loop = f"loop{k:03d}"; run_struct.job((name, str(WORK / "patches" / name / f"{loop}.npz"), str(WORK / "struct"), 1)); frontend.job((str(WORK / "raw"), str(WORK / "struct"), str(WORK / "fused"), name, loop)); d = WORK / "fused" / name / loop; base = load(d / "frames.csv")
    z = {q: v for q, v in np.load(WORK / "patches" / name / f"{loop}.npz").items() if q != "data"}; s = sites.GauntletSite(name); lp = Loop(LoopParams(**json.loads((d / "metrics.json").read_text())["loop"]["params"])); x0, y1 = s.manifest["top_left_utm"]; out = {}
    vec, cell = np.full((len(base), 2), np.nan, np.float32), np.zeros((len(base), 2), np.float32)
    for i, r in enumerate(base):                                                 # the match against a perfect one, i.e. without attitude and height error
        c, _, q = lp.state(r["t"]); g = attitude.ground(c, q, s.world_dem)[0]; cell[i] = g
        if r["v2_est_x"] is not None:
            vec[i] = np.array([r["v2_est_x"], r["v2_est_y"]]) - (z["c_est"][i][:2] + g - attitude.ground(z["c_est"][i], z["r_est"][i], s.map_dem)[0])
    for tilt, yaw in TILTS:
        rows = attitude.rederive(name, d, base, z, True, 1000 + idx, True, tilt_deg=tilt, yaw_deg=yaw)
        cols = {q: np.array([np.nan if v is None or v == "" else float(v) for v in (math.hypot(*vec[i]) if q == "match_err_m" else r[q] for i, r in enumerate(rows))], np.float32) for q in swarm.KEEP}; cols["v2_reason"] = np.array([r["v2_reason"] for r in rows])
        cols.update(match_dx=vec[:, 0], match_dy=vec[:, 1], ground_e=cell[:, 0].astype(float) + x0, ground_n=cell[:, 1].astype(float) + y1 - s.res * s.manifest["size_px"]); out[tilt] = cols
    return name, k, None, out


def fly_all(which, heights, blocks, workers):
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    if which == "final":
        f = "results/india_sets/FREEZE.json"; assert (india.ROOT / f).exists() and not subprocess.run(["git", "status", "--porcelain", "--", f], cwd=india.ROOT, capture_output=True, text=True).stdout, "finals are locked"
    india.SITES.update(SETS[which])
    for site, s in SETS[which].items():
        if site != "veraval":
            link(site)
        for block in s["blocks"]:
            for h in heights:
                p = OUT / "flights" / f"{block}_{h}.npz"
                if p.exists() or (blocks and block not in blocks):
                    continue
                jobs, sums = build(site, block, h); t1 = time.time()
                if not jobs:
                    print(f"{block}: no pair of dates without missing pixels, left out", flush=True); break
                with Pool(workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
                    R = pool.map(fly, jobs, chunksize=1)
                bad = [r for r in R if r[2]]; assert not bad, bad[0][:3]
                p.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(p, **{f"{r[0]}/{r[1]}/{tilt}/{q}": v for r in R for tilt, c in r[3].items() for q, v in c.items()})
                for sub in ("sites", "patches", "raw", "struct", "fused"):
                    for q in {j[0] for j in jobs}:
                        shutil.rmtree(WORK / sub / q, ignore_errors=True)
                print(f"{block} at {h} m: {len(R)} flights, {time.time() - t1:.0f} s, total {time.time() - t0:.0f} s", flush=True)


def score_one(a):
    path, bound = a; z = np.load(path); block, h = Path(path).stem.rsplit("_", 1); out = []
    for key in sorted({q.rsplit("/", 1)[0] for q in z.files}):
        c = {q: z[f"{key}/{q}"] for q in KEEP + ["v2_reason"]}; name, k, tilt = key.split("/"); yaw = dict(TILTS)[float(tilt)]
        rows = [{q: (str(v[i]) if q == "v2_reason" else None if np.isnan(v[i]) else float(v[i])) for q, v in c.items()} for i in range(len(c["t"]))]
        eg.map_info = lambda site: dict(map_bias_bound_m=bound, status="certified"); O = tilt_spec.system(float(tilt), yaw).navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, eg.map_info(name)); e = np.array([math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"]) for o, r in zip(O, rows)]); pl = np.array([o["pl"] for o in O]); ok = np.array([stage1(r, frontend.V2)[0] for r in rows])
        v = np.stack([c["match_dx"], c["match_dy"]], 1)[ok].astype(float); m = np.median(v, 0) if len(v) else np.zeros(2); wrong = (np.hypot(*v.T) > 10) & (np.hypot(*(v - m).T) >= 8)
        out.append(dict(block=block, h=int(h), tilt=float(tilt), name=name, k=int(k), n=len(rows), ok=int(ok.sum()), wrong=int(wrong.sum()), a15=int((pl < 15).sum()), a10=int((pl < 10).sum()), hmi=int(((pl < 15) & (e > 15)).sum()), hmi10=int(((pl < 10) & (e > 10)).sum()), mi=int((e > pl).sum()), err=e[pl < 15].round(2).tolist(), match=np.hypot(*v.T).round(2).tolist(), agl=float(np.nanmedian(c["agl_m"])) if "agl_m" in c else None))
    return out


def score(which, bound, workers):
    F = sorted(str(p) for p in (OUT / "flights").glob("*.npz") if p.stem.rsplit("_", 1)[0] in {b for s in SETS[which].values() for b in s["blocks"]})
    with Pool(workers) as pool:
        R = [r for q in pool.map(score_one, [(f, bound) for f in F], chunksize=1) for r in q]
    print(f"# Height above the ground, {which} blocks, {nav_system.NAME.split('+')[0]} filter of round 12, map bound {bound:g} m\n")
    for tilt, yaw in TILTS:
        print(f"## Tilt error {tilt} deg, heading {yaw} deg\n\n| Block | Height | Flights | Matches accepted | Match error, median / 95 % | At a wrong place | Trusted (15 m) | under 10 m | Hazardous 15 m | 10 m | Misleading | Error while trusted, median / 95 % / largest |\n|" + "---|" * 12)
        for b in list(dict.fromkeys(r["block"] for r in R)) + ["all"]:
            for h in sorted({r["h"] for r in R}):
                q = [r for r in R if r["tilt"] == tilt and r["h"] == h and b in (r["block"], "all")]
                if q:
                    S = lambda k: sum(r[k] for r in q); n = S("n"); e = np.concatenate([r["err"] for r in q] + [[]]); m = np.concatenate([r["match"] for r in q] + [[]]); print(f"| {b} | {h} m | {len(q)} | {100 * S('ok') / n:.0f} % | " + (f"{np.median(m):.1f} / {np.percentile(m, 95):.1f} m" if len(m) else "-") + f" | {S('wrong')} of {S('ok'):,} | {100 * S('a15') / n:.1f} % | {100 * S('a10') / n:.1f} % | {S('hmi')} | {S('hmi10')} | {S('mi')} | " + (f"{np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m |" if len(e) else "- |"))
        print()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly", "score")); ap.add_argument("--set", choices=("dev", "final"), default="dev"); ap.add_argument("--heights", type=int, nargs="+", default=list(SCALE)); ap.add_argument("--blocks", nargs="+"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--bound", type=float, default=4.0); a = ap.parse_args()
    fly_all(a.set, a.heights, a.blocks, a.workers) if a.what == "fly" else score(a.set, a.bound, a.workers)
