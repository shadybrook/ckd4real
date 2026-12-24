"""Matching on Indian ground: the simulator's flights over Satellogic EarthView photos (1 m, CC BY 4.0) instead of US NAIP.

Rules, split and pass marks: results/india/PASS_MARKS.md. Only the ground is new: camera, matchers, front end, filter and scorer functions are the
simulator's own (swarm.finish_flight, gauntlet.task). Final blocks are refused until results/india/FREEZE.json is committed and the code is unchanged.
"Contains Satellogic EarthView data, CC BY 4.0." Height: Copernicus GLO-30.

Usage: python india.py fly --site veraval --height 100 [--workers 4] [--limit N]      python india.py score --site veraval --height 100 [--bounds 4 6 8]
       python india.py freeze --height H --bound B
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import swarm                                                                    # first: one OpenCV thread, work folders
import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
import fetch_sites as fs
import frontend
import gauntlet
import nav_system
import run_s0
import sites
from evaluate_v2 import load
from gates import stage1
from trajectory import Loop, LoopParams

HERE, ROOT, WORK = swarm.HERE, swarm.ROOT, swarm.WORK
OUT, TILES = ROOT / "results" / "india", Path("/home/user/india/tiles")
S3 = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/tif/zone={z}/region={e}_{n}/date={d}/{s}_{z}_{e}_{n}_TOA.tif"
DEM = "https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
BLOCK_M, N, MAX_EMPTY = 1536, 384, 100
SITES = {
    "veraval": dict(zone="42N", split="dev", blocks={"VER-1": (642370, 2319135), "VER-2": (645442, 2322207), "VER-3": (645442, 2331423), "VER-4": (643906, 2322207)},
                    dates={"1023": "20221023_084508_SN30", "1101": "20221101_100318_SN22", "1124": "20221124_054933_SN18"},
                    pairs=[("1023", "1101"), ("1023", "1124"), ("1101", "1124")]),                                                        # (map, camera)
    "porbandar": dict(zone="42N", split="final", blocks={"POR-1": (560120, 2397849), "POR-2": (561656, 2403993), "POR-3": (563192, 2405529),
                                                         "POR-4": (563192, 2399385), "POR-5": (563192, 2400921), "POR-6": (563192, 2396313)},
                      dates={"1011": "20221011_100259_SN22", "1112": "20221112_055042_SN18", "1220": "20221220_100408_SN22", "1227": "20221227_054817_SN11"},
                      pairs=[("1011", "1112"), ("1011", "1220"), ("1011", "1227")]),
    "visakhapatnam": dict(zone="44N", split="final", blocks={"VIS-1": (741444, 1962000), "VIS-2": (739908, 1965072), "VIS-3": (742980, 1966608),
                                                             "VIS-4": (744516, 1975824), "VIS-5": (741444, 1966608), "VIS-6": (739908, 1968144)},
                          dates={"1116": "20221116_052352_SN27", "1205": "20221205_085842_SN22", "1220": "20221220_044251_SN16"},
                          pairs=[("1116", "1205"), ("1116", "1220"), ("1205", "1220")]),
}
BAD_MAP = {("porbandar", "1227")}                                               # known beforehand, reported separately
CODE = ["india.py", "swarm.py", "gauntlet.py", "run_s0.py", "batch_s0.py", "render.py", "navfix.py", "matcher_v2.py", "matcher_struct.py", "run_struct.py", "frontend.py",
        "gates.py", "attitude.py", "relevel.py", "estimator.py", "nav_system.py", "evaluate_gauntlet.py", "sites.py", "trajectory.py", "frames.py", "world.py"]


def code_sums():
    return {f: eg.sha_file(HERE / f) for f in CODE}


def may_open(site, height):
    if SITES[site]["split"] == "dev":
        return
    p = OUT / "FREEZE.json"
    if not p.exists() or subprocess.run(["git", "ls-files", "--error-unmatch", str(p)], cwd=ROOT, capture_output=True).returncode or subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(p)], cwd=ROOT).returncode:
        sys.exit("final site: FREEZE.json is not committed")
    f = json.loads(p.read_text())
    if f["code"] != code_sums() or f["height_m"] != height:
        sys.exit("final site: code or height differ from FREEZE.json")


def fetch(url, path):
    if not path.exists():
        for i in range(4):
            try:
                b = urllib.request.urlopen(url, timeout=120).read(); break
            except Exception:
                if i == 3:
                    raise
                time.sleep(3 * (i + 1))
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b)
    return path


def tile_keys(site, block):
    """A region's name is the upper left corner of its tile (GeoTIFF tie point), so the block reaches from N - 384 to N + 1152."""
    e, n = SITES[site]["blocks"][block]
    return [(e + N * j, n + N * i, 3 - i, j) for i in range(4) for j in range(4)]      # east, north (upper edge), row and column in the block, north up


