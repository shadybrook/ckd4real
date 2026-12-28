"""TEST L: one hour over the Veraval corridor at 10 m/s. Marks L1 to L3: results/india_sets/PASS_MARKS.md part 4 (branch gnss-denied), not changed here.

One rendered flight per (height, number), through round 12 with the ground lock in a 90 s hover, closed loop: the matcher searches round the filter's own prediction.
The failures of the motion estimate (10 s and 30 s once per quarter) are replayed on that flight's inputs as lost_score.py does, with the filter in use (nav_system)
and the one told of the loss (nav_system_lost12): a match more than 60 m from a variant's prediction is left out. Matches are those of the flight without a failure.
Photos: "Contains Satellogic EarthView data, CC BY 4.0." Height: Copernicus GLO-30. No picture goes into the repository.

Code under test: the checkout named by GNSS_CODE (default: this one); it needs nav_system_lost12.py and lost_score.py.
--second: the second way open where the map does not repeat (repeats.Ground), 100 m only, the same flights and draws; marks L4 to L7: results/long_india/PASS_MARKS.md.
Usage: python long_india.py fetch | build | fly [--second] [--workers 4] [--minutes 60] [--only 100_00 ...] [--limit 4] | offsets | report | report2
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OPENCV_FOR_THREADS_NUM"] = "1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CODE = Path(os.environ.get("GNSS_CODE", ROOT))
import long_flight                                                              # noqa: E402  judge() and losses(), before CODE goes first on the path

sys.path[:0] = [str(CODE / "sim" / "s0"), str(CODE / "sim" / "s0" / "ext"), str(CODE / "data"), str(CODE / "px4")]

import cv2                                                                      # noqa: E402
import numpy as np                                                              # noqa: E402

OUT = ROOT / "results" / "long" / "india"
FLIGHTS = Path(os.environ.get("LONG_FLIGHTS", OUT / "flights"))
SECOND = False                                                               # --second
STORE = Path("/home/user/india")
TILES, MOSAIC = STORE / "tiles" / "corridor", STORE / "corridor"
ZONE, WEST, FIRST_NORTH, ACROSS, UP, T = "42N", 643522, 2312223, 4, 55, 384
SCENES = dict(map="20221023_084508_SN30", world="20221101_100318_SN22")
SOUTH, WIDTH, LENGTH = FIRST_NORTH - T, ACROSS * T, UP * T                      # a tile's name is its upper left corner
S3 = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/tif/zone={z}/region={e}_{n}/date={d}/{s}_{z}_{e}_{n}_TOA.tif"
DT, HOVER_S, SPEED, ACC, BOUND_M, ALERT_M = 0.5, 90.0, 10.0, 1.0, 4.0, 15.0
SEG_M, STEP_M = 4608, 1536
HEIGHTS, NUMBER, FAULTS = (100, 200), 12, (10, 30)
SEED = 20261225
SOUTH_M = 17000                                                              # the two photos differ by under 4 m south of here


def urls():
    for role, s in SCENES.items():
        for i in range(ACROSS):
            for j in range(UP):
                e, n = WEST + T * i, FIRST_NORTH + T * j
                yield role, i, j, S3.format(z=ZONE, e=e, n=n, d=f"{s[:4]}-{s[4:6]}-{s[6:8]}", s=s), TILES / f"{e}_{n}_{s}.tif"


def fetch():
    import india
    J = list(urls())
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda q: india.fetch(q[3], q[4]), J))
    sums = {q[4].name: hashlib.sha256(q[4].read_bytes()).hexdigest() for q in J}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "checksums.json").write_text(json.dumps(sums, indent=0, sort_keys=True) + "\n")
    print(len(J), "tiles,", round(sum(q[4].stat().st_size for q in J) / 1e6), "MB")


def build():
    """The corridor at 1 m: map and camera photo (north up, one linear stretch per date), ground height, onboard height (errors as sites.GauntletSite)."""
    import india
    from world import spectral_noise
    MOSAIC.mkdir(parents=True, exist_ok=True)
    empty = {}
    for role in SCENES:
        g = np.zeros((LENGTH, WIDTH), np.float32)
        for r, i, j, _, p in urls():
            if r != role:
                continue
            im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED); assert im is not None and im.shape == (T, T, 4) and im.dtype == np.uint16, p
            hole = (im[..., :3] == 0).any(-1)
            if hole.any():
                empty[p.name] = int(hole.sum())
                im = np.dstack([cv2.inpaint(im[..., b].copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) for b in range(3)])
            g[(UP - 1 - j) * T:(UP - j) * T, i * T:(i + 1) * T] = im[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32)
        lo, hi = np.percentile(g, [0.5, 99.5])
        np.save(MOSAIC / f"{role}.npy", np.clip(np.round((g - lo) / (hi - lo) * 255), 0, 255).astype(np.uint8))
    dem = np.zeros((LENGTH, WIDTH), np.float32)
    for k in range(math.ceil(LENGTH / WIDTH)):
        top = min(SOUTH + (k + 1) * WIDTH, SOUTH + LENGTH)
        d = india.ground_height(ZONE, WEST, top, 1.0, WIDTH)
        h = top - (SOUTH + k * WIDTH)
        dem[LENGTH - k * WIDTH - h:LENGTH - k * WIDTH] = d[:h]
    np.save(MOSAIC / "dem.npy", dem)
    onboard = cv2.GaussianBlur(dem, (0, 0), 3.0) + 0.4 * spectral_noise(dem.shape, 3.0, np.random.default_rng(5)) + 0.7
    np.save(MOSAIC / "onboard.npy", onboard.astype(np.float32))
    (OUT / "build.json").write_text(json.dumps(dict(empty_pixels=empty, height_m=[float(dem.min()), float(dem.max())]), indent=1) + "\n")
    print("built; empty pixels", empty, "; height", float(dem.min()), "to", float(dem.max()))


def window(a, south_m, len_m, res):
    """Rows of a 1 m mosaic from south_m above the corridor's south edge, len_m long, at res, north up."""
    nx, ny = int(round(WIDTH / res)), int(round(len_m / res))
    x = ((np.arange(nx) + 0.5) * res - 0.5).astype(np.float32)
    y = (LENGTH - south_m - len_m + (np.arange(ny) + 0.5) * res - 0.5).astype(np.float32)
    U, V = np.meshgrid(x, y)
    return cv2.remap(np.asarray(a, np.float32), U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Segment:
    """4.6 km of the corridor as the simulator and the front end read a site; coordinates from its south-west corner."""

    def __init__(self, mos, k, res):
        from world import Layer
        south = float(min(STEP_M * k, LENGTH - SEG_M))
        self.name, self.res, self.origin = "corridor", res, np.array([0.0, south])
        for name, a, scale in (("world_tex", "world", 255.0), ("map_tex", "map", 255.0), ("world_dem", "dem", 1.0), ("map_dem", "onboard", 1.0)):
            w = window(mos[a], south, SEG_M, res)
            if scale > 1:
                w = np.clip(np.round(w), 0, 255) / scale
            setattr(self, name, Layer(np.ascontiguousarray(np.flipud(w), np.float32), res))


def path(n, seconds):
    """Flight number n: hover, then up and down the strip (odd numbers start north), another lane back."""
    lanes = np.linspace(300.0, 1236.0, NUMBER)
    xa, xb = lanes[n], lanes[(n + 6) % NUMBER]
    y0, y1 = 400.0, LENGTH - 400.0
    r, sign = abs(xb - xa) / 2, math.copysign(1, xb - xa)
    a = np.arange(0, math.pi, 1.0 / r)
    up = [(xa, y) for y in np.arange(y0, y1, 1.0)]
    top = [((xa + xb) / 2 - sign * r * math.cos(b), y1 + r * math.sin(b)) for b in a]
    down = [(xb, y) for y in np.arange(y1, y0, -1.0)]
    bottom = [((xa + xb) / 2 + sign * r * math.cos(b), y0 - r * math.sin(b)) for b in a]
    xy = np.array(up + top + down + bottom)
    if n % 2:
        xy[:, 1] = LENGTH - xy[:, 1]
    xy = np.concatenate([xy, xy])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    t = np.arange(int(seconds / DT)) * DT
    move = np.maximum(t - HOVER_S, 0.0); ta = SPEED / ACC
    dist = np.where(move < ta, 0.5 * ACC * move ** 2, SPEED * (move - ta / 2))
    p = np.column_stack([np.interp(dist, s, xy[:, 0]), np.interp(dist, s, xy[:, 1])])
    v = np.gradient(p, DT, axis=0); acc = np.gradient(v, DT, axis=0)
    return t, p, v, acc


FIELDS = ["v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", "odo_x", "odo_y"]


def fly(job):
    cv2.setNumThreads(1)
    import attitude
    import chain
    import flight
    import replay_flight as rf
    from frames import attitude_from_thrust
    from frontend import V2
    from gates import stage1
    from ground_lock import GroundLock
    import nav_system
    from online import NAME, OnlineFilter

    height, n, minutes = job
    name = f"{height}_{n:02d}_{minutes:02d}min"
    if (FLIGHTS / f"{name}.npz").exists():
        return name, "already flown"
    f_h = height / 100.0; res = 0.6 * f_h
    chain.PATCH_SIZES = tuple(q * f_h for q in (80.0, 70.0, 60.0, 50.0))
    mos = {k: np.load(MOSAIC / f"{k}.npy", mmap_mode="r") for k in ("world", "map", "dem", "onboard")}
    r = [np.random.default_rng([SEED, height, n, k]) for k in range(6)]
    t, p, v, acc = path(n, 60 * minutes); frames = len(t)
    under = cv2.remap(np.asarray(mos["dem"], np.float32), p[:, 0].astype(np.float32)[None], (LENGTH - p[:, 1]).astype(np.float32)[None], cv2.INTER_LINEAR)[0]
    alt = np.convolve(np.pad(under.astype(float), 20, mode="edge"), np.ones(41) / 41, "valid") + height
    wd, ws = r[0].uniform(0, 2 * math.pi), r[0].uniform(0, 5.0); wind = ws * np.array([math.cos(wd), math.sin(wd)])
    init_err, yaw = r[0].normal(0, 2.0, 2), r[0].uniform(-math.pi, math.pi)
    map_info = dict(status="certified", map_bias_bound_m=BOUND_M)

    class Front(chain.FrontEnd):
        def __init__(self, seg):                                                # no stable-ground archive, as india.build (pairs=[])
            from frames import Camera as Pinhole
            from matcher_struct import edge_channels
            self.s, self.cam, self.ground = seg, Pinhole(), type("None_", (), {"stable": staticmethod(lambda *a: False)})()
            self.feat = edge_channels(seg.map_tex.data * np.float32(255.0), seg.map_tex.res)

    cache = {}

    def segment(y):
        k = int(np.clip(y // STEP_M - 1, 0, (LENGTH - SEG_M) // STEP_M + 1))
        if k not in cache:
            seg = Segment(mos, k, res)
            front = Front(seg)
            if SECOND:
                import repeats
                front.ground = repeats.Ground(seg.map_tex)
            cache[k] = (seg, chain.Camera(seg, r[1]), front)
            for old in list(cache)[:-2]:
                del cache[old]
        return cache[k]

    class Whole:                                                                # the ground lock asks the onboard height at corridor coordinates
        class map_dem:
            @staticmethod
            def sample(x, y):
                seg = segment(float(y[0]))[0]
                return seg.map_dem.sample(x - seg.origin[0], y - seg.origin[1])

    class Open(flight.Flight):
        """flight.Flight's ground lock and renavigation, without PX4: the path is flown as planned."""

        def __init__(self):
            self.site, self.lock, self.map_info = Whole, GroundLock(), map_info
            self.vio_xy = self.odo = None; self.past, self.gap, self.frames, self.renav = [], [], [], []
            self.vio_err, self.phase, self.Filter, self.strips = np.zeros(2), "hold", OnlineFilter, None

    o_ = Open()
    sensors = chain.Sensors(r[2], frames=frames)
    vio = chain.Vio(rf._Grid, r[3], bias_mps=0.05)
    o_.info_filter = dict(init_xy=(p[0] + init_err).tolist())
    o_.filter = OnlineFilter(p[0] + init_err, 3.0, map_info)
    cols = {q: np.zeros(frames) for q in ("est_x", "est_y", "pl", "prior_x", "prior_y", "good", "used", "accepted", "second")}
    why, t0 = [], time.time()

    def match(front, seg, img, c, r_est):
        f = front.fix(img, c - np.array([*seg.origin, 0.0]), r_est)
        if f["v2_est_x"] is not None:
            f = dict(f, v2_est_x=f["v2_est_x"] + seg.origin[0], v2_est_y=f["v2_est_y"] + seg.origin[1])
        return f

    for i in range(frames):
        if math.hypot(*v[i]) > 0.05:
            yaw = math.atan2(v[i][1], v[i][0])
        force = np.array([acc[i][0], acc[i][1], 9.81]) + 0.3 * np.array([v[i][0] - wind[0], v[i][1] - wind[1], 0.0])
        att = attitude_from_thrust(force, yaw)
        seg, camera, front = segment(p[i][1])
        pos = np.array([p[i][0], p[i][1], alt[i]])
        img = camera.shoot(pos - np.array([*seg.origin, 0.0]), att)
        z_baro, r_est = sensors.read(i, pos, att)
        vio.step(DT if i else 0.0, pos, np.array([v[i][0], v[i][1], 0.0]))
        ox, oy = vio.frame_odo()
        o_.phase = "hold" if t[i] < HOVER_S else "survey"
        xy, locked = o_.ground_lock(t[i], img, r_est, z_baro, ox, oy)
        prior = o_.filter.predict_xy(*xy)
        f = dict(match(front, seg, img, np.array([prior[0], prior[1], z_baro]), r_est), t=float(t[i]), odo_x=xy[0], odo_y=xy[1], odo_locked=locked)
        o = o_.filter.step(f)
        cols["accepted"][i], cols["second"][i] = stage1(f, nav_system.GATES)[0], f["fix_source"] == "agree"
        o_.past.append((f, o_.odo_step)); o_.frames.append(dict(t=float(t[i]), pl=o["pl"]))
        good = stage1(f, V2)[0]
        if o["pl"] >= ALERT_M:                                                   # in a loss: is this good ground? Match again from the true position
            good = stage1(match(front, seg, img, np.array([pos[0], pos[1], z_baro]), r_est), V2)[0]
        for q, val in (("est_x", o["est_x"]), ("est_y", o["est_y"]), ("pl", o["pl"]), ("prior_x", prior[0]), ("prior_y", prior[1]), ("good", good), ("used", o["used"])):
            cols[q][i] = val
        why.append(o["reason"] or "")
        if i % 1200 == 1199:
            print(f"{name}: {(i + 1) * DT / 60:.0f} min flown, {(time.time() - t0) / 60:.0f} min, healthy {100 * np.mean(cols['pl'][:i + 1] < ALERT_M):.0f} %", flush=True)
    inputs = [q[0] for q in o_.past]                                             # after renavigation: the odometry the filter ended with
    extra = sorted(attitude.FIELDS)
    arr = {q: np.array([math.nan if d.get(q) in (None, "") else float(d[q]) for d in inputs]) for q in FIELDS + extra}
    FLIGHTS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FLIGHTS / f"{name}.tmp.npz", t=t, true_x=p[:, 0], true_y=p[:, 1], alt=alt, reason=np.array(why), v2_reason=np.array([d["v2_reason"] for d in inputs]),
                        odo_locked=np.array([bool(d["odo_locked"]) for d in inputs]), **cols, **arr)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=CODE, capture_output=True, text=True).stdout.strip()
    (FLIGHTS / f"{name}.json").write_text(json.dumps(dict(height=height, n=n, minutes=minutes, seed=SEED, map_info=map_info, navigator=NAME, code=commit, wind_mps=ws,
                                                          second_way=SECOND, vio_error_learned=[float(q) for q in o_.vio_err], lock_s=float(o_.lock.locked_s), wall_s=time.time() - t0)))
    os.replace(FLIGHTS / f"{name}.tmp.npz", FLIGHTS / f"{name}.npz")
    return name, f"{(time.time() - t0) / 60:.0f} min"


# ---------------------------------------------------------------- failures of the motion estimate, replayed
def rows_of(z):
    import attitude
    keys = FIELDS + sorted(attitude.FIELDS) + ["t", "true_x", "true_y", "prior_x", "prior_y"]
    c = {k: z[k] for k in keys}; why, lock = z["v2_reason"], z["odo_locked"]
    return [dict({k: (None if np.isnan(v[i]) else float(v[i])) for k, v in c.items()}, v2_reason=str(why[i]), odo_locked=bool(lock[i])) for i in range(len(why))]


def judged(t, pl, err, alarm, good, step):
    k = long_flight.judge(t, pl, err, alarm, np.cumsum(step * good))
    ok = pl < ALERT_M
    k.update(trusted_s=int(ok.sum()), under10=int((ok & (err < 10)).sum()), frames=len(t))
    return k


def south(t, y, pl, err, alarm, good, step):
    """The same counts for the southern SOUTH_M alone (asked for beside the full strip: there the two photos differ by under 4 m). A loss counts where it begins."""
    m, ok, n, dist = y < SOUTH_M, pl < ALERT_M, len(t), np.cumsum(step * good)
    q = lambda k: 100 * float(ok[n * (k - 1) // 4:n * k // 4][m[n * (k - 1) // 4:n * k // 4]].mean())
    c, i, had = [0, 0, 0], 0, False
    while i < n:
        if ok[i]:
            had = True; i += 1; continue
        j = i
        while j < n and not ok[j]:
            j += 1
        if had and m[i] and t[j - 1] - t[i] + DT >= long_flight.LOSS_MIN_S:
            flown = dist[min(j, n - 1)] - dist[i]
            c[0 if j < n and flown <= long_flight.RECOVER_M else 1 if flown > long_flight.RECOVER_M else 2] += 1
        i = j
    return dict(frames=int(m.sum()), trusted_s=int((ok & m).sum()), under10=int((ok & m & (err < 10)).sum()), q2=q(2), q4=q(4), alarms=int((alarm & m).sum()),
                hazardous=int((ok & m & (err > ALERT_M)).sum()), misleading=int((m & (err > pl)).sum()), trusted=c[0], failed=c[1], open=c[2],
                worst_m=float(err[m].max()), worst_healthy_m=float(err[ok & m].max()) if (ok & m).any() else 0.0)


def variants(name):
    import lost_score as ls
    import nav_system
    import nav_system_lost12
    import evaluate_gauntlet as eg
    eg.INIT_SIGMA_M = 3.0                                                       # as flown (flight.INIT_SIGMA_M), not the exam's 25 m
    eg.VISIBLE = eg.VISIBLE | {"odo_locked"}                                    # onboard: the ground lock's own flag, as the online filter gets it
    z = dict(np.load(FLIGHTS / f"{name}.npz")); m = json.loads((FLIGHTS / f"{name}.json").read_text())
    t = z["t"]; step = np.concatenate([[0], np.hypot(np.diff(z["true_x"]), np.diff(z["true_y"]))])
    err = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"])
    base = judged(t, z["pl"], err, z["reason"] == "anchor_alarm", z["good"], step)
    base["south"] = south(t, z["true_y"], z["pl"], err, z["reason"] == "anchor_alarm", z["good"], step)
    out = [dict(flight=name, height=m["height"], fault=0, filter=q, settled=True, **base) for q in ("round 12", "told")]
    rows = rows_of(z)
    for sec in FAULTS:
        rng = np.random.default_rng([SEED, m["height"], m["n"], sec])
        R, start = rows, int(HOVER_S / DT) + 40
        span = (len(rows) - start) // 4
        for q in range(4):                                                      # once per quarter of the flight
            i0 = start + q * span + int(rng.uniform(0.1, 0.8) * span)
            R = ls.fault(R, i0, int(sec / DT), "frozen" if m["n"] % 2 == 0 else "carried on", "kept", 0, rng)
        for who, system, tell in (("round 12", nav_system, False), ("told", nav_system_lost12, True)):
            e, pl, ok = ls.fly(system, R, m["map_info"], tell)
            out.append(dict(flight=name, height=m["height"], fault=sec, filter=who, settled=ok, south=south(t, z["true_y"], pl, e, np.zeros(len(t), bool), z["good"], step), **judged(t, pl, e, np.zeros(len(t), bool), z["good"], step)))
    return out


# ---------------------------------------------------------------- the two photos against each other
def offsets():
    import certify_maps as cm
    mos = {k: np.load(MOSAIC / f"{k}.npy", mmap_mode="r") for k in ("map", "world")}
    L = ["# Offset of the camera photo (Nov 1) against the map (Oct 23), per kilometre of the corridor", "",
         "Phase correlation as data/certify_maps.register, a 1 km window in the middle of the strip. Not corrected anywhere. \"Contains Satellogic EarthView data, CC BY 4.0.\"", "",
         "| km from the south end | tiles counted of 16 | east, m | north, m | size, m |", "|---|---|---|---|---|"]
    for km in range(LENGTH // 1000):
        cut = [np.clip(np.round(window(mos[k], 1000.0 * km, 999.6, 0.6)[:, (2560 - 1666) // 2:(2560 - 1666) // 2 + 1666]), 0, 255).astype(np.uint8) for k in ("map", "world")]
        q = [g for g in cm.register(cut[0], cut[1]) if g["counted"]]
        e, n = (float(np.median([g[k] for g in q])) for k in ("east_m", "north_m")) if q else (math.nan, math.nan)
        L.append(f"| {km} to {km + 1} | {len(q)} | {e:+.1f} | {n:+.1f} | {math.hypot(e, n):.1f} |")
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "offsets.md").write_text("\n".join(L) + "\n"); print("\n".join(L))


# ---------------------------------------------------------------- report
def report(workers):
    names = sorted(p.name[:-4] for p in FLIGHTS.glob("*_60min.npz"))
    with Pool(workers) as pool:
        R = [r for q in pool.map(variants, names, chunksize=1) for r in q]
    (OUT / "variants.json").write_text(json.dumps(R) + "\n")
    L = ["# TEST L: an hour over the Veraval corridor", "", f"{len(names)} of {len(HEIGHTS) * NUMBER} flights of 60 minutes at 10 m/s. Marks: results/india_sets/PASS_MARKS.md part 4 (branch gnss-denied). Simulation over satellite photos; no flight in India. \"Contains Satellogic EarthView data, CC BY 4.0.\"", "",
         "Failures: four per flight (one per quarter) of 10 s or 30 s, odometry frozen (even flights) or carried on (odd), replayed; see long_india.py.", "",
         "| Height | Failure | Filter | Flights | Trusted % | Trusted and under 10 m, % of trusted | Quarter 2 / 4 % | Hazardous / misleading | Alarms | Trusted again within 1.5 km | Worst / worst trusted m | Not settled |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    marks = []
    for h in HEIGHTS:
        for sec in (0,) + FAULTS:
            for who in ("round 12", "told"):
                q = [r for r in R if r["height"] == h and r["fault"] == sec and r["filter"] == who]
                if not q:
                    continue
                s = lambda k: sum(r[k] for r in q); mean = lambda k: float(np.mean([r[k] for r in q])); tr, fa = s("trusted"), s("failed")
                L.append(f"| {h} m | {f'{sec} s' if sec else 'none'} | {who} | {len(q)} | {100 * s('trusted_s') / s('frames'):.1f} | {100 * s('under10') / max(s('trusted_s'), 1):.1f} | {mean('q2'):.1f} / {mean('q4'):.1f} | {s('hazardous')} / {s('misleading')} | {s('alarms') if sec == 0 else '-'} | "
                         f"{tr} of {tr + fa}, {s('open')} open | {max(r['worst_m'] for r in q):.0f} / {max(r['worst_healthy_m'] for r in q):.1f} | {sum(not r['settled'] for r in q)} |")
                if sec == 0 and who == "told":
                    continue
                met = lambda c: "met" if c else "**missed**"
                marks.append(f"| {h} m, {f'{sec} s' if sec else 'no'} failure, {who} | {s('hazardous')} / {s('misleading')}: {met(s('hazardous') + s('misleading') == 0)} | {mean('q4') - mean('q2'):+.1f} points: {met(mean('q4') - mean('q2') >= -5)} | {tr} of {tr + fa}: {met(tr >= 0.9 * (tr + fa)) if tr + fa else 'no loss to judge'} |")
    L += ["", "## Marks", "", "| Group | L1 hazardous / misleading 0 | L2 quarter 4 at most 5 points under quarter 2 | L3 trusted again within 1.5 km, 9 in 10 |", "|---|---|---|---|"] + marks
    L += ["", f"## The southern {SOUTH_M // 1000} km alone (extra, not instead of the full strip)", "",
          "| Height | Failure | Filter | Trusted % | Trusted and under 10 m, % of trusted | Quarter 2 / 4 % | Hazardous / misleading | Alarms | Trusted again within 1.5 km | Worst / worst trusted m |", "|---|---|---|---|---|---|---|---|---|---|"]
    for h in HEIGHTS:
        for sec in (0,) + FAULTS:
            for who in ("round 12", "told"):
                q = [r["south"] for r in R if r["height"] == h and r["fault"] == sec and r["filter"] == who]
                if not q:
                    continue
                s = lambda k: sum(r[k] for r in q)
                L.append(f"| {h} m | {f'{sec} s' if sec else 'none'} | {who} | {100 * s('trusted_s') / s('frames'):.1f} | {100 * s('under10') / max(s('trusted_s'), 1):.1f} | "
                         f"{np.mean([r['q2'] for r in q]):.1f} / {np.mean([r['q4'] for r in q]):.1f} | {s('hazardous')} / {s('misleading')} | {s('alarms') if sec == 0 else '-'} | "
                         f"{s('trusted')} of {s('trusted') + s('failed')}, {s('open')} open | {max(r['worst_m'] for r in q):.0f} / {max(r['worst_healthy_m'] for r in q):.1f} |")
    off = {h: [] for h in HEIGHTS}
    for name in names:
        z = np.load(FLIGHTS / f"{name}.npz"); u = z["used"].astype(bool) & np.isfinite(z["v2_est_x"])
        off[int(name.split("_")[0])] += list(zip((z["true_y"][u] // 1000).astype(int), z["v2_est_x"][u] - z["true_x"][u], z["v2_est_y"][u] - z["true_y"][u]))
    L += ["", "## Matches used, median offset from the truth per kilometre (east, north, m)", "", "| km | " + " | ".join(f"{h} m: matches, east, north" for h in HEIGHTS) + " |", "|---|" + "---|" * len(HEIGHTS)]
    for km in range(LENGTH // 1000 + 1):
        cells = []
        for h in HEIGHTS:
            q = np.array([v[1:] for v in off[h] if v[0] == km])
            cells.append(f"{len(q)}, {np.median(q[:, 0]):+.1f}, {np.median(q[:, 1]):+.1f}" if len(q) else "0")
        L.append(f"| {km} | " + " | ".join(cells) + " |")
    (OUT / "test_l.md").write_text("\n".join(L) + "\n"); print("\n".join(L[:30]))


def report2():
    """The corridor at 100 m with the second way, beside test L, marks L4 to L7."""
    step_of = lambda z: np.concatenate([[0], np.hypot(np.diff(z["true_x"]), np.diff(z["true_y"]))])
    L = ["# The corridor at 100 m with the second way (long_india.py fly --second)", "", "Marks: results/long_india/PASS_MARKS.md. Same 12 flights and draws as test L, one hour each, no failures injected. Simulation over satellite photos; no flight in India. \"Contains Satellogic EarthView data, CC BY 4.0.\"", ""]
    off = np.array([[float(x) for x in m] for m in re.findall(r"^\| (\d+) to \d+ \| \d+ \| ([-+\d.]+) \| ([-+\d.]+) \|", (OUT / "offsets.md").read_text(), re.M)])   # the two photos, per km (offsets.md)
    local = lambda y: [np.interp(y, 1000 * off[:, 0] + 500, off[:, i]) for i in (1, 2)]   # a match on the map lies at truth minus this
    T = {}
    for who, d in (("test L", OUT / "flights"), ("second way", OUT / "flights_second")):
        R = []
        for n in range(NUMBER):
            z = np.load(d / f"100_{n:02d}_60min.npz"); err = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"])
            k = judged(z["t"], z["pl"], err, z["reason"] == "anchor_alarm", z["good"], step_of(z))
            k["far"] = int((np.hypot(z["prior_x"] - z["true_x"], z["prior_y"] - z["true_y"]) > 60).sum())
            if "accepted" in z:
                m = np.hypot(z["v2_est_x"] - z["true_x"], z["v2_est_y"] - z["true_y"]); a = z["accepted"] > 0; q = a & (z["second"] > 0)
                e, n_ = local(z["true_y"]); ml = np.hypot(z["v2_est_x"] - z["true_x"] + e, z["v2_est_y"] - z["true_y"] + n_)
                k.update(acc=int(a.sum()), wrong=int((m[a] > 10).sum()), acc2=int(q.sum()), wrong2=int((m[q] > 10).sum()), wrongl=int((ml[a] > 10).sum()), wrong2l=int((ml[q] > 10).sum()))
            R.append(k)
        s = lambda key: sum(r[key] for r in R)
        T[who] = dict(trusted=100 * s("trusted_s") / s("frames"), far=100 * s("far") / s("frames"), q=np.mean([r["q4"] for r in R]) - np.mean([r["q2"] for r in R]), R=R, s=s)
    L += ["| | Trusted % | Search centre over 60 m off, % | Quarter 4 less quarter 2, points | Trusted again within 1.5 km | Hazardous / misleading | Anchor alarms | Worst / worst trusted m |", "|---|---|---|---|---|---|---|---|"]
    for who, q in T.items():
        s, R = q["s"], q["R"]
        L.append(f"| {who} | {q['trusted']:.1f} | {q['far']:.1f} | {q['q']:+.1f} | {s('trusted')} of {s('trusted') + s('failed')}, {s('open')} open | {s('hazardous')} / {s('misleading')} | {s('alarms')} | {max(r['worst_m'] for r in R):.0f} / {max(r['worst_healthy_m'] for r in R):.1f} |")
    s, q = T["second way"]["s"], T["second way"]; ratio = q["trusted"] / T["test L"]["trusted"]; met = lambda c: "met" if c else "**missed**"
    share = lambda w, a: 100 * s(w) / max(s(a), 1)
    L += ["", "| Mark | Result |", "|---|---|", f"| L4: 0 hazardous, 0 misleading | {s('hazardous')} / {s('misleading')}: {met(s('hazardous') + s('misleading') == 0)} |",
          f"| L5: matches taken over 10 m off at most 0.1 % of all and of the second way alone | all {s('wrong')} of {s('acc')} ({share('wrong', 'acc'):.3f} %), second way {s('wrong2')} of {s('acc2')} ({share('wrong2', 'acc2'):.3f} %): {met(share('wrong', 'acc') <= 0.1 and share('wrong2', 'acc2') <= 0.1)} |",
          f"| L6: trusted time at least 1.2 times test L | {q['trusted']:.1f} % against {T['test L']['trusted']:.1f} %, {ratio:.2f} times: {met(ratio >= 1.2)} |",
          f"| L7 (reported): search over 60 m off; L2 and L3 again | {q['far']:.1f} %; L2 {q['q']:+.1f} points: {met(q['q'] >= -5)}; L3 {s('trusted')} of {s('trusted') + s('failed')}: {met(s('trusted') >= 0.9 * (s('trusted') + s('failed')))} |"]
    L += ["", f"Not part of the mark (asked for by the main session): with the photos' local offset taken out (offsets.md, between kilometre middles), matches over 10 m off: all {s('wrongl')} of {s('acc')} ({share('wrongl', 'acc'):.3f} %), second way {s('wrong2l')} of {s('acc2')} ({share('wrong2l', 'acc2'):.3f} %)."]
    (OUT / "second.md").write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["fetch", "build", "fly", "offsets", "report", "report2"]); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--minutes", type=int, default=60); ap.add_argument("--only", nargs="+"); ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--second", action="store_true")
    a = ap.parse_args()
    if a.second:
        SECOND, HEIGHTS = True, (100,)
        FLIGHTS = Path(os.environ.get("LONG_FLIGHTS", OUT / "flights_second"))
    if a.what == "fly":
        J = [(h, n, a.minutes) for n in range(NUMBER) for h in HEIGHTS if a.only is None or f"{h}_{n:02d}" in a.only]
        J = [j for j in J if not (FLIGHTS / f"{j[0]}_{j[1]:02d}_{j[2]:02d}min.npz").exists()][:a.limit]
        with Pool(a.workers, maxtasksperchild=1) as pool:
            for name, how in pool.imap_unordered(fly, J, chunksize=1):
                print(name, how, flush=True)
        print("FLIGHTS FINISHED", flush=True)
    else:
        dict(fetch=fetch, build=build, offsets=offsets, report2=report2, report=lambda: report(a.workers))[a.what]()
