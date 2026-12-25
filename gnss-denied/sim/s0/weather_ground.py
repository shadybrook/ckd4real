"""Is the planted false speed of weather_motion*.py real? The front half of a visual odometry on rendered pictures of Veraval in which part of the ground moves. No filter, no matcher. A measurement, no marks: results/weather/ground.md.

Corner points in every cell of a grid, pyramid optical flow with a check backwards, one motion (shift, turn, scale) fitted to all points with RANSAC, inliers within 1 pixel. "Short": new points and a fit every 0.5 s. "Long": the same points
followed over 2 s, a fit over the 2 s. Each point is put on the ground with the TRUE camera pose and height, so still ground gives no shift and what the fit finds is the false motion alone (gyro, height and relief errors left out).
Usage: python weather_ground.py look out.png | run [--workers 4] | report"""
import argparse
import json
import math
import time
from multiprocessing import Pool

import swarm                                                                    # first: one OpenCV thread, work folders
import cv2
import numpy as np

import gauntlet
import realism
import render
import run_s0
import sites
import weather_fly as wf
from frames import Camera
from trajectory import Loop
from world import Layer, spectral_noise

SEED, RATE, LONG, SECONDS, START_S = 20261229, 2.0, 4, 60.0, 20.0
SHARES = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7)
KINDS = {**{f"drift {v:g} m/s": dict(kind="drift", v=v) for v in (0.3, 0.5, 1.0, 2.0)},                                # current and foam: water of its own, sliding steadily
         "waves": dict(kind="swing", A=0.5, f=0.2, length=40.0, water=True), "crops": dict(kind="swing", A=0.2, f=0.7, length=15.0, water=False),   # to and fro, zero mean
         **{f"traffic {v:g} m/s": dict(kind="traffic", v=v) for v in (5.0, 15.0)}, "traffic 10 m/s, both ways": dict(kind="traffic", v=10.0, both=True)}
CELL_PX, PER_CELL, INLIER_PX, BACK_PX, TILE_M, TILE_RES = 40, 2, 1.0, 0.5, 600.0, 0.3
PICK, FILE = (0, 5, 10), "ground"
WORK = wf.WORK / "ground"
LK = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


def tile(kind, share, mean, rng, both=False):
    """A ground that repeats every 600 m: water with foam (brightness), or things of 2 to 3 by 2 to 10 m along the x axis (brightness, NaN where there is none)."""
    n = int(TILE_M / TILE_RES)
    if kind == "water":
        f = spectral_noise((n, n), 2.5, rng); f = f / f.std(); g = spectral_noise((n, n), 2.0, rng); return (mean * (realism.WATER_DARK * (1 + 0.2 * f) + 0.5 * (g > np.quantile(g, 0.95)))).astype(np.float32)
    out = np.full((n, n), np.nan, np.float32)
    while np.isfinite(out).mean() < share:
        for _ in range(200):
            l, w = int(rng.uniform(2, 10) / TILE_RES), int(rng.uniform(2, 3) / TILE_RES); i, j = rng.integers(0, n - w), rng.integers(0, n - l); out[i:i + w, j:j + l] = mean * rng.uniform(0.3, 2.5)
    return out