def block_images(site, block):
    """Grey pictures of the whole block per date (0..255, north up), one linear stretch per date over all 16 tiles, and the files' checksums."""
    s, out, sums, empty, drop = SITES[site], {}, {}, {}, set()
    jobs = [(d, st, e, n, r, c) for d, st in s["dates"].items() for e, n, r, c in tile_keys(site, block)]
    url = lambda st, e, n: S3.format(z=s["zone"], e=e, n=n, d=f"{st[:4]}-{st[4:6]}-{st[6:8]}", s=st)
    with cf.ThreadPoolExecutor(12) as ex:
        P = list(ex.map(lambda q: fetch(url(*q[1:4]), TILES / site / f"{q[1]}_{q[2]}_{q[3]}.tif"), jobs))
    for (d, _, e, n, r, c), p in zip(jobs, P):
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED); assert im is not None and im.shape == (N, N, 4) and im.dtype == np.uint16, p
        hole = (im[..., :3] == 0).any(-1)                                       # no data; the rule is entry 4 of PASS_MARKS.md
        if hole.any():
            empty[p.name] = int(hole.sum()); drop |= {d} if empty[p.name] > MAX_EMPTY else set()
            im = np.dstack([cv2.inpaint(im[..., b].copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) for b in range(3)])
        out.setdefault(d, np.zeros((BLOCK_M, BLOCK_M), np.float32))[r * N:(r + 1) * N, c * N:(c + 1) * N] = im[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32)
        sums[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    if empty:
        sums["empty pixels"] = empty; sums["dates left out"] = sorted(drop); print(f"{block}: empty pixels {empty}, dates left out {sorted(drop)}", flush=True)
    out = {d: g for d, g in out.items() if d not in drop}
    for d, g in out.items():
        lo, hi = np.percentile(g, [0.5, 99.5]); out[d] = np.clip((g - lo) / (hi - lo), 0, 1) * 255
    return out, sums


def ground_height(zone, e0, n1, res, n):
    """Copernicus GLO-30 on the window's grid (north up). lon, lat over the window from a cubic fit to the forward projection."""
    z0 = int(zone[:2]); lon0 = -183 + 6 * z0; ec, nc = e0 + res * n / 2, n1 - res * n / 2; la = nc / 0.9996 / 110574.0; lo = lon0 + (ec - 5e5) / (111320 * math.cos(math.radians(la)))
    for _ in range(6):
        _, e, m = fs.utm_from_lonlat(lo, la); lo += (ec - e) / (111320 * math.cos(math.radians(la))); la += (nc - m) / 110574.0
    G = [(lo + a * 0.012, la + b * 0.012) for a in np.linspace(-1, 1, 7) for b in np.linspace(-1, 1, 7)]; F = np.array([fs.utm_from_lonlat(*g)[1:] for g in G]) - [ec, nc]
    poly = lambda x, y: np.stack([(x / 1e3) ** i * (y / 1e3) ** j for i in range(4) for j in range(4 - i)], -1)
    C, *_ = np.linalg.lstsq(poly(*F.T), np.array(G) - [lo, la], rcond=None); assert np.abs(poly(*F.T) @ C - (np.array(G) - [lo, la])).max() < 1e-7       # 1 cm
    c = (np.arange(n) + 0.5) * res; X, Y = np.meshgrid(e0 + c - ec, n1 - c - nc); q = poly(X.ravel(), Y.ravel()) @ C; LO, LA = (q[:, 0] + lo).reshape(n, n), (q[:, 1] + la).reshape(n, n)
    out = np.full((n, n), np.nan, np.float32)
    for a in {math.floor(LA.min()), math.floor(LA.max())}:
        for o in {math.floor(LO.min()), math.floor(LO.max())}:
            name = f"Copernicus_DSM_COG_10_N{a:02d}_00_E{o:03d}_00_DEM"; p = fetch(DEM.format(name), TILES / "dem" / f"{name}.tif")
            d = cv2.imread(str(p), cv2.IMREAD_UNCHANGED); assert d.shape == (3600, 3600) and d.dtype == np.float32
            m = (np.floor(LA) == a) & (np.floor(LO) == o); u, v = (LO - o) * 3600, (a + 1 - LA) * 3600                  # first pixel's centre on the tile's corner
            out[m] = cv2.remap(d, u.astype(np.float32), v.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[m]
    assert np.isfinite(out).all(); return out


def windows(height):
    return [(0, 0), (536, 0), (0, 536), (536, 536)] if height == 100 else [(0, 0)]                      # metres from the block's upper left corner


def build(site, block, height):
    """One folder per window and pair of dates, as the simulator reads them. Returns the flights: (name, k, height)."""
    im, sums = block_images(site, block); s = SITES[site]; e0, n0 = s["blocks"][block]; n1 = n0 + 3 * N; res, n = (0.6, 1666) if height == 100 else (1.0, BLOCK_M); jobs = []
    bi = sum(len(SITES[q]["blocks"]) for q in list(SITES)[:list(SITES).index(site)]) + list(s["blocks"]).index(block)
    for wi, (ox, oy) in enumerate(windows(height)):
        dem = ground_height(s["zone"], e0 + ox, n1 - oy, res, n); c = ((np.arange(n) + 0.5) * res - 0.5).astype(np.float32); U, V = np.meshgrid(c + ox, c + oy)
        cut = {d: np.clip(np.round(cv2.remap(g, U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)), 0, 255).astype(np.uint8) for d, g in im.items()}
        for pi, (mp, cam) in enumerate(s["pairs"]):
            if mp not in cut or cam not in cut:
                continue
            name = f"{block}_{mp}_{cam}_{height}{'abcd'[wi]}"; d = WORK / "sites" / name; d.mkdir(parents=True, exist_ok=True)
            for role, q in (("world", cam), ("map", mp)):
                cv2.imwrite(str(d / f"{role}.png"), np.dstack([cut[q]] * 3 + [np.full((n, n), 255, np.uint8)]))
            np.save(d / "dem_m.npy", dem)
            man = dict(name=name, terrain="india", split=s["split"], res_m=res, size_px=n, top_left_utm=[e0 + ox, n1 - oy], epsg=32600 + int(s["zone"][:2]),
                       files=dict(world=dict(item=s["dates"][cam]), map=dict(item=s["dates"][mp])), dem_range_m=[float(dem.min()), float(dem.max())])
            (d / "manifest.json").write_text(json.dumps(man)); (d / "certificate.json").write_text(json.dumps(dict(status="certified", map_bias_bound_m=4.0, pairs=[], method=dict(tile_px=416, grid=4 if height == 100 else 3))))
            jobs += [(name, 200000 + 1000 * bi + 100 * pi + 10 * wi + j + (5 if height != 100 else 0), height, 5000 + bi) for j in range((1 if height == 100 else 4) * (2 if s["split"] == "final" else 1))]
    return jobs, sums


def fly(a):
    """One flight: the simulator's own steps at the chosen height, then each match's error vector against a perfect match."""
    name, k, height, idx = a; f = height / 100.0
    run_s0.AGL_OVER_HIGHEST_M = float(height)
    if height != 100:
        g = BLOCK_M / 1024.0
        gauntlet.random_loop_params = lambda rng, alt: (lambda p: replace(p, center=tuple(BLOCK_M / 2 + g * (c - 500) for c in p.center), terms_x=[(q * g, i, h) for q, i, h in p.terms_x], terms_y=[(q * g, i, h) for q, i, h in p.terms_y]))(run_random(rng, alt))
    st = gauntlet.task((name, k, str(WORK / "raw"), 2.0, [round(q * f) for q in (80.0, 70.0, 60.0, 50.0)], str(WORK / "patches")))
    if st[2] not in ("ok", "skipped"):
        return name, k, (WORK / "raw" / name / f"loop{k:03d}" / "error.txt").read_text()[-900:], None
    out, cols = swarm.finish_flight((name, idx, k))
    d = WORK / "fused" / name / f"loop{k:03d}"; rows = load(d / "frames.csv"); z = np.load(WORK / "patches" / name / f"loop{k:03d}.npz"); s = sites.GauntletSite(name); lp = Loop(LoopParams(**json.loads((d / "metrics.json").read_text())["loop"]["params"]))
    vec, cell, ce, re_ = np.full((len(rows), 2), np.nan, np.float32), np.zeros((len(rows), 2), np.float32), z["c_est"], z["r_est"]
    for i, r in enumerate(rows):
        c, _, q = lp.state(r["t"]); g = attitude.ground(c, q, s.world_dem)[0]; cell[i] = g
        if r["v2_est_x"] is not None:
            vec[i] = np.array([r["v2_est_x"], r["v2_est_y"]]) - (ce[i][:2] + g - attitude.ground(ce[i], re_[i], s.map_dem)[0])
    assert np.nanmax(np.abs(np.hypot(*vec.T) - cols["match_err_m"])) < 0.01
    x0, y1 = s.manifest["top_left_utm"]; cols.update(match_dx=vec[:, 0], match_dy=vec[:, 1], ground_e=cell[:, 0].astype(float) + x0, ground_n=cell[:, 1].astype(float) + y1 - s.res * s.manifest["size_px"])
    return name, k, None, cols


run_random = gauntlet.random_loop_params


def fly_all(site, height, workers, limit):
    may_open(site, height); out = OUT / "flights" / f"{site}_{height}"; out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    if SITES[site]["split"] == "final" and list(out.glob("*.npz")) and not (out / "UNFINISHED").exists():
        sys.exit("final site: already flown once")
    (out / "UNFINISHED").touch()
    for block in list(SITES[site]["blocks"])[:limit]:
        if (out / f"{block}.npz").exists():
            continue
        jobs, sums = build(site, block, height); t1 = time.time()
        with Pool(workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            R = pool.map(fly, jobs, chunksize=1)
        bad = [r for r in R if r[2]]; assert not bad, bad[0][:3]
        np.savez_compressed(out / f"{block}.npz", **{f"{r[0]}/{r[1]}/{q}": v for r in R for q, v in r[3].items()}); (out / f"{block}.json").write_text(json.dumps(sums, indent=0))
        for sub in ("sites", "patches", "raw", "struct", "fused"):
            for q in {j[0] for j in jobs}:
                shutil.rmtree(WORK / sub / q, ignore_errors=True)
        print(f"{block}: {len(R)} flights, files {t1 - t0:.0f} s, total {time.time() - t0:.0f} s", flush=True)
    if not limit:
        (out / "UNFINISHED").unlink()


def flights(site, height):
    for p in sorted((OUT / "flights" / f"{site}_{height}").glob("*.npz")):
        z = np.load(p)
        for key in sorted({q.rsplit("/", 1)[0] for q in z.files}):
            c = {q: z[f"{key}/{q}"] for q in swarm.KEEP + ["v2_reason", "match_dx", "match_dy", "ground_e", "ground_n"]}; name, k = key.split("/")
            yield name, int(k), [{q: (str(v[i]) if q == "v2_reason" else None if np.isnan(v[i]) else float(v[i])) for q, v in c.items()} for i in range(len(c["t"]))]


def score_one(a):
    name, k, rows, bounds, attacks = a; res = {}
    for b in bounds:
        eg.map_info = lambda site: dict(map_bias_bound_m=b, status="certified"); s = eg.score_loop(nav_system, rows, name); rng = np.random.default_rng([eg.INJ_SEED, k])
        s["injected"] = {q: eg.score_loop(nav_system, eg.inject(rows, sp, rng), name)["hmi"] for q, sp in eg.INJECT.items()} if attacks else {}
        res[b] = s
    ok = np.array([stage1(f, frontend.V2)[0] for f in rows]); v = np.array([[np.nan if f[q] is None else f[q] for q in ("match_dx", "match_dy", "ground_e", "ground_n")] for f in rows], float)
    return name, res, v[ok], len(rows)


def upper95(x, n):
    """Exact (Clopper-Pearson) one-sided 95 % upper limit, by bisection."""
    if n == 0:
        return 1.0
    cdf = lambda p: sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p)) for i in range(x + 1)); lo, hi = 1e-9, 1 - 1e-9
    for _ in range(60):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if cdf(mid) > 0.05 else (lo, mid)
    return hi


