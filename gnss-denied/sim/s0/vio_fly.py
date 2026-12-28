"""Flights over Indian photos with today's motion sensing (pic_odo.py) and the new one (vio.py) side by side: the same way, weather, pictures and sensor errors, each with its own navigator (matcher and px4/online.OnlineFilter). Today's part is india_live.fly line for line and must give the stored
flights again (vio_score.py checks it). The new one sees one more picture between two of today's, i.e. 4 a second.
A third motion filter, without navigator, starts with the compass's error in its heading instead of aligned. From it, gaps are measured: every 5 s a copy flies on for 20 s without camera, with gyro, accelerometer, barometer and compass only.
Practice blocks only (VER-1, VER-2, VER-4).
Usage: python vio_fly.py LEVEL --blocks VER-1 VER-2 VER-4 [--most 3] [--off] [--first N]"""
import argparse
import copy
import json
import math
import time
from multiprocessing import Pool

import india_live as L                                                           # first: work folders
import cv2
import numpy as np

import frontend
import imu
import india
import sites
import vio

R, H = L.R, L.H; OUT, BLOCKS = india.ROOT / "results" / "motion" / "practice", ("VER-1", "VER-2", "VER-4"); GAPS_S, EVERY_S, FROM_S = (4, 10, 20), 5, 15
OFF = {"map": 60, "motion": 15, "camera": 15, "imu": 1e9}                        # source switched off at 0.4 of the flight, for so many seconds


class Nav:
    """A navigator behind one odometry."""

    def __init__(self, site, name, xy, info):
        self.front, self.f, self.rows, self.why = R.chain.FrontEnd(site), R.OnlineFilter(xy, R.START_SIGMA_M, info), [], []; self.front.ground = R.chain.StableGround(name)

    def fork(self):
        n = copy.copy(self); n.f, n.rows, n.why = copy.deepcopy(self.f), [], []; return n

    def tick(self, x, odo, lost, img, z, r, blind=False):
        p = self.f.predict_xy(*odo, x, lost); g = dict(self.front.fix(img, np.array([*p, z]), r), t=float(x), odo_x=float(odo[0]), odo_y=float(odo[1]), **({"odo_lost": True} if lost else {}))
        if blind:
            g.update(v2_reason="no_picture", v2_est_x=None, v2_est_y=None)
        o = self.f.step(g); self.rows.append([x, o["est_x"], o["est_y"], o["pl"], o["used"], *odo, int(lost), R.stage1(g, R.nav_system.GATES)[0], *(math.nan if g.get(c) in (None, "") else float(g[c]) for c in R.COLS[15:-3])]); self.why.append(g["v2_reason"])