def pick(T, x, y):
    n = T.shape[0]; return cv2.remap(T, np.float32((x / TILE_RES) % n), np.float32((y / TILE_RES) % n), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


class Scene:
    """The camera date's photo, part of it moving."""

    def __init__(self, tex, dem, kind, share, k):
        self.q, self.share, self.tex = kind, share, tex; rng = np.random.default_rng([SEED, k, list(KINDS.values()).index(kind) if kind else 99, int(100 * share)]); self.a = rng.uniform(0, 2 * math.pi); mean = float(tex.data.mean())
        if not kind:
            return
        if kind["kind"] == "traffic":
            half = share / 2 if kind.get("both") else share; self.T = [tile("things", half, mean, rng) for _ in range(2 if kind.get("both") else 1)]; return
        self.wet = realism.flood(tex, dem, dict(realism.SPEC, flooded_share=share), k)[1]; self.T = tile("water", 0, mean, rng) if kind["kind"] == "drift" or kind["water"] else None

    def at(self, x, y, t):
        """Brightness and share of moving ground at world points at time t."""
        img, q = self.tex.sample(x, y, border_value=0.0), self.q
        if not q:
            return img, np.zeros_like(img)
        c, s = math.cos(self.a), math.sin(self.a)
        if q["kind"] == "traffic":
            wet = np.zeros_like(img)
            for i, T in enumerate(self.T):
                m = np.isfinite(T).astype(np.float32); u, w = c * x + s * y - (-1) ** i * q["v"] * t, -s * x + c * y; w_ = pick(m, u, w); b = pick(np.nan_to_num(T), u, w); img = img * (1 - w_) + b; wet = np.maximum(wet, w_)
            return img, wet
        wet = self.wet.sample(x, y, border_value=0.0)
        d = q["v"] * t if q["kind"] == "drift" else q["A"] * np.sin(2 * math.pi * (q["f"] * t - (c * x + s * y) / q["length"])); X, Y = np.float32(x - d * c), np.float32(y - d * s)
        return img * (1 - wet) + wet * (pick(self.T, X, Y) if self.T is not None else self.tex.sample(X, Y, border_value=0.0)), wet


def corners(img):
    P = []
    for i in range(0, img.shape[0], CELL_PX):
        for j in range(0, img.shape[1], CELL_PX):
            p = cv2.goodFeaturesToTrack(img[i:i + CELL_PX, j:j + CELL_PX], PER_CELL, 0.05, 10)
            if p is not None:
                P.append(p[:, 0] + [j, i])
    return np.concatenate(P).astype(np.float32)


def follow(a, b, p):
    """Points p of picture a in picture b, and which of them come back to where they started."""
    if not len(p):
        return p, np.zeros(0, bool)
    q, s, _ = cv2.calcOpticalFlowPyrLK(a, b, p[:, None], None, **LK); r, s2, _ = cv2.calcOpticalFlowPyrLK(b, a, q, None, **LK); q, r = q[:, 0], r[:, 0]; h, w = a.shape
    return q, (s[:, 0] > 0) & (s2[:, 0] > 0) & (np.hypot(*(r - p).T) < BACK_PX) & (q[:, 0] > 2) & (q[:, 1] > 2) & (q[:, 0] < w - 3) & (q[:, 1] < h - 3)


def ground(M, p):
    if not len(p):                                                              # no point left: an empty list, the fit then counts as failed
        return np.zeros((0, len(M)), np.float32)
    return np.stack([cv2.remap(m, p[:, :1], p[:, 1:], cv2.INTER_LINEAR)[:, 0] for m in M], 1)


def fit(A, B, c, px):
    """One motion for all points (metres on the ground). Returns the false shift at the picture's centre, share of inliers, and a second motion among the points thrown out: its share of all points and its shift against the first."""
    if len(A) < 8:
        return [np.nan] * 6
    A, B = A - c, B - c; f = lambda A, B: cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=INLIER_PX * px, maxIters=2000, confidence=0.999, refineIters=10); M, ok = f(A, B)
    if M is None:
        return [np.nan] * 6
    ok = ok[:, 0] > 0; out = [-M[0, 2], -M[1, 2], ok.mean()]; A2, B2 = A[~ok], B[~ok]
    if len(A2) >= 8:
        M2, ok2 = f(A2, B2)
        if M2 is not None:
            return out + [(ok2 > 0).sum() / len(A), M2[0, 2] - M[0, 2], M2[1, 2] - M[1, 2]]
    return out + [0.0, 0.0, 0.0]


def setting():
    return [("still", None, 0.0)] + [(n, q, s) for n, q in KINDS.items() for s in ((0.02, 0.05) if q["kind"] == "traffic" else ()) + SHARES]


def prepared(name, k):
    """Site and loop as in the clear flight (gauntlet.task)."""
    s = sites.GauntletSite(name); run_s0.AGL_OVER_HIGHEST_M = 100.0; alt = float(s.world_dem.data.max()) + 100.0; return s, Loop(gauntlet.random_loop_params(np.random.default_rng([gauntlet.BASE_SEED, k]), alt))