def table(R, bounds, key, title):
    print(f"\n| {title} | Flights | " + " | ".join(f"Available, {b:g} m" for b in bounds) + " | " + " | ".join(f"Hazardous / misleading, {b:g} m" for b in bounds) + " | Fixes | Over 10 m off (US 0.99 %) | Truly wrong place (US 0.19 %) | Places (wrong) | 95 % limit | Shift between the photos, median (m) |\n|" + "---|" * (8 + 2 * len(bounds)))
    for g in list(dict.fromkeys(key(r[0]) for r in R)) + ["all"]:
        q = [r for r in R if g == "all" or key(r[0]) == g]; n = sum(r[3] for r in q); fx = sum(len(r[2]) for r in q); off = own = 0; cells, sh = {}, []
        for r in q:
            e = np.hypot(*r[2][:, :2].T); off += int((e > 10).sum()); m = np.median(r[2][:, :2], 0) if len(e) else np.zeros(2); wrong = (e > 10) & (np.hypot(*(r[2][:, :2] - m).T) >= 8); own += int(wrong.sum()); sh += [math.hypot(*m)] if len(e) >= 20 else []
            for x, w in zip(r[2], wrong):
                c = (r[0].split("_")[0], *r[0].split("_")[1:3], int(x[2] // 80), int(x[3] // 80)); cells[c] = cells.get(c, False) or bool(w)
        print(f"| {g} | {len(q)} | " + " | ".join(f"{100 * sum(r[1][b]['available'] for r in q) / n:.1f} %" for b in bounds) + " | " + " | ".join(f"{sum(r[1][b]['hmi'] for r in q)} / {sum(r[1][b]['mi'] for r in q)}" for b in bounds)
              + f" | {fx} ({100 * fx / n:.0f} %) | {off} ({100 * off / max(fx, 1):.2f} %) | {own} ({100 * own / max(fx, 1):.2f} %) | {len(cells)} ({sum(cells.values())}) | {100 * upper95(sum(cells.values()), len(cells)):.2f} % | {np.median(sh) if sh else math.nan:.1f}, largest {max(sh, default=math.nan):.1f} |")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["fly", "score", "freeze"]); ap.add_argument("--site", choices=list(SITES)); ap.add_argument("--height", type=int, choices=[100, 167], required=True)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--limit", type=int); ap.add_argument("--bounds", type=float, nargs="+", default=[4.0, 6.0, 8.0]); ap.add_argument("--bound", type=float); ap.add_argument("--attacks", action="store_true"); a = ap.parse_args()
    if a.what == "fly":
        return fly_all(a.site, a.height, a.workers, a.limit)
    if a.what == "freeze":
        (OUT / "FREEZE.json").write_text(json.dumps(dict(height_m=a.height, map_bound_m=a.bound, system=nav_system.NAME, made_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), code=code_sums()), indent=1)); return
    labels = json.loads((OUT / "labels.json").read_text()); fz = json.loads((OUT / "FREEZE.json").read_text()) if (OUT / "FREEZE.json").exists() else None
    if SITES[a.site]["split"] == "final" and (set(SITES[a.site]["blocks"]) - set(labels) or not fz):
        sys.exit("final site: freeze first, and label every block in labels.json from the map photo alone")
    with Pool(a.workers) as pool:
        R = pool.map(score_one, [(*f, a.bounds, a.attacks) for f in flights(a.site, a.height)], chunksize=1)
    bad = [r for r in R if (a.site, r[0].split("_")[2]) in BAD_MAP]; good = [r for r in R if r not in bad] if not bad else [r for r in R if (a.site, r[0].split("_")[2]) not in BAD_MAP]
    print(f"# {a.site}, {a.height} m, {nav_system.NAME}\n")
    if SITES[a.site]["split"] == "final":
        print(f"**Frozen map bound: {fz['map_bound_m']:g} m. This column is the result; the others are for information.**")
    table(good, a.bounds, lambda n: n.split("_")[0], "Block"); table(good, a.bounds, lambda n: " -> ".join(n.split("_")[1:3]), "Map -> camera"); table(good, a.bounds, lambda n: labels[n.split("_")[0]], "Ground")
    if bad:
        print("\nKnown bad map (not in the tables above):"); table(bad, a.bounds, lambda n: " -> ".join(n.split("_")[1:3]), "Map -> camera")
    if a.attacks:
        for t, q in (("normal", good), ("bad map", bad)):
            for b in a.bounds if q else []:
                print(f"Injected attacks, hazardous outputs, {t}, {b:g} m: " + ", ".join(f"{k} {sum(r[1][b]['injected'][k] for r in q)}" for k in eg.INJECT))


if __name__ == "__main__":
    main()
