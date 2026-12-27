"""Flights of 30 to 120 minutes through round 12, open loop. Marks and words: results/long/PASS_MARKS.md, written before this file.

  sweep     no pictures: ext/height_ceiling.py's model (every match right) with speeds, leg lengths and clumps of matching ground.
  pictures  rendered flights inside the Veraval blocks, map check first, ground lock in a 90 s hover, then the path as planned.
Usage: python long_flight.py sweep|pictures [--workers 4] [--only NAME] ; python long_flight.py report (writes results/long/sweep.md, pictures.md)
"""
import argparse
import json
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OPENCV_FOR_THREADS_NUM"] = "1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE / "ext"), str(ROOT / "px4")]

import numpy as np                                                              # noqa: E402

OUT = ROOT / "results" / "long"
DT, AGL, NOISE_M, SEE_M, ALERT_M = 0.5, 100.0, 0.35, 60.0, 15.0
SPEEDS, LEGS_KM, GOOD, CLUMP_M, SEEDS = (5, 10, 15, 20), (0.5, 1, 3, 10), (20, 40, 60, 80, 100), (300, 1500), 3
MINUTES, SPACING_M, NLEGS = (30, 60, 90, 120), 300.0, 8
ARMS = dict(nohover=0.05, hover=0.0)                                            # VIO's constant velocity error, m/s
RECOVER_M, LOSS_MIN_S = 1500.0, 10.0


# ---------------------------------------------------------------- judging, the same for both parts
def losses(t, pl, dist_good):
    """(trusted again, failed, not counted) over one flight. dist_good: metres flown over good ground up to each frame."""
    ok = pl < ALERT_M; n, i, out = len(t), 0, [0, 0, 0]
    had = False
    while i < n:
        if ok[i]:
            had = True; i += 1; continue
        j = i
        while j < n and not ok[j]:
            j += 1
        if had and t[j - 1] - t[i] + DT >= LOSS_MIN_S:
            flown = dist_good[min(j, n - 1)] - dist_good[i]
            out[0 if j < n and flown <= RECOVER_M else 1 if flown > RECOVER_M else 2] += 1
        i = j
    return out


