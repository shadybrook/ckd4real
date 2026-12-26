"""Phayeng, the one unseen proof: real drone photos of two dates. Rules and marks: results/india/PHAYENG_MARKS.md, written before any file of the site was here.

Map: the older drone map shrunk to 0.6 m. Camera view: drawn from the newer one at 0.15 m. Flight, odometry, compass and height sensor are simulated; no flight in India.
  frozen   the code frozen for iDEX (commit 76eaa82, unpacked from git, checksums as in results/india/FREEZE.json) with ONE repair: valley.py, rays below the highest summit of the map
  today    the software in use now (px4/chain.py with the second way) in ordinary day weather, india_real.py; without a mark
Usage: python phayeng.py unpack | rehearse DIR | cut OLD.tif NEW.tif NAME | fly frozen|today NAME [--workers 4] | score NAME"""
import argparse
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tarfile
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT, HOME = HERE.parents[1], Path("/home/user/india/phayeng"); OLD_CODE = HOME / "frozen" / "gnss-denied"; COMMIT, FINE_M, MAP_M, KEEP_OFF_M, EMPTY, FLIGHTS = "76eaa82", 0.15, 0.6, 120.0, 0.005, 24; ROOM_M, NEAR_M, TILT_DEG, SLOWER = 40.0, 100.0, 35.3, 0.8
WHICH = os.environ.get("PHAYENG_CODE", "today"); BASE = OLD_CODE if WHICH == "frozen" else ROOT; sys.path[:0] = [str(BASE / "sim" / "s0"), str(BASE / "data"), str(BASE / "px4")]
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(2 ** 32))


def unpack():
    if not OLD_CODE.exists():
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip(); b = subprocess.run(["git", "archive", COMMIT, "gnss-denied/sim", "gnss-denied/px4", "gnss-denied/data", "gnss-denied/results/india/FREEZE.json"], cwd=top, capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(b)).extractall(HOME / "frozen", filter="data"); (OLD_CODE / "data" / "swarm_work").mkdir(parents=True, exist_ok=True)
    f = json.loads((ROOT / "results" / "india" / "FREEZE.json").read_text())["code"]; bad = [k for k, v in f.items() if hashlib.sha256((OLD_CODE / "sim" / "s0" / k).read_bytes()).hexdigest() != v]; assert not bad, bad
    print(f"frozen code {COMMIT}: {len(f)} files, checksums as in FREEZE.json")