def fly(a):
    name, k, level, first, off = a; cv2.setNumThreads(1); q = L.draw(level, k); site = R.GauntletSite(name); rng = np.random.default_rng([R.SEED, 7, k]); R.gauntlet._cache.clear(); re = R.realism; dt = 1 / R.RATE
    p = H.height.follow_terrain(india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED, k]), 0.0), site.world_dem, 100.0); spec = dict(re.SPEC, **{x: v for x, v in q.items() if x in R.PICTURE}); clear = spec["visibility_km"]
    loop = re.WeatherLoop(p, spec, k); T = min(loop.period_s, R.LONGEST_S); t = np.arange(0.0, T, dt)[:first]; re._now.clear(); re._now.update(spec=spec, k=k, log=[], loop=loop)
    info = json.loads((H.WORK / "sites" / name / "certificate.json").read_text()); cam = R.Camera(); err = R.attitude.persistent_errors(t, rng); P = np.array([loop._state(x)[0] for x in t]); xy0 = P[0, :2] + rng.normal(0, R.START_M, 2); delay = q.get("delay_ms", 0.0) / 1000
    old, eye, odo, last, lost, steps = Nav(site, name, xy0, info), L.PictureOdometry(cam), P[0, :2].copy(), np.zeros(2), False, []
    # the new one: own random numbers, so that today's keep their order
    g = np.random.default_rng([R.SEED, 21, k]); tt, PP, VV, RR, turn, push = imu.perfect(loop, float(t[-1]) + max(GAPS_S)); turn, push = imu.measured(turn, push, q["turn_deg_min"], g); N = imu.HZ // int(R.RATE); tilt0 = R.rot_x(err[0, 0]) @ R.rot_y(err[0, 1]); z0 = P[0, 2] + R.BARO_BIAS_M; v0 = VV[0] + g.normal(0, vio.START["vel"], 3)
    new, m = Nav(site, name, xy0, info), vio.Motion(cam, [*P[0, :2], z0], v0, RR[0] @ tilt0); c = vio.Motion(cam, [*P[0, :2], z0], v0, R.rot_z(err[0, 2]) @ RR[0] @ tilt0, dict(by_compass=True)); note, gaps, forks = [], [], {}; there = lambda n, w: lambda x, y: site.map_dem.sample(np.asarray(n[0] + x, np.float32), np.asarray(n[1] + y, np.float32))
    start = int(0.4 * len(t))

    def shoot(x, jitter, rand):
        shot = max(0.0, x - delay + jitter); c0, _, r0 = loop.state(shot); spec["visibility_km"] = L.sight(q, x, T, clear); img, ri = re.render_frame(site.world_tex, site.world_dem, cam, c0, r0, rng=rand, step_m=R.REAL_RAY_STEP_M); assert ri["max_abs_residual_m"] < 0.01; return img, c0

    for i, x in enumerate(t):
        dz = R.BARO_BIAS_M + rng.normal(0, R.BARO_SIGMA_M) + q.get("baro_drift_m", 0.0) * math.sin(2 * math.pi * x / 300 + q["phase"]); drift = math.radians(q["turn_deg_min"]) / 60 * x; r = loop._state(x)[2]; tilt = R.rot_x(err[i, 0]) @ R.rot_y(err[i, 1])
        img, c0 = shoot(x, rng.normal(0, 0.002) if delay else 0.0, rng); z = P[i, 2] + dz; r_est = R.rot_z(err[i, 2]) @ r @ tilt; yaw = math.atan2(r[1, 0], r[0, 0]) + err[i, 2]
        here = old.f.predict_xy(*odo, x, lost); d = eye.step(img, R.rot_z(drift) @ r @ tilt, z - float(site.map_dem.sample(np.array([here[0]], np.float32), np.array([here[1]], np.float32))[0])); lost = d is None; last = last if lost else d; odo = odo + last
        old.tick(x, odo, lost, img, z, r_est); steps.append([*(P[i, :2] - P[i - 1, :2] if i else np.zeros(2)), *eye.v, *(eye.log[-1] if eye.log else (0, 0))])
        at = new.f.predict_xy(*m.p[:2], x, m.lost)
        for f in (m, c):
            f.height(z); f.heading(yaw); f.picture(img, there(at, 0))
        new.tick(x, m.p[:2].copy(), m.lost, img, z, r_est)
        if off and i == start:
            forks = {(w, s): dict(nav=n.fork(), m=copy.deepcopy(m), eye=copy.deepcopy(eye), odo=odo.copy(), last=last.copy()) for w in OFF for s, n in (("old", old), ("new", new)) if (w, s) != ("imu", "old")}
        for (w, s), F in forks.items() if i > start else ():
            gone = x - t[start] <= OFF[w]; blind = gone and w in ("map", "camera", "imu"); dark = gone and w in ("motion", "camera")
            if s == "old":
                h = F["nav"].f.predict_xy(*F["odo"], x, dark); d = None if dark else F["eye"].step(img, R.rot_z(drift) @ r @ tilt, z - float(site.map_dem.sample(np.array([h[0]], np.float32), np.array([h[1]], np.float32))[0])); F["last"] = F["last"] if d is None else d; F["odo"] = F["odo"] + F["last"]; F["nav"].tick(x, F["odo"], d is None, img, z, r_est, blind)
            else:
                f = F["m"]; out = w == "imu"; f.height(z); f.heading(yaw)
                if dark:
                    f.old = None                                                 # no pair over the dark
                elif not out:
                    f.picture(img, there(F["nav"].f.predict_xy(*f.p[:2], x, f.lost), 0))
                F["nav"].tick(x, f.p[:2].copy(), f.lost or out, img, z, r_est, blind)
        s, e = i * N, (i + 1) * N; note.append([*m.p, *m.v, *m.doubt(), int(m.lost), *(m.log[-1][:2] if m.log else (0, 0)), *c.p, *c.v, *c.doubt(), int(c.lost), *PP[s], *VV[s], math.atan2(*c.r[1::-1, 0]) - math.atan2(*RR[s][1::-1, 0]), c.compass + c.stays, err[i, 2], m.scale, m.delay, m.restarts, m.rough])
        if x >= FROM_S and x % EVERY_S == 0 and not c.lost and i > 6:
            f = copy.copy(c); f.P = c.P.copy(); f.old = None; f.P[0:3] = 0; f.P[:, 0:3] = 0; f.p = c.p.copy(); p0 = f.p[:2].copy(); a0 = (note[-1][28] + math.pi) % (2 * math.pi) - math.pi; v_old = (np.array([r_[5:7] for r_ in old.rows[-3:-2]]) - np.array([r_[5:7] for r_ in old.rows[-7:-6]]))[0] / 2; line = [x]
            for n in range(max(GAPS_S) * imu.HZ):
                f.imu(turn[s + n], push[s + n], 1 / imu.HZ); w = s + n + 1
                if w % N == 0 and w // N < len(t):
                    f.heading(math.atan2(RR[w][1, 0], RR[w][0, 0]) + err[w // N, 2])
                if (n + 1) % imu.HZ == 0 and (n + 1) // imu.HZ in GAPS_S:
                    G = (n + 1) / imu.HZ; true = PP[w, :2] - PP[s, :2]; way = f.p[:2] - p0; cs, sn = math.cos(-a0), math.sin(-a0); known = np.array([cs * way[0] - sn * way[1], sn * way[0] + cs * way[1]]); D = f.P[0:2, 0:2]; C = f.P[np.ix_([0, 1], [8])]; course = np.unwrap(np.arctan2(VV[s:w + 1, 1], VV[s:w + 1, 0]))
                    line += [G, *(way - true), *(known - true), math.sqrt(np.linalg.eigvalsh(D).max()), math.sqrt(max(0.0, np.linalg.eigvalsh(D - C @ C.T / f.P[8, 8]).max())), *(v_old * G - true), math.degrees(np.ptp(course)) / G, float(np.hypot(*true))]
            gaps.append(line)
        if i + 1 < len(t):
            for n in range(s, e):
                if n == s + N // 2:
                    img, _ = shoot(x + dt / 2, g.normal(0, 0.002) if delay else 0.0, g); at = new.f.s[0:2] + m.p[:2] - (new.rows[-1][5:7])
                    for f in (m, c):
                        f.picture(img, there(at, 0))
                    for (w, sy), F in forks.items() if i > start else ():
                        if sy == "new" and w != "imu" and not (w in ("motion", "camera") and x + dt / 2 - t[start] <= OFF[w]):
                            F["m"].picture(img, there(F["nav"].f.s[0:2] + F["m"].p[:2] - F["nav"].rows[-1][5:7] if F["nav"].rows else at, 0))
                m.imu(turn[n], push[n], 1 / imu.HZ); c.imu(turn[n], push[n], 1 / imu.HZ)
                for (w, sy), F in forks.items():
                    if sy == "new":
                        F["m"].imu(turn[n], push[n], 1 / imu.HZ)
    out = dict(true=np.c_[t, P[:, :2]], old=np.array(old.rows), old_why=np.array(old.why), new=np.array(new.rows), new_why=np.array(new.why), steps=np.array(steps), note=np.array(note), gaps=np.array(gaps), **{f"off_{w}_{s}": np.array(F["nav"].rows) for (w, s), F in forks.items()}); return dict(name=name, k=k, level=level, draws=q, speed_mps=loop.speed, seconds=float(t[-1])), out


def build(tag, blocks, most):
    H.WORK = india.WORK.parent / f"swarm_work_motion_{tag}"; sites.SITES_DIR = frontend.SITES_DIR = H.WORK / "sites"; india.SITES.update(H.SETS["dev"]); shift = R.offsets(); return {b: [j for j in H.build("veraval", b, 100)[0] if shift.get((b, *j[0].split("_")[1:3]), 9.9) <= R.LIMIT_M][:most] for b in blocks}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("level", choices=L.NAMES); ap.add_argument("--blocks", nargs="+", default=BLOCKS, choices=BLOCKS); ap.add_argument("--most", type=int, default=3); ap.add_argument("--first", type=int); ap.add_argument("--off", action="store_true"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", default=""); a = ap.parse_args(); t0 = time.time()
    J = build(a.level, a.blocks, a.most); d = OUT / (a.out or a.level); d.mkdir(parents=True, exist_ok=True)
    with Pool(a.workers) as pool:
        for w, o in pool.imap_unordered(fly, [(j[0], j[1], a.level, a.first, a.off) for b in a.blocks for j in J[b]], chunksize=1):
            np.savez_compressed(d / f"{w['name']}.npz", **o); (d / f"{w['name']}.json").write_text(json.dumps(w)); print(w["name"], f"{time.time() - t0:.0f} s", flush=True)