def record(name, k, settings, seconds=SECONDS, start=START_S, gust=None):
    """Per setting, short and long: rows (time, false shift x, y, inlier share, second group's share, its shift x, y, points, share of points on moving ground, share of the picture that moves). gust: a spec of realism.py, only for still ground."""
    cv2.setNumThreads(1); site, loop = prepared(name, k); cam = Camera(); u, v = render.pixel_grid(cam); S = [Scene(site.world_tex, site.world_dem, q, s, k) for _, q, s in settings]; prev = [None] * len(S); R = [[[], []] for _ in S]
    if gust:
        assert all(q is None for _, q, _ in settings); spec = dict(realism.SPEC, **gust); loop = realism.WeatherLoop(loop.p, spec, k); realism._now.clear(); realism._now.update(spec=spec, k=k, log=[], loop=loop)
    for i in range(int(seconds * RATE) + 1):
        t = start + i / RATE; c, _, r = loop.state(t); x, y, z, _ = render.raycast(site.world_dem, c, cam.rays_world(r, u, v).astype(np.float32), step_m=run_s0.REAL_RAY_STEP_M); px = float((c[2] - z[240, 320]) / cam.fx); mid = np.array([x[240, 320], y[240, 320]], np.float32)
        for j, sc in enumerate(S):
            rng = np.random.default_rng([SEED, k, i, j]); img, wet = sc.at(x, y, t)
            img = realism.render_frame(site.world_tex, site.world_dem, cam, c, r, rng=rng, step_m=run_s0.REAL_RAY_STEP_M)[0] if gust else render.apply_sensor(img, cam, rng); o = prev[j]
            if o:
                q, ok = follow(o["img"], img, o["p"]); A, B = ground(o["M"], o["p"][ok]), ground((x, y), q[ok]); on = ground((o["wet"],), o["p"][ok])[:, 0] > 0.5; R[j][0].append([t, *fit(A, B, mid, px), ok.sum(), on.mean() if ok.any() else np.nan, wet.mean()])
                q, ok = follow(o["img"], img, o["lp"]); L = dict(lp=q[ok], lA=o["lA"][ok], lon=o["lon"][ok])
                if i % LONG == 0:
                    R[j][1].append([t, *fit(L["lA"], ground((x, y), L["lp"]), mid, px), len(L["lp"]), L["lon"].mean() if len(L["lp"]) else np.nan, wet.mean()])
            p = corners(img); n = dict(img=img, p=p, M=(x, y), wet=wet)
            if i % LONG == 0:
                L = dict(lp=p, lA=ground((x, y), p), lon=ground((wet,), p)[:, 0] > 0.5)
            prev[j] = dict(n, **L)
    return dict(short=np.array([q[0] for q in R], np.float32), long=np.array([q[1] for q in R], np.float32), speed=loop.speed if gust else loop.p.mean_speed_mps)


def job(a):
    name, k = a; out = WORK / f"{name}_{k}.npz"; t0 = time.time()
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True); r = record(name, k, setting()); np.savez_compressed(out, **r)
    return name, time.time() - t0


def places():
    J = []
    for b in wf.BLOCKS:
        q = wf.prepare(b); J += [(q[i][0], q[i][1]) for i in PICK]
    return J


def look(path):
    name, k = [(j[0], j[1]) for j in wf.prepare("VER-2")][5]; site, loop = prepared(name, k); cam = Camera(); u, v = render.pixel_grid(cam); P = []
    for n, s in (("still", 0), ("drift 1 m/s", 0.4), ("waves", 0.4), ("crops", 0.4), ("traffic 5 m/s", 0.2), ("traffic 5 m/s", 0.6)):
        c, _, r = loop.state(START_S); x, y, *_ = render.raycast(site.world_dem, c, cam.rays_world(r, u, v).astype(np.float32), step_m=1.0); img, wet = Scene(site.world_tex, site.world_dem, KINDS.get(n), s, k).at(x, y, START_S); g = render.apply_sensor(img, cam, np.random.default_rng(1)); p = corners(g); g = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        on = ground((wet,), p)[:, 0] > 0.5
        for (a, b), w in zip(p, on):
            cv2.circle(g, (int(a), int(b)), 3, (0, 0, 255) if w else (0, 255, 0), 1)
        print(f"{n}, {s:.0%}: {len(p)} points, {on.mean():.0%} of them on moving ground, {wet.mean():.0%} of the picture moves"); P.append(g)
    cv2.imwrite(path, np.vstack([np.hstack(P[:3]), np.hstack(P[3:])]))