class Photo:
    """A north-up GeoTIFF in degrees, Web Mercator or UTM: grey and mask, shrunk to about `res` metres, and where a UTM point lies in it."""

    def __init__(self, path, zone, res):
        import cv2
        import numpy as np
        import tiled_tiff
        T = tiled_tiff.Tiff(path); big = T.about(0)["tw"] is not None
        (sx, sy, _), (i, j, _, x, y, _) = T.tag(0, 33550)[:3], T.tag(0, 33922)[:6]; keys = T.tag(0, 34735); k = {keys[q]: keys[q + 3] for q in range(4, len(keys), 4) if keys[q + 1] == 0}; assert T.tag(0, 34264) is None, "rotated grid"
        self.crs = k.get(3072) or k.get(2048); self.zone, half = zone, 0.5 if k.get(1025) == 2 else 0.0; self.left, self.top, self.sx, self.sy = x - (i + half) * sx, y + (j + half) * sy, sx, sy; assert self.crs in (4326, 3857, 32600 + zone), self.crs
        w, h = T.about(0)["w"], T.about(0)["h"]; c = self.inverse(*self.forward(np.array([w / 2.0]), np.array([h / 2.0]))); lat = float(c[1][0]); self.metre = {4326: 111320 * math.cos(math.radians(lat)), 3857: math.cos(math.radians(lat))}.get(self.crs, 1.0) * sx; self.shape = (h, w)
        if big:                                                                  # a photo too large to hold: the smaller version inside the file that is still finer than asked for
            A = [T.about(q) for q in range(len(T.pages))]; page = max((q for q, a in enumerate(A) if a["kind"] in (0, 1) and self.metre * round(w / a["w"]) <= res), key=lambda q: -A[q]["w"]); less = round(w / A[page]["w"]); veil = next(q for q, a in enumerate(A) if a["kind"] in (4, 5) and a["w"] == A[page]["w"])
            g, mask = T.grey(page)[0], T.grey(veil)[0]; f = max(1.0, res / (self.metre * less)); hh, ww = g.shape; size = (max(1, round(ww / f)), max(1, round(hh / f))); self.grey, self.mask = cv2.resize(g, size, interpolation=cv2.INTER_AREA), cv2.resize(mask, size, interpolation=cv2.INTER_AREA); self.fx, self.fy = size[0] / ww / less, size[1] / hh / less; return
        im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED); assert im is not None and im.dtype == np.uint8 and im.ndim == 3, path; mask = im[..., 3] > 0 if im.shape[2] == 4 else im.max(-1) > 0; mask = np.where(mask, 255, 0).astype(np.uint8); f = max(1.0, res / self.metre); size = (max(1, round(w / f)), max(1, round(h / f)))
        g = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2GRAY); del im; self.grey, self.mask = cv2.resize(g, size, interpolation=cv2.INTER_AREA), cv2.resize(mask, size, interpolation=cv2.INTER_AREA); self.fx, self.fy = size[0] / w, size[1] / h

    def forward(self, u, v):                                                     # pixel -> the file's own units
        return self.left + u * self.sx, self.top - v * self.sy

    def inverse(self, x, y):                                                     # the file's own units -> degrees
        import fetch_sites as fs
        import numpy as np
        if self.crs == 4326:
            return x, y
        if self.crs == 3857:
            return np.degrees(x / 6378137.0), np.degrees(2 * np.arctan(np.exp(y / 6378137.0)) - math.pi / 2)
        lon0 = -183 + 6 * self.zone; la = y / 0.9996 / 110574.0; lo = lon0 + (x - 5e5) / (111320 * np.cos(np.radians(la)))
        for _ in range(6):
            q = np.array([fs.utm_from_lonlat(a, b)[1:] for a, b in zip(np.ravel(lo), np.ravel(la))]); lo = lo + (x - q[:, 0].reshape(np.shape(lo))) / (111320 * np.cos(np.radians(la))); la = la + (y - q[:, 1].reshape(np.shape(la))) / 110574.0
        return lo, la

    def box(self):                                                               # west, south, east, north in UTM
        import fetch_sites as fs
        import numpy as np
        h, w = self.shape; lo, la = self.inverse(*self.forward(np.array([0.0, w, w, 0.0]), np.array([0.0, 0.0, h, h]))); q = np.array([fs.utm_from_lonlat(a, b)[1:] for a, b in zip(lo, la)]); return q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()

    def on(self, e0, n1, res, n):
        """Grey and mask on a north-up UTM grid of n x n pixels whose upper left corner is (e0, n1)."""
        import cv2
        import fetch_sites as fs
        import numpy as np
        S = np.linspace(0, n * res, 9); E, N = np.meshgrid(e0 + S, n1 - S)
        if self.crs == 32600 + self.zone:
            X, Y = E, N
        else:
            lo, la = Photo.inverse(type("Q", (), dict(crs=0, zone=self.zone))(), E.ravel(), N.ravel()); assert max(math.hypot(*(np.array(fs.utm_from_lonlat(a, b)[1:]) - (x, y))) for a, b, x, y in zip(lo, la, E.ravel(), N.ravel())) < 0.01
            X, Y = (lo, la) if self.crs == 4326 else (np.radians(lo) * 6378137.0, 6378137.0 * np.log(np.tan(math.pi / 4 + np.radians(la) / 2)))
        U, V = (np.ravel(X) - self.left) / self.sx * self.fx - 0.5, (self.top - np.ravel(Y)) / self.sy * self.fy - 0.5; a, b = ((E.ravel() - e0) / (n * res) * 2 - 1), ((n1 - N.ravel()) / (n * res) * 2 - 1); poly = lambda p, q: np.stack([p ** i * q ** j for i in range(4) for j in range(4 - i)], -1)
        C = np.linalg.lstsq(poly(a, b), np.stack([U, V], 1), rcond=None)[0]; assert np.abs(poly(a, b) @ C - np.stack([U, V], 1)).max() < 0.05; c = (np.arange(n) + 0.5) / n * 2 - 1; out = np.zeros((2, n, n), np.float32)
        for r in range(0, n, 512):
            p, q = np.meshgrid(c, c[r:r + 512]); m = (poly(p.ravel(), q.ravel()) @ C).astype(np.float32).reshape(*p.shape, 2)
            for i, im in enumerate((self.grey, self.mask)):
                out[i, r:r + 512] = cv2.remap(im, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        return out[0], out[1] > 250


def cut(old, new, name):
    """The largest north-up square that both dates cover, and the site's folder as the simulator reads it. Prints the square; shows no picture."""
    import cv2
    import numpy as np
    import india
    zone = 46 if "phayeng" in name else 42; A, B = Photo(old, zone, MAP_M / 2), Photo(new, zone, FINE_M); a, b = A.box(), B.box(); w, s, e, n = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]); print("in common, m:", round(e - w), "x", round(n - s), "| pixels %.3f / %.3f m" % (A.metre, B.metre), "| CRS", A.crs, B.crs)
    m = int(max(e - w, n - s) / 2) + 1; both = (A.on(w, n, 2.0, m)[1] & B.on(w, n, 2.0, m)[1]).astype(np.float64); T = np.pad(both.cumsum(0).cumsum(1), ((1, 0), (1, 0))); best = None
    for side in range(1000, 480, -20):
        k = side // 2
        if k <= m:
            q = (T[k:, k:] - T[:-k, k:] - T[k:, :-k] + T[:-k, :-k]) / k ** 2; i = np.unravel_index(q.argmax(), q.shape)
            if q[i] >= 1 - EMPTY:
                best = (side, w + 2.0 * i[1], n - 2.0 * i[0], 1 - q[i]); break
    print("covered by both, km2: %.2f" % (both.sum() * 4 / 1e6))
    if not best:
        sys.exit("no square of 500 m that both dates cover: not flown, the owner is asked")
    side, e0, n1, empty = best; nm = round(side / MAP_M); side = nm * MAP_M; off = (MAP_M - FINE_M) / 2; assert abs(MAP_M / 4 - FINE_M) < 1e-9; out = {}
    # a layer's origin is the middle of its first pixel, so the fine picture starts `off` further in: its pixel 4 i lies exactly on pixel i of the map
    for role, P, e, n, res, k in (("map", A, e0, n1, MAP_M, nm), ("world", B, e0 + off, n1 - off, FINE_M, 4 * (nm - 1) + 1)):
        g, ok = P.on(e, n, res, k); lo, hi = np.percentile(g[ok], [0.5, 99.5]); g = np.clip((g - lo) / (hi - lo), 0, 1) * 255; g = np.round(g).astype(np.uint8); out[role] = cv2.inpaint(g, (~ok).astype(np.uint8), 3, cv2.INPAINT_NS) if (~ok).any() else g
    d = HOME / "sites" / name; d.mkdir(parents=True, exist_ok=True); dem = india.ground_height(f"{zone}N", e0, n1, MAP_M, nm); full = lambda g: np.dstack([g] * 3 + [np.full(g.shape, 255, np.uint8)]); small = cv2.GaussianBlur(out["world"], (0, 0), 1.7)[::4, ::4]; assert small.shape == (nm, nm)
    cv2.imwrite(str(d / "map.png"), full(out["map"])); cv2.imwrite(str(d / "world.png"), full(small)); np.save(d / "fine.npy", out["world"]); np.save(d / "dem_m.npy", dem)
    (d / "manifest.json").write_text(json.dumps(dict(name=name, terrain="india", split="final", res_m=MAP_M, size_px=nm, top_left_utm=[e0, n1], epsg=32600 + zone, files=dict(world=dict(item=Path(new).name), map=dict(item=Path(old).name)), dem_range_m=[float(dem.min()), float(dem.max())]))); (d / "certificate.json").write_text(json.dumps(dict(status="certified", map_bias_bound_m=4.0, pairs=[], method=dict(tile_px=416, grid=max(1, int(nm // 416))))))
    print(f"square {side:.0f} m, empty {100 * empty:.2f} %, ground {dem.min():.0f} to {dem.max():.0f} m, upper left corner {e0:.0f} / {n1:.0f}")


def outline(both, old, new):
    """The strip's own frame from the coverage alone (2 m cells, row 0 = north): its axis, and at every station along it the middle and half width of the ground that lies KEEP_OFF_M inside both photos."""
    import cv2
    import numpy as np
    d = cv2.distanceTransform(np.pad(both.astype(np.uint8), 1), cv2.DIST_L2, 5)[1:-1, 1:-1] * 2.0; n, lab, st, _ = cv2.connectedComponentsWithStats((d >= KEEP_OFF_M).astype(np.uint8)); assert n > 1, "no ground far enough inside"
    q = np.argwhere(lab == 1 + st[1:, 4].argmax()); h = both.shape[0]; xy = np.stack([(q[:, 1] + 0.5) * 2, (h - q[:, 0] - 0.5) * 2], 1); mid = xy.mean(0); w, V = np.linalg.eigh(np.cov((xy - mid).T)); a = V[:, 1] * (1 if V[1, 1] > 0 else -1); b = np.array([-a[1], a[0]]); s, t = (xy - mid) @ a, (xy - mid) @ b
    S = np.arange(s.min(), s.max() + 1e-6, 10.0); lo, hi = (np.array([f(t[np.abs(s - x) <= 10]) for x in S]) for f in (np.min, np.max)); c, r = (lo + hi) / 2, (hi - lo) / 2; good = np.flatnonzero(r >= ROOM_M); assert len(good), "too narrow"; good = np.arange(good[0], good[-1] + 1)
    return dict(edge=d.astype(np.float32), mid=mid, a=a, b=b, s=S[good], c=np.convolve(np.pad(c[good], 5, "edge"), np.ones(11) / 11, "valid"), r=np.convolve(np.pad(r[good], 5, "edge"), np.ones(11) / 11, "valid"))


def strip_loop(rng, alt, z, plain):
    """The simulator's own loop laid into the strip: its x runs along the strip, its y across, both stretched to the room there. A sum of 12 waves again, so speed and tilt stay exact. None: comes too near the edge or tilts more than the simulator's own loops do (35.3 deg in 40 draws)."""
    from dataclasses import replace
    import numpy as np
    p = plain(rng, alt); n = 1024; k = 2 * math.pi * np.arange(n) / n; u, v = (sum(q * np.sin(i * k + b) for q, i, b in T) for T in (p.terms_x, p.terms_y)); u, v = u / np.abs(u).max(), v / np.abs(v).max(); s = z["s"][0] + (u + 1) / 2 * (z["s"][-1] - z["s"][0]); t = np.interp(s, z["s"], z["c"]) + v * np.interp(s, z["s"], z["r"])
    xy = z["mid"] + s[:, None] * z["a"] + t[:, None] * z["b"]; F = np.fft.rfft(xy, axis=0) / n; terms = [[(2 * float(abs(F[i, j])), i, float(np.angle(F[i, j])) + math.pi / 2) for i in range(1, 13)] for j in (0, 1)]; p = replace(p, center=(float(F[0, 0].real), float(F[0, 1].real)), terms_x=terms[0], terms_y=terms[1], mean_speed_mps=SLOWER * p.mean_speed_mps)
    from trajectory import Loop
    lp = Loop(p); T = np.linspace(0, lp.period_s, 1500); Q = [lp.state(x) for x in T]; P = np.array([q[0][:2] for q in Q]); A = np.array([math.degrees(math.acos(min(1.0, q[2][2, 2]))) for q in Q]) if Q[0][2][2, 2] > 0 else np.array([math.degrees(math.acos(min(1.0, -q[2][2, 2]))) for q in Q]); h = z["edge"].shape[0]
    d = z["edge"][np.clip((h - P[:, 1] / 2).astype(int), 0, h - 1), np.clip((P[:, 0] / 2).astype(int), 0, h - 1)].min(); return p, float(d), float(A.max()), lp.length_m


def loop_for(rng, alt, name, side, plain):
    f = HOME / "sites" / name / "strip.npz"
    if not f.exists():
        return small_loop(rng, alt, side, plain)
    import numpy as np
    z = np.load(f); p, d, tilt, _ = strip_loop(rng, alt, z, plain); assert d >= NEAR_M and tilt <= TILT_DEG, "this draw was to be left out"; return p


def draws(name):
    """The first FLIGHTS draws from 400000 on; over a strip those whose loop keeps off the edge and turns gently. Decided by the outline alone."""
    n = int(os.environ.get("TRY", FLIGHTS)); assert n == FLIGHTS or name.startswith("try"); f = HOME / "sites" / name / "strip.npz"
    if not f.exists():
        return [400000 + i for i in range(n)]
    import numpy as np; import gauntlet; z, K, out = np.load(f), [], 0
    for k in range(400000, 400400):
        _, d, tilt, _ = strip_loop(np.random.default_rng([gauntlet.BASE_SEED, k]), 0.0, z, gauntlet.random_loop_params)
        if d >= NEAR_M and tilt <= TILT_DEG:
            K.append(k)
        else:
            out += 1
        if len(K) == n:
            break
    print(f"draws {K[0]} to {K[-1]}, {out} left out by the outline"); return K


def site_of(name):
    """GauntletSite with the camera's photo at 0.15 m; outside the square the ground goes on mirrored (exposure only)."""
    import height
    import numpy as np
    import sites
    import cv2
    s = sites.GauntletSite(name); r = s.anticheat_correlation(); s.anticheat_correlation = lambda: r; s.world_tex = height.Mirror(np.flipud(np.load(HOME / "sites" / name / "fine.npy")).astype(np.float32) / 255.0, FINE_M)
    if WHICH == "today":                                                         # realism.py wants photo and heights on one grid: the same heights, read off in between
        c = np.arange(s.world_tex.data.shape[0], dtype=np.float32) * np.float32(FINE_M / MAP_M); s.world_dem = sites.Layer(cv2.remap(s.world_dem.data, *np.meshgrid(c, c), cv2.INTER_LINEAR), FINE_M)
    return s


def small_loop(rng, alt, side, plain):
    from dataclasses import replace
    p = plain(rng, alt); g = (side - 2 * KEEP_OFF_M) / 760.0; return replace(p, center=tuple(side / 2 + (c - 500) * g for c in p.center), terms_x=[(q * g, i, b) for q, i, b in p.terms_x], terms_y=[(q * g, i, b) for q, i, b in p.terms_y])


def one_frozen(a):
    name, k = a; import valley_now                                               # noqa: E401  the repair, a copy of today's sim/s0/valley.py
    import attitude, gauntlet, height, navfix, numpy as np, render, run_s0, sites, swarm  # noqa: E401
    from evaluate_v2 import load
    from trajectory import Loop, LoopParams
    if not getattr(render, "repaired", False):
        render.raycast = navfix.raycast = valley_now.wrap(render.raycast); render.repaired = True; one_frozen.plain = gauntlet.random_loop_params
    s = site_of(name); side = s.res * s.manifest["size_px"]; gauntlet._cache.clear(); gauntlet._cache[name] = s; gauntlet.random_loop_params = lambda rng, alt: height.follow_terrain(small_loop(rng, alt, side, one_frozen.plain), s.world_dem, 100.0); W = swarm.WORK
    st = gauntlet.task((name, k, str(W / "raw"), 2.0, [80.0, 70.0, 60.0, 50.0], str(W / "patches")))
    if st[2] not in ("ok", "skipped"):
        return name, k, (W / "raw" / name / f"loop{k:03d}" / "error.txt").read_text()[-900:], None
    _, cols = swarm.finish_flight((name, 9001, k)); d = W / "fused" / name / f"loop{k:03d}"; rows = load(d / "frames.csv"); z = np.load(W / "patches" / name / f"loop{k:03d}.npz"); s = sites.GauntletSite(name); lp = Loop(LoopParams(**json.loads((d / "metrics.json").read_text())["loop"]["params"]))
    vec, cell = np.full((len(rows), 2), np.nan, np.float32), np.zeros((len(rows), 2), np.float32)
    for i, r in enumerate(rows):
        c, _, q = lp.state(r["t"]); g = attitude.ground(c, q, s.world_dem)[0]; cell[i] = g
        if r["v2_est_x"] is not None:
            vec[i] = np.array([r["v2_est_x"], r["v2_est_y"]]) - (z["c_est"][i][:2] + g - attitude.ground(z["c_est"][i], z["r_est"][i], s.map_dem)[0])
    cols.update(match_dx=vec[:, 0], match_dy=vec[:, 1], ground_e=cell[:, 0], ground_n=cell[:, 1]); return name, k, None, cols


def one_today(a):
    import india, india_real as R  # noqa: E401
    if not hasattr(one_today, "plain"):
        one_today.plain = india.run_random; R.SECOND = 2
    name, k = a; s = site_of(name); side = s.res * s.manifest["size_px"]; R.GauntletSite = lambda n: s; india.run_random = lambda rng, alt: small_loop(rng, alt, side, one_today.plain); return R.fly((name, k, "day", 9001, None))


def fly(which, name, workers):
    if WHICH != which:
        os.execve(sys.executable, [sys.executable, *sys.argv], dict(os.environ, PHAYENG_CODE=which))
    out = HOME / "flights" / f"{name}_{which}.npz"; assert not out.exists() or name.startswith("try"), "flown once already"; out.parent.mkdir(parents=True, exist_ok=True); t0 = time.time(); unpack(); shutil.copy(HERE / "valley.py", OLD_CODE / "sim" / "s0" / "valley_now.py"); import numpy as np; import swarm; assert str(BASE) in swarm.__file__, swarm.__file__
    n_fly = int(os.environ.get("TRY", FLIGHTS)); assert n_fly == FLIGHTS or name.startswith("try")
    d = swarm.WORK / "sites" / name; d.parent.mkdir(parents=True, exist_ok=True); shutil.rmtree(d, ignore_errors=True); shutil.copytree(HOME / "sites" / name, d, ignore=shutil.ignore_patterns("fine.npy")); K = [(name, 400000 + i) for i in range(n_fly)]
    for sub in ("patches", "raw", "struct", "fused"):
        shutil.rmtree(swarm.WORK / sub / name, ignore_errors=True)
    with Pool(workers) as pool:
        R = pool.map(one_frozen if which == "frozen" else one_today, K, chunksize=1)
    if which == "frozen":
        bad = [r for r in R if r[2]]; assert not bad, bad[0][:3]; np.savez_compressed(out, **{f"{r[0]}/{r[1]}/{q}": v for r in R for q, v in r[3].items()})
    else:
        np.savez_compressed(out, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z in R for x, v in (("rows", r), ("reason", z))})
    for sub in ("sites", "patches", "raw", "struct", "fused"):
        shutil.rmtree(swarm.WORK / sub / name, ignore_errors=True)
    print(f"{which}: {len(R)} flights, {time.time() - t0:.0f} s")


def score(name):
    if WHICH != "frozen":
        q = subprocess.run([sys.executable, __file__, "score", name], env=dict(os.environ, PHAYENG_CODE="frozen")); assert not q.returncode; p = HOME / "flights" / f"{name}_today.npz"
        if p.exists():
            import numpy as np; import india_real as R; z = np.load(p); M = [R.measure(z[k]) for k in z.files if k.endswith("/rows")]; S = lambda k: sum(m[k] for m in M); n = S("frames")
            print(f"\nBeside it, the software in use today in ordinary day weather, {len(M)} flights: matched {100 * S('accepted') / n:.1f} %, at a wrong place {S('wrong')} of {S('accepted')}, trusted {100 * S('trusted') / n:.1f} %, under 10 m {100 * S('under10') / n:.1f} %, hazardous {S('hazardous')}, misleading {S('misleading')}, largest error while trusted {max((e for m in M for e in m['err']), default=math.nan):.1f} m")
        return
    import numpy as np; import india; import nav_system; z = np.load(HOME / "flights" / f"{name}_frozen.npz"); F = []
    for key in sorted({q.rsplit("/", 1)[0] for q in z.files}):
        c = {q: z[f"{key}/{q}"] for q in india.swarm.KEEP + ["v2_reason", "match_dx", "match_dy", "ground_e", "ground_n"]}; F.append((name, int(key.split("/")[1]), [{q: (str(v[i]) if q == "v2_reason" else None if np.isnan(v[i]) else float(v[i])) for q, v in c.items()} for i in range(len(c["t"]))]))
    with Pool(4) as pool:
        R = pool.map(india.score_one, [((name.replace("_", "") + "_old_new"), *f[1:], [4.0], True) for f in F], chunksize=1)
    print(f"# {name}: frozen code {COMMIT} with the valley repair, {nav_system.NAME}, map bound 4 m"); india.table(R, [4.0], lambda n: n.split("_")[0], "Site"); print("\nInjected attacks, hazardous outputs: " + ", ".join(f"{k} {sum(r[1][4.0]['injected'][k] for r in R)}" for k in india.eg.INJECT))


def rehearse(d):
    """Two GeoTIFFs made of the Veraval photos of 23 October and 1 November (VER-5), in UTM and in degrees, 0.3 m a pixel, one corner empty: the whole way as with the real files."""
    import cv2, fetch_sites as fs, india, india_height as H, numpy as np  # noqa: E401
    from PIL import Image, TiffImagePlugin
    d = Path(d); d.mkdir(parents=True, exist_ok=True); india.SITES.update(H.SETS["dev"]); H.link("ver2"); im, _ = india.block_images("ver2", "VER-5"); e0, n0 = india.SITES["ver2"]["blocks"]["VER-5"]; n1 = n0 + 3 * india.N; x0, y0, m = 200.0, 300.0, 3000
    def save(path, g, sx, sy, left, top, crs):
        t = TiffImagePlugin.ImageFileDirectory_v2(); t[33550] = (sx, sy, 0.0); t[33922] = (0.0, 0.0, 0.0, left, top, 0.0); t[34735] = (1, 1, 0, 3, 1024, 0, 1, 2 if crs == 4326 else 1, 1025, 0, 1, 1, 2048 if crs == 4326 else 3072, 0, 1, crs)
        for q in (33550, 33922):
            t.tagtype[q] = 12
        t.tagtype[34735] = 3; a = np.full(g.shape, 255, np.uint8); a[:400, :500] = 0; Image.fromarray(np.dstack([g, g, g, a])).save(path, tiffinfo=t, compression="tiff_lzw")
    c = (np.arange(m) + 0.5) * 0.3; U, V = np.meshgrid((c + x0 - 0.5).astype(np.float32), (c + y0 - 0.5).astype(np.float32)); save(d / "old.tif", cv2.remap(im["1023"], U, V, cv2.INTER_CUBIC).clip(0, 255).astype(np.uint8), 0.3, 0.3, e0 + x0, n1 - y0, 32642)
    P = type("Q", (), dict(crs=0, zone=42))(); lo, la = Photo.inverse(P, np.array([e0 + x0, e0 + x0 + 0.3 * m]), np.array([n1 - y0, n1 - y0 - 0.3 * m])); sx, sy = (lo[1] - lo[0]) / m, (la[0] - la[1]) / m; G = np.linspace(0, m, 31); A, B = np.meshgrid(lo[0] + G * sx, la[0] - G * sy)
    q = np.array([fs.utm_from_lonlat(a, b)[1:] for a, b in zip(A.ravel(), B.ravel())]); r = np.arange(m) + 0.5; g = lambda v: cv2.remap(v.reshape(31, 31).astype(np.float32), *np.meshgrid((r / m * 30).astype(np.float32), (r / m * 30).astype(np.float32)), cv2.INTER_LINEAR)
    save(d / "new.tif", cv2.remap(im["1101"], g(q[:, 0] - e0) - 0.5, g(n1 - q[:, 1]) - 0.5, cv2.INTER_CUBIC).clip(0, 255).astype(np.uint8), sx, sy, lo[0], la[0], 4326); print("rehearsal files written")


if __name__ == "__main__":
    a = sys.argv[1:]; w = int(a[a.index("--workers") + 1]) if "--workers" in a else 4
    {"unpack": unpack, "rehearse": lambda: rehearse(a[1]), "cut": lambda: cut(*a[1:4]), "fly": lambda: fly(a[1], a[2], w), "score": lambda: score(a[1])}[a[0]]()