def judge(t, pl, err, alarm, dist_good):
    ok, n = pl < ALERT_M, len(t)
    q = lambda k: 100 * float(ok[n * (k - 1) // 4:n * k // 4].mean())
    a, f, c = losses(t, pl, dist_good)
    return dict(hours=n * DT / 3600, available=100 * float(ok.mean()), q2=q(2), q4=q(4), alarms=int(alarm.sum()), hazardous=int((ok & (err > ALERT_M)).sum()), misleading=int((err > pl).sum()),
                trusted=a, failed=f, open=c, worst_m=float(err.max()), worst_healthy_m=float(err[ok].max()) if ok.any() else 0.0, blind_s=float((err >= SEE_M).sum() * DT))


# ---------------------------------------------------------------- part 3: no pictures
def survey(speed, leg_m, seconds):
    """Legs to and fro, 300 m apart, joined by half circles, 8 legs and back the same way; positions every DT at exactly this speed."""
    xy, r = [], SPACING_M / 2
    for j in range(NLEGS):
        sign, y = (1 if j % 2 == 0 else -1), j * SPACING_M
        xy += [(q if sign > 0 else leg_m - q, y) for q in np.arange(0, leg_m, 1.0)]
        a = np.arange(0, math.pi, 1.0 / r)
        if j < NLEGS - 1:
            xy += [((leg_m if sign > 0 else 0) + sign * r * math.sin(b), y + r - r * math.cos(b)) for b in a]
    xy = np.array(xy); xy = np.concatenate([xy, xy[::-1][1:]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    at = np.arange(int(seconds / DT)) * DT * speed
    cyc = at % s[-1]
    p = np.column_stack([np.interp(cyc, s, xy[:, 0]), np.interp(cyc, s, xy[:, 1])])
    d = np.gradient(p, axis=0)
    return p, np.arctan2(d[:, 1], d[:, 0])


def ground_clumps(xy, share, clump_m, rng):
    """Matching ground in clumps about clump_m across: smoothed noise, cut so that exactly this share of the flown frames lies on it."""
    import cv2
    if share >= 100:
        return np.ones(len(xy), bool)
    cell = clump_m / 8.0
    lo = xy.min(0) - 2 * clump_m; w, h = (np.ceil((xy.max(0) + 2 * clump_m - lo) / cell)).astype(int) + 1
    f = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), clump_m / 4 / cell)
    q = ((xy - lo) / cell).astype(np.float32)
    v = cv2.remap(f, q[None, :, 0], q[None, :, 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)[0] if len(q) < 32000 else np.concatenate(
        [cv2.remap(f, q[None, i:i + 30000, 0], q[None, i:i + 30000, 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)[0] for i in range(0, len(q), 30000)])
    return v <= np.percentile(v, share)


def fly_sweep(job):
    import replay_flight as rf
    import attitude
    speed, leg, share, clump, seed, arm = job
    rng = np.random.default_rng([20261224, speed, int(10 * leg), share, clump, seed])
    xy, yaw = survey(speed, 1000.0 * leg, 60 * MINUTES[-1])
    n = len(xy); t = np.arange(n) * DT
    ground = ground_clumps(xy, share, clump, rng)
    err_att = rf.persistent_errors(t, rng)
    odo = rf.s1_odometry(t, np.column_stack([xy, np.full(n, AGL)]), rng, bias_mps=ARMS[arm])
    flt = rf.make_filter(xy[0] + rng.normal(0, 2, 2), 3.0, dict(map_bias_bound_m=4.0, status="measured"))
    dz, pl, e, alarm = rf.BARO_BIAS_M, np.zeros(n), np.zeros(n), np.zeros(n, bool)
    noise = rng.normal(0, NOISE_M, (n, 2))
    bore = lambda q, h: attitude.boresight(q)[:2] * h / -attitude.boresight(q)[2]
    for i in range(n):
        r = rf.rot_z(yaw[i])
        r_est = rf.rot_z(err_att[i][2]) @ r @ rf.rot_x(err_att[i][0]) @ rf.rot_y(err_att[i][1])
        p = flt.predict_xy(odo[i][0], odo[i][1])
        f = dict(t=t[i], odo_x=odo[i][0], odo_y=odo[i][1])
        if ground[i] and math.hypot(p[0] - xy[i][0], p[1] - xy[i][1]) < SEE_M:
            z = xy[i] + bore(r, AGL) - bore(r_est, AGL + dz) + noise[i]
            f.update(v2_reason="", v2_est_x=z[0], v2_est_y=z[1], v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        else:
            f.update(v2_reason="no_texture", v2_est_x=None, v2_est_y=None, v2_raw_std=None, v2_ncc_best=None, v2_ncc_second=None, v2_ncc_margin=None, v2_agree_m=None)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, AGL + dz).ravel().tolist()))
        o = flt.step(f)
        pl[i], e[i], alarm[i] = o["pl"], math.hypot(o["est_x"] - xy[i][0], o["est_y"] - xy[i][1]), o["reason"] == "anchor_alarm"
    dist_good = np.cumsum(np.where(ground, speed * DT, 0.0))
    out = []
    for m in MINUTES:
        k = int(60 * m / DT)
        out.append(dict(arm=arm, speed=speed, leg_km=leg, good=share, clump_m=clump, seed=seed, minutes=m, **judge(t[:k], pl[:k], e[:k], alarm[:k], dist_good[:k])))
    bad = np.flatnonzero(e > pl)
    if len(bad):
        out[-1]["misleading_frames"] = [dict(t=float(t[i]), err=round(float(e[i]), 1), pl=round(float(pl[i]), 1), on_good=bool(ground[i]), alarms_before=int(alarm[:i].sum())) for i in bad[:: max(1, len(bad) // 5)][:6]]
    return out


def sweep_jobs():
    return [(s, l, g, c, k, a) for a in ARMS for s in SPEEDS for l in LEGS_KM for g in GOOD for c in (CLUMP_M if g < 100 else CLUMP_M[:1]) for k in range(SEEDS)]


def sweep(workers):
    OUT.mkdir(parents=True, exist_ok=True); p, t0 = OUT / "sweep.jsonl", time.time()
    done = {(r["speed"], r["leg_km"], r["good"], r["clump_m"], r["seed"], r["arm"]) for r in map(json.loads, p.read_text().splitlines())} if p.exists() else set()
    J = [j for j in sweep_jobs() if j not in done]
    print(f"{len(J)} flights to fly", flush=True)
    with Pool(workers) as pool, p.open("a") as f:
        for i, rows in enumerate(pool.imap_unordered(fly_sweep, J, chunksize=1)):
            f.write("".join(json.dumps(r) + "\n" for r in rows)); f.flush()
            if i % 100 == 99:
                print(f"{i + 1} flights, {(time.time() - t0) / 60:.0f} min", flush=True)
    print(f"SWEEP FINISHED, {(time.time() - t0) / 60:.0f} min", flush=True)


# ---------------------------------------------------------------- part 4: with pictures
PIC = OUT / "flights"
HOVER_S, INSET_M, ROWS, WIND_MAX = 90.0, 210.0, 8, 5.0


def picture_jobs():
    """24 flights: 4 blocks x 3 pairs of dates x 2 speeds; 60 minutes where the three indices add to an even number."""
    import india
    s = india.SITES["veraval"]
    return [(b, mp, cam, v, 60 if (bi + pi + vi) % 2 == 0 else 30, 7000 + 100 * bi + 10 * pi + vi)
            for bi, b in enumerate(s["blocks"]) for pi, (mp, cam) in enumerate(s["pairs"]) for vi, v in enumerate((5, 10))]


def build_block(block):
    """One folder per pair of dates covering the whole 1536 m block at 0.6 m, as india.build writes its windows; the map check of each, the worst of the four windows."""
    import cv2
    import india
    import india_mapcheck as mc
    from india_maps import window
    s = india.SITES["veraval"]; e0, n0 = s["blocks"][block]; n1 = n0 + 3 * india.N; res, n = 0.6, int(india.BLOCK_M / 0.6)
    im, _ = india.block_images("veraval", block)
    dem = india.ground_height(s["zone"], e0, n1, res, n); c = ((np.arange(n) + 0.5) * res - 0.5).astype(np.float32); U, V = np.meshgrid(c, c)
    cut = {d: np.clip(np.round(cv2.remap(g, U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)), 0, 255).astype(np.uint8) for d, g in im.items()}
    for mp, cam in s["pairs"]:
        name = f"{block}_{mp}_{cam}"; d = work() / name; d.mkdir(parents=True, exist_ok=True)
        for role, q in (("world", cam), ("map", mp)):
            cv2.imwrite(str(d / f"{role}.png"), np.dstack([cut[q]] * 3 + [np.full((n, n), 255, np.uint8)]))
        np.save(d / "dem_m.npy", dem)
        man = dict(name=name, terrain="india", split=s["split"], res_m=res, size_px=n, top_left_utm=[e0, n1], epsg=32600 + int(s["zone"][:2]), files=dict(world=dict(item=s["dates"][cam]), map=dict(item=s["dates"][mp])))
        (d / "manifest.json").write_text(json.dumps(man))
        W = [mc.check(window(im[mp], ox, oy), [window(im[q], ox, oy) for q in im if q not in (mp, cam)]) for ox, oy in india.windows(100)]
        status = "certified" if all(w["status"] == "certified" for w in W) else "refused"
        (d / "certificate.json").write_text(json.dumps(dict(status=status, map_bias_bound_m=max(w["map_bias_bound_m"] for w in W), pairs=[], method=dict(tile_px=416, grid=4), windows=W)))


def work():
    return ROOT / "data" / "swarm_work" / "long"


def plan(speed, seconds, rng):
    """(position, velocity, acceleration) every DT: a hover, then rows to and fro over the block with half circles, and back the same way."""
    size = 1536.0; lo, hi = INSET_M, size - INSET_M; gap = (hi - lo) / (ROWS - 1); r = gap / 2; xy = []
    for j in range(ROWS):
        sign, y = (1 if j % 2 == 0 else -1), lo + j * gap
        xy += [(q if sign > 0 else lo + hi - q, y) for q in np.arange(lo, hi, 1.0)]
        if j < ROWS - 1:
            xy += [((hi if sign > 0 else lo) + sign * r * math.sin(b), y + r - r * math.cos(b)) for b in np.arange(0, math.pi, 1.0 / r)]
    xy = np.array(xy)
    if rng.random() < 0.5:
        xy = xy[:, ::-1]
    xy = np.concatenate([xy, xy[::-1][1:]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    t = np.arange(int(seconds / DT)) * DT
    move = np.maximum(t - HOVER_S, 0.0)
    # out and back: stop at each end of the path, 1 m/s2 up to speed and down again (reversing in one frame needs a tilt of up to 62 deg)
    half, ta = s[-1] / 2, speed / 1.0; T = half / speed + ta
    k, u = np.divmod(move, T); u = np.minimum(u, T - u)                          # u: time from the nearer stop
    near = np.where(u < ta, 0.5 * u ** 2, speed * (u - ta / 2))
    cyc = k % 2 * half + np.where(move % T < T / 2, near, half - near)
    p = np.column_stack([np.interp(cyc, s, xy[:, 0]), np.interp(cyc, s, xy[:, 1])])
    v = np.gradient(p, DT, axis=0); a = np.gradient(v, DT, axis=0)
    return t, p, v, a


def fly_pictures(job):
    import cv2
    cv2.setNumThreads(1)
    import chain
    import flight
    import frontend
    import replay_flight as rf
    import sites
    from frames import attitude_from_thrust
    from gates import stage1
    from ground_lock import GroundLock
    from online import NAME, OnlineFilter

    block, mp, cam, speed, minutes, seed = job
    name = f"{block}_{mp}_{cam}_{speed:02d}ms_{minutes}min"
    if (PIC / f"{name}.npz").exists():
        return name, "already flown"
    sites.SITES_DIR = frontend.SITES_DIR = work()
    site = sites.GauntletSite(f"{block}_{mp}_{cam}")
    map_info = json.loads((work() / f"{block}_{mp}_{cam}" / "certificate.json").read_text())
    map_info = {q: map_info[q] for q in ("status", "map_bias_bound_m")}
    r = [np.random.default_rng([20261224, seed, k]) for k in range(6)]
    t, p, v, a = plan(speed, 60 * minutes, r[0]); n = len(t)
    wd, ws = r[0].uniform(0, 2 * math.pi), r[0].uniform(0, WIND_MAX); wind = ws * np.array([math.cos(wd), math.sin(wd)])
    init_err, yaw = r[0].normal(0, 2.0, 2), r[0].uniform(-math.pi, math.pi)
    alt = float(site.world_dem.data.max()) + AGL

    class Open(flight.Flight):
        """flight.Flight's ground lock and renavigation, without PX4: the path is flown as planned."""

        def __init__(self):
            self.site, self.lock, self.map_info = site, GroundLock(), map_info
            self.vio_xy = self.odo = None; self.past, self.gap, self.frames, self.renav = [], [], [], []
            self.vio_err, self.phase = np.zeros(2), "hold"
            self.Filter, self.strips = OnlineFilter, None                     # flight.Flight names its filter class since round 14

    o_ = Open()
    camera, sensors = chain.Camera(site, r[1]), chain.Sensors(r[2], frames=n)
    vio = chain.Vio(rf._Grid, r[3], bias_mps=0.05)
    front = chain.FrontEnd(site)
    o_.info_filter = dict(init_xy=(p[0] + init_err).tolist())
    o_.filter = OnlineFilter(p[0] + init_err, 3.0, map_info)
    cols = {q: np.zeros(n, np.float32) for q in ("est_x", "est_y", "pl", "fix_x", "fix_y", "good", "used", "locked")}
    why, t0 = [], time.time()
    for i in range(n):
        moving = math.hypot(*v[i][:2]) > 0.05
        if moving:
            yaw = math.atan2(v[i][1], v[i][0])
        force = np.array([a[i][0], a[i][1], 9.81]) + 0.3 * np.array([v[i][0] - wind[0], v[i][1] - wind[1], 0.0])
        att = attitude_from_thrust(force, yaw)
        pos = np.array([p[i][0], p[i][1], alt])
        img = camera.shoot(pos, att)
        z_baro, r_est = sensors.read(i, pos, att)
        vio.step(DT if i else 0.0, pos, np.array([v[i][0], v[i][1], 0.0]))
        ox, oy = vio.frame_odo()
        o_.phase = "hold" if t[i] < HOVER_S else "survey"
        ox, oy, locked = (lambda xy, l: (*xy, l))(*o_.ground_lock(t[i], img, r_est, z_baro, ox, oy))
        prior = o_.filter.predict_xy(ox, oy)
        f = dict(front.fix(img, np.array([prior[0], prior[1], z_baro]), r_est), t=float(t[i]), odo_x=ox, odo_y=oy, odo_locked=locked)
        o = o_.filter.step(f)
        o_.past.append((f, o_.odo_step)); o_.frames.append(dict(t=float(t[i]), pl=o["pl"]))
        good = False
        if o["pl"] >= ALERT_M:                                                   # in a loss: is this good ground? Match again from the true position
            g = front.fix(img, np.array([pos[0], pos[1], z_baro]), r_est)
            good = stage1(g, frontend.V2)[0]
        fx = f["v2_est_x"]
        for q, val in (("est_x", o["est_x"]), ("est_y", o["est_y"]), ("pl", o["pl"]), ("fix_x", math.nan if fx is None else fx), ("fix_y", math.nan if fx is None else f["v2_est_y"]),
                       ("good", good), ("used", o["used"]), ("locked", locked)):
            cols[q][i] = val
        why.append(o["reason"] or "")
    PIC.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PIC / f"{name}.npz", t=t.astype(np.float32), true_x=p[:, 0].astype(np.float32), true_y=p[:, 1].astype(np.float32), reason=np.array(why), **cols)
    (PIC / f"{name}.json").write_text(json.dumps(dict(block=block, map=mp, camera=cam, speed=speed, minutes=minutes, seed=seed, map_info=map_info, navigator=NAME, wind_mps=ws,
                                                      vio_error_learned=[float(q) for q in o_.vio_err], lock_s=float(o_.lock.locked_s), wall_s=time.time() - t0)))
    return name, f"{time.time() - t0:.0f} s"


def pictures(workers, only):
    import india
    J = [j for j in picture_jobs() if only is None or only in f"{j[0]}_{j[1]}_{j[2]}_{j[3]:02d}ms"]
    todo = [b for b in india.SITES["veraval"]["blocks"] if any(j[0] == b and not (PIC / f"{j[0]}_{j[1]}_{j[2]}_{j[3]:02d}ms_{j[4]}min.npz").exists() for j in J)]
    with Pool(min(workers, 2)) as pool:
        pool.map(build_block, todo, chunksize=1)
    with Pool(workers, maxtasksperchild=1) as pool:
        for name, how in pool.imap_unordered(fly_pictures, sorted(J, key=lambda j: -j[4]), chunksize=1):
            print(name, how, flush=True)
    print("PICTURES FINISHED", flush=True)


# ---------------------------------------------------------------- report
def mean(R, k):
    return float(np.mean([r[k] for r in R]))


def line(label, R):
    h = sum(r["hours"] for r in R); tr, fa = sum(r["trusted"] for r in R), sum(r["failed"] for r in R)
    return (f"| {label} | {len(R)} | {h:.1f} | {mean(R, 'available'):.1f} | {mean(R, 'q2'):.1f} / {mean(R, 'q4'):.1f} | {sum(r['hazardous'] for r in R)} / {sum(r['misleading'] for r in R)} | "
            f"{sum(r['alarms'] for r in R)} ({sum(r['alarms'] for r in R) / h:.2f}) | {tr} of {tr + fa} ({100 * tr / max(tr + fa, 1):.0f} %), {sum(r['open'] for r in R)} open | {max(r['worst_m'] for r in R):.0f} |")


HEAD = "| Group | Flights | Hours | Available % | Quarter 2 / 4 % | Hazardous / misleading | Alarms (per hour) | Trusted again within 1.5 km | Worst error m |\n|---|---|---|---|---|---|---|---|---|"


def verdict(R):
    h10 = [r for r in R if r["speed"] == 10]; tr, fa = sum(r["trusted"] for r in R), sum(r["failed"] for r in R)
    hz, ms, al = sum(r["hazardous"] for r in R), sum(r["misleading"] for r in R), sum(r["alarms"] for r in h10) / max(sum(r["hours"] for r in h10), 1e-9)
    met = lambda c: "met" if c else "**missed**"
    drop = {m: mean([r for r in R if r["minutes"] == m], "q4") - mean([r for r in R if r["minutes"] == m], "q2") for m in sorted({r["minutes"] for r in R})}
    return [f"- L1 hazardous {hz}: {met(hz == 0)}", f"- L2 misleading {ms}: {'met' if ms == 0 else 'to be explained'}", f"- L3 false alarms at 10 m/s {al:.2f} per hour: {met(al <= 1)}",
            f"- L4 trusted again {tr} of {tr + fa}: {met(tr >= 0.9 * (tr + fa))}" + ("" if tr + fa else " (no loss to judge)"),
            "- L5 quarter 4 minus quarter 2, points: " + ", ".join(f"{m} min {d:+.1f}" for m, d in drop.items()) + f": {met(min(drop.values()) >= -5)}"]


def report():
    p = OUT / "sweep.jsonl"
    if p.exists():
        R = [json.loads(q) for q in p.read_text().splitlines()]
        n = len(R) // len(MINUTES)
        L = ["# Long flights without pictures", "", f"{n} of {len(sweep_jobs())} flights of 120 minutes; every match right; see PASS_MARKS.md. Each flight counts once per duration it contains."]
        for arm in ARMS:
            A = [r for r in R if r["arm"] == arm]; long_ = [r for r in A if r["minutes"] == 120]
            if not A:
                continue
            L += ["", f"## Arm `{arm}` (VIO velocity error {ARMS[arm]:g} m/s)", "", "Marks (L1, L2, L3, L4 on the 120-minute flights; L5 on each duration):", ""]
            v = verdict(A); v4 = verdict(long_); L += v4[:4] + v[4:]
            L += ["", HEAD] + [line(f"{m} min", [r for r in A if r["minutes"] == m]) for m in MINUTES]
            for k, title, unit in (("speed", "speed", "m/s"), ("leg_km", "legs", "km"), ("good", "good ground", "%"), ("clump_m", "clumps", "m")):
                L += [line(f"120 min, {title} {x:g} {unit}", [r for r in long_ if r[k] == x]) for x in sorted({r[k] for r in long_})]
            mis = [r for r in long_ if r.get("misleading_frames")]
            if mis:
                L += ["", "Flights with misleading outputs:"] + [f"- {r['speed']} m/s, {r['leg_km']:g} km, {r['good']} % good, clumps {r['clump_m']} m, seed {r['seed']}: {r['misleading']} frames; e.g. {r['misleading_frames'][:3]}" for r in mis]
        (OUT / "sweep.md").write_text("\n".join(L) + "\n"); print("\n".join(L[:60]))
    F = sorted(PIC.glob("*.npz"))
    if F:
        R = []
        for q in F:
            m, z = json.loads(q.with_suffix(".json").read_text()), np.load(q)
            t, pl = z["t"].astype(float), z["pl"].astype(float)
            err = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]).astype(float)
            step = np.concatenate([[0], np.hypot(np.diff(z["true_x"]), np.diff(z["true_y"]))])
            k = judge(t, pl, err, z["reason"] == "anchor_alarm", np.cumsum(step * z["good"]))
            wrong = np.hypot(z["fix_x"] - z["true_x"], z["fix_y"] - z["true_y"])
            bad = np.flatnonzero(err > pl)
            cause = ""
            if len(bad):
                i = bad[0]; u = z["used"][max(0, i - 240):i + 1].astype(bool); near = wrong[max(0, i - 240):i + 1][u]
                cause = f"first at {t[i]:.0f} s: error {err[i]:.1f} m, level {pl[i]:.1f} m; used matches in the 2 min before were off by {np.median(near):.1f} m (median of {u.sum()})" if len(near) else f"first at {t[i]:.0f} s with no match used in the 2 min before"
            R.append(dict(name=q.stem, speed=m["speed"], minutes=m["minutes"], block=m["block"], bound=m["map_info"]["map_bias_bound_m"], status=m["map_info"]["status"],
                          fixes=100 * float(z["used"].mean()), match_off=float(np.nanmedian(wrong)) if np.isfinite(wrong).any() else math.nan, cause=cause, learned=float(np.hypot(*m["vio_error_learned"])), **k))
        L = ["# Long flights with pictures, Veraval", "", f"{len(R)} of 24 flights.", "", "Marks:", ""] + verdict(R) + ["", HEAD] + [line(f"{m} min", [r for r in R if r["minutes"] == m]) for m in (30, 60)]
        L += [line(f"{s} m/s", [r for r in R if r["speed"] == s]) for s in (5, 10)] + [line(b, [r for r in R if r["block"] == b]) for b in sorted({r["block"] for r in R})] + [line("all", R)]
        L += ["", "| Flight | Map check, bound m | Available % | Fixes used % | Matches off, median m | Hazardous / misleading | Alarms | Worst / worst healthy m | Cause |", "|---|---|---|---|---|---|---|---|---|"]
        L += [f"| {r['name']} | {r['status']}, {r['bound']:.1f} | {r['available']:.1f} | {r['fixes']:.0f} | {r['match_off']:.1f} | {r['hazardous']} / {r['misleading']} | {r['alarms']} | {r['worst_m']:.1f} / {r['worst_healthy_m']:.1f} | {r['cause']} |" for r in R]
        (OUT / "pictures.md").write_text("\n".join(L) + "\n"); print("\n".join(L[:20]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["sweep", "pictures", "report"]); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--only")
    a = ap.parse_args()
    sweep(a.workers) if a.what == "sweep" else pictures(a.workers, a.only) if a.what == "pictures" else report()