def stretches(r, sec, step):
    """False speed, share of the picture moving, share of inliers, of stretches of sec seconds, end to end. r: (flights, rows, columns)."""
    n = int(sec / step); m = r.shape[1] // n; q = r[:, :m * n].reshape(len(r), m, n, -1); return np.hypot(np.nansum(q[..., 1], 2), np.nansum(q[..., 2], 2)).ravel() / sec, np.nanmean(q[..., 9], 2).ravel(), np.nanmean(q[..., 3], 2).ravel()


def report():
    F = sorted(WORK.glob("*.npz")); Z = {"short": [], "long": []}; S = setting()
    for p in F:
        z = np.load(p); [Z[m].append(z[m]) for m in Z]
    Z = {m: np.stack(v) for m, v in Z.items()}; L = ["# Moving ground in the picture: the false speed of a visual odometry", "", f"{len(F)} Veraval flights at 100 m, 60 s each, 2 pictures a second. False speed = size of the summed false shift divided by the time; median / 9 of 10 stay below. No marks. Method and guesses: `sim/s0/weather_ground.py` and PASS_MARKS.md."]
    for m, step, title in (("short", 0.5, "Short: a new fit every 0.5 s"), ("long", 2.0, "Long: the same points followed over 2 s")):
        L += ["", f"## {title}", "", "| Ground | Share moving, set | in the picture, mean | Points on it | Inliers | False speed over 10 s, m/s | over 60 s, m/s | Fits that failed |", "|" + "---|" * 8]
        for j, (n, _, s) in enumerate(S):
            r = Z[m][:, j]; a, b = stretches(r, 10, step)[0], stretches(r, 60, step)[0]; L.append(f"| {n} | {100 * s:.0f} % | {100 * np.nanmean(r[..., 9]):.0f} % | {100 * np.nanmean(r[..., 8]):.0f} % | {100 * np.nanmean(r[..., 3]):.0f} % | {np.median(a):.3f} / {np.percentile(a, 90):.3f} | {np.median(b):.3f} / {np.percentile(b, 90):.3f} | {100 * np.isnan(r[..., 1]).mean():.1f} % |")
        L += ["", "Smallest share set from which on (at every larger one too) the false speed is above 0.05 / 0.2 / 0.5 m/s, -: never up to 70 %:", "", "| Ground | typical (median), 10 s | typical, 60 s | 1 stretch in 10, 10 s | 1 flight in 10, 60 s |", "|" + "---|" * 5]
        for n in KINDS:
            J = [(s, j) for j, (q, _, s) in enumerate(S) if q == n]; c = []
            for pc in (50, 90):
                for sec in (10, 60):
                    v = [np.percentile(stretches(Z[m][:, j], sec, step)[0], pc) for _, j in J]; c.append(" / ".join(next((f"{100 * s:.0f} %" for i, (s, _) in enumerate(J) if min(v[i:]) > lim), "-") for lim in (0.05, 0.2, 0.5)))
            L.append(f"| {n} | {c[0]} | {c[1]} | {c[2]} | {c[3]} |")
        L += ["", "By the share that really moves in the picture during 10 s, all levels together: median false speed, m/s (stretches)", "", "| Ground | " + " | ".join(f"{a}-{a + 10} %" for a in range(0, 100, 10)) + " |", "|" + "---|" * 11]
        for n in KINDS:
            Q = [stretches(Z[m][:, j], 10, step) for j, (q, _, s) in enumerate(S) if q == n]; v, w = np.concatenate([q[0] for q in Q]), np.concatenate([q[1] for q in Q]); L.append(f"| {n} | " + " | ".join((lambda i: f"{np.median(v[i]):.2f} ({i.sum()})" if i.sum() > 2 else "-")((w >= a / 100) & (w < (a + 10) / 100 + (a == 90))) for a in range(0, 100, 10)) + " |")
    md = "\n".join(L) + "\n"; print(md); (wf.OUT / f"{FILE}.md").write_text(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["look", "run", "report"]); ap.add_argument("out", nargs="?"); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    if a.what == "look":
        look(a.out)
    elif a.what == "report":
        report()
    else:
        with Pool(a.workers) as pool:
            for n, s in pool.imap_unordered(job, places()):
                print(n, f"{s:.0f} s", flush=True)
