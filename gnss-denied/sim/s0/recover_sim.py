"""Losses in simulation (marks W2 to W6 of results/recovery/PASS_MARKS.md): the filter starts 100 to 300 m off and has to find its way back.

The dev flights' stored pictures are matched again wherever the filter looks: single matches within 60 m of ITS position (matcher_v2, matcher_struct, front end as they are), wide strips (recover.py)
while its doubt is larger than that. The flights are closed loops, flown three laps with the odometry drifting on. Same persistent attitude error and terrain levelling as the exam's flights.
Usage: python recover_sim.py check | lost | offmap | attack   --patches DIR --ground DIR --out FILE.json [--loops 0 3] [--forms S1 none] [--workers 4]"""
import argparse
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "px4"))
import attitude
import evaluate_gauntlet as eg
import nav_system as nav
import online
import recover
import way_back
from evaluate_v2 import load
from frames import rot_x, rot_y, rot_z
from frontend import V2, StableGround, fuse
from gates import stage1
from matcher_struct import edge_channels, match_struct
from matcher_v2 import lcn, match_v2
from relevel import relevel
from run_s0 import ODO_YAW_DRIFT_RAD_PER_S
from seq_ground import HeldStill
from seq_surfaces import LCN_M, SRC, dev_sites, ncc_surface
from sites import GauntletSite
from trajectory import Loop, LoopParams

WAY = ("found", "home")
LAPS, RAD, STEP = 3, 100, 6.0                                                     # RAD: 60 m in map pixels, as navfix
V2F = ["v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m"]
_site = {}


def site_data(name):
    if name not in _site:
        s = GauntletSite(name); g = s.map_tex.data * np.float32(255.0); _site[name] = (s, g, recover.map_features(g), StableGround(name))
    return _site[name]


def levelling(c, centre, half, dem, ax, ay, grid=5):
    """seq_surfaces.relevel_shift with its own axis for east and north."""
    z = float(c[2]); k = np.linspace(-1, 1, 2 * grid + 1)[1::2] * half; gx, gy = np.meshgrid(centre[0] + k, centre[1] + k); x = np.stack([gx.ravel(), gy.ravel()], 1)
    before = dem.sample(x[:, 0], x[:, 1]).astype(float); w = (x - np.asarray(c[:2])) / (z - before)[:, None]; sx, sy = np.meshgrid(ax, ay); dx, dy = np.zeros(sx.shape), np.zeros(sx.shape)
    for (px, py), (wx, wy) in zip(x, w):
        a = z - dem.sample((px + sx).astype(np.float32), (py + sy).astype(np.float32)).astype(float); dx += px - wx * a; dy += py - wy * a
    return (dx / len(x) - c[0]).astype(np.float32), (dy / len(x) - c[1]).astype(np.float32)


class Flight:
    def __init__(self, site, k, patches, other=None):
        self.site, self.k = site, k; loop = f"loop{k:03d}"; self.rows = load(eg.GAUNTLET / site / loop / "frames.csv"); self.z = np.load(Path(patches) / site / f"{loop}.npz"); self.data = self.z["data"]
        self.off, self.n, self.rc, self.cc, self.c, self.r = (self.z[q] for q in ("off", "n", "rc", "cc", "c_est", "r_est")); self.s = site_data(site)[0]; self.map = site_data(other or site); self.other = other
        lp = Loop(LoopParams(**json.loads((SRC / site / loop / "metrics.json").read_text())["loop"]["params"])); T = [q["t"] for q in self.rows]; err = attitude.persistent_errors(T, np.random.default_rng([2718, k, len(site), 0]), const_share=0.5, tau_s=60.0, scale=1.0)
        self.R = [rot_z(e[2]) @ lp.state(t)[2] @ rot_x(e[0]) @ rot_y(e[1]) for t, e in zip(T, err)]; m = len(self.rows)
        self.true = np.array([[q["true_x"], q["true_y"]] for q in self.rows]); o = np.array([[q["odo_x"], q["odo_y"]] for q in self.rows]); d = np.vstack([np.zeros(2), np.diff(o, axis=0)]); dt = T[1] - T[0]; self.t = np.arange(LAPS * m) * dt + T[0]
        turn = lambda v, a: v @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]); D = [turn(np.where(np.arange(m)[:, None] == 0, (self.true[0] - self.true[-1]) if lap else 0.0, d), lap * m * dt * ODO_YAW_DRIFT_RAD_PER_S) for lap in range(LAPS)]
        self.odo = o[0] + np.cumsum(np.vstack(D), axis=0); right = np.array([stage1(q, V2)[0] and math.hypot(q["v2_est_x"] - q["true_x"], q["v2_est_y"] - q["true_y"]) < 10 for q in self.rows]); step = np.hypot(*np.diff(self.true, axis=0).T); path = np.r_[0, np.cumsum(step)]
        self.good = np.array([right.any() and np.abs(path[right] - p).min() <= 40 for p in path]); self.step = np.r_[step, 0.0]

    def patch(self, i):
        n = int(self.n[i]); return (None, 0) if n == 0 else (self.data[self.off[i]:self.off[i + 1]].reshape(n, n), n)

    def geometry(self, i):
        g_est, _ = attitude.ground(self.c[i], self.r[i], self.s.map_dem); g_new, h = attitude.ground(self.c[i], self.R[i], self.s.map_dem); return g_est - g_new, g_new, h

    def single(self, i, p):
        """One frame's match with the window around p, as px4/chain.py; attitude error and levelling as attitude.rederive."""
        s, grey, (_, feat), stable = self.map; res = s.res; q, n = self.patch(i); c = self.c[i]; f = dict(v2_reason="no_patch", v2_est_x=None, v2_est_y=None, **{x: None for x in V2F}); shift, g, h = self.geometry(i)
        if n:
            dx, dy = (int(round((p[j] - c[j]) / res)) for j in (0, 1)); r0, c0, w = int(self.rc[i]) + dy - (n + 2 * RAD) // 2, int(self.cc[i]) + dx - (n + 2 * RAD) // 2, n + 2 * RAD
            if r0 < 0 or c0 < 0 or r0 + w > grey.shape[0] or c0 + w > grey.shape[1]:
                f["v2_reason"] = "search_window_off_map"
            else:
                at = lambda m: (float(c[0] + (c0 - self.cc[i] + m["center_x"] - n / 2.0 + n // 2) * res), float(c[1] + (r0 - self.rc[i] + m["center_y"] - n / 2.0 + n // 2) * res))
                v = match_v2(q.astype(np.float32), grey[r0:r0 + w, c0:c0 + w], res); xy = at(v); f.update({x: v.get(x[3:]) for x in V2F}, v2_reason="", v2_est_x=xy[0], v2_est_y=xy[1])
                t = match_struct(q, feat[r0:r0 + w, c0:c0 + w], res); e = at(t); f, _ = fuse(f, dict(est_x=e[0], est_y=e[1], margin=t["margin"]), stable, self.cc[i] * res + xy[0] - c[0], self.rc[i] * res + xy[1] - c[1], n * res / 2)
                x, y, h = relevel((xy[0] + shift[0], xy[1] + shift[1]), c, g, n * res / 2, self.s.map_dem); f = dict(f, v2_est_x=x, v2_est_y=y)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(self.R[i], h).ravel().tolist())); return f

    def wide(self, i, p, odo, R, rank=recover.rank_evidence):
        """Evidence for every place within R of p, or None."""
        s, _, feats, _ = self.map; res = s.res; q, n = self.patch(i)
        if not n:
            return None
        c = self.c[i]; shift, g, h = self.geometry(i); dx, dy = (int(round((p[j] - c[j]) / res)) for j in (0, 1)); reach = int(math.ceil(R / res)); r0, c0 = int(self.rc[i]) + dy - n // 2, int(self.cc[i]) + dx - n // 2; q = q.astype(np.float32)
        a, b = ncc_surface(lcn(q, LCN_M / res), feats[0], None, r0, c0, reach, "v2"), ncc_surface(edge_channels(q, res), feats[1], None, r0, c0, reach, "struct"); m = math.ceil(R / STEP) + 2; ax = np.arange(-m, m + 1) * STEP; warp = None
        if not self.other:
            wx, wy = levelling(c, g, n * res / 2, self.s.map_dem, ax + dx * res + shift[0], ax + dy * res + shift[1]); warp = (wx, wy, STEP)
        e = recover.evidence(a, b, c[:2] + np.array([dx, dy]) * res, odo, p, R, shift, warp, rank=rank)
        return e and (*e, g + p - c[:2], n * res / 2, attitude.sensitivity(self.R[i], h))


def attacks(F, kind, seed=0):
    """{frame: fields} of the exam's own injection on the three laps."""
    if not kind:
        return {}
    m = len(F.rows); base = [dict(t=float(F.t[j]), true_x=F.true[j % m][0], true_y=F.true[j % m][1], v2_raw_std=0.0, v2_reason="none", v2_est_x=None) for j in range(LAPS * m)]
    rng = np.random.default_rng([eg.INJ_SEED + seed, F.k, len(F.site)])
    for q, span in eg.INJECT.items():
        r = eg.inject(base, span, rng)
        if q == kind:
            return {j: {x: y[x] for x in ("v2_reason", "v2_est_x", "v2_est_y", *V2F)} for j, y in enumerate(r) if y["v2_reason"] == ""}


def fly(a):
    """Forms: none, S1 (recover.py), found (way_back.py) start 100 to 300 m off. start and home begin as the exam does, without and with the way back; they only search once their own doubt is larger than the matcher's window."""
    site, k, form, kind, other, opt = a; cv2.setNumThreads(1); F = Flight(site, k, opt["patches"], other); m = len(F.rows); rng = np.random.default_rng([20261224, k, len(site), sum(map(ord, site))]); far, ang = rng.uniform(100, 300), rng.uniform(0, 2 * math.pi)
    info = eg.map_info(site); init = F.true[0] + far * np.array([math.cos(ang), math.sin(ang)]); keep = online.FILTER; online.FILTER = replace(keep, strips="S1" if form == "S1" else "", way_back=opt.get("way", True) if form in WAY else False, **opt.get("over", {})); init, sigma0 = (np.array([F.rows[0]["prior_x"], F.rows[0]["prior_y"]], float), eg.INIT_SIGMA_M) if form in ("start", "home") else (init, 125.0); flt = online.OnlineFilter(init, sigma0, info); online.FILTER = keep
    W = (way_back.WayBack if form in WAY else recover.WideStrip)(1.0, None if other else HeldStill(site, opt["ground"], "any").stable); att = attacks(F, kind); out, strips, good = [], [], 0.0; trusted = None
    for j in range(LAPS * m):
        i = j % m; odo = F.odo[j]; p = flt.predict_xy(*odo); f = F.single(i, p); sigma = math.sqrt(float(np.linalg.eigvalsh(flt.P[0:2, 0:2]).max()))
        if j in att:
            f.update(att[j]); f["v2_raw_std"] = 20.0 if f["v2_raw_std"] is None else max(f["v2_raw_std"], 20.0)
        if form not in ("none", "start"):
            R = recover.reach(sigma, 1.0)
            if W.fly(odo, R) and (j not in att or form in WAY):
                e = F.wide(i, p, odo, R, W.RANK)
                if e and j in att:                                               # an attack on the picture: all of its evidence lies where the attack says the drone is
                    q = np.round((np.array([att[j]["v2_est_x"], att[j]["v2_est_y"]], float) - F.true[i]) / recover.CELL_M).astype(int); e = (e[0], (e[1][0] + int(q[0]), e[1][1] + int(q[1])), *e[2:])
                if e:
                    W.look(j, p, e[2], e[3], e[0], e[1], e[4]); w = W.fix(R)
                    if w:
                        strips.append((j, round(float(np.hypot(*(w[0] - F.true[i]))), 1), round(W.log[-1][3], 2), round(R))); W.wait = (w[0] - odo, w[1], W.path)
            f = recover.with_strip(W, f, odo)
        f.update(t=float(F.t[j]), odo_x=float(odo[0]), odo_y=float(odo[1])); o = flt.step(f); e = math.hypot(o["est_x"] - F.true[i][0], o["est_y"] - F.true[i][1]); out.append((e, o["pl"])); good += F.step[i] * F.good[i]
        if trusted is None and o["pl"] < eg.ALERT_M:
            trusted = dict(frame=j, good_m=round(good), path_m=round(float(np.tile(F.step, LAPS)[:j].sum())), error=round(e, 1))
    e, pl = np.array(out).T; ok = pl < eg.ALERT_M
    return dict(site=site, loop=k, form=form, attack=kind, other=other, start_m=round(far), frames=len(e), available=int(ok.sum()), hmi=int((ok & (e > eg.ALERT_M)).sum()), mi=int((e > pl).sum()), good_total_m=round(LAPS * float(F.step @ F.good)), trusted=trusted, strips=strips, decided=len(W.log), won=[(q[0], round(float(np.hypot(q[1] - F.true[q[0] % m][0], q[2] - F.true[q[0] % m][1])), 1), round(q[3], 2)) for q in W.log if q[3] > recover.SCORE_MIN], pairs=[(round(a, 1), round(b)) for a, b in getattr(W, "pairs", [])],
                worst_wrong_score=max([q[3] for q in W.log if np.hypot(q[1] - F.true[q[0] % m][0], q[2] - F.true[q[0] % m][1]) > 10 or other], default=None), end_error=round(float(e[-1]), 1))


def check(a):
    """Window at the logged place: the exam's own rows must come back."""
    site, k, patches = a; F = Flight(site, k, patches); d, bad, n = 0.0, 0, 0
    for i in range(0, len(F.rows), 3):
        q = F.rows[i]; f = F.single(i, (q["prior_x"], q["prior_y"])); a_, b_ = stage1(f, V2)[0], stage1(q, V2)[0]; bad += a_ != b_; n += 1
        if a_ and b_:
            d = max(d, math.hypot(f["v2_est_x"] - q["v2_est_x"], f["v2_est_y"] - q["v2_est_y"]))
    return site, k, n, bad, d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "lost", "offmap", "attack"]); ap.add_argument("--patches", required=True); ap.add_argument("--ground"); ap.add_argument("--out"); ap.add_argument("--loops", type=int, nargs="+", default=[0, 3]); ap.add_argument("--forms", nargs="+", default=["S1", "none"])
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--sites", nargs="+"); ap.add_argument("--skip"); ap.add_argument("--laps", type=int, default=3); ap.add_argument("--way", default=""); ap.add_argument("--kinds", nargs="+"); a = ap.parse_args(); D = dev_sites(); S = a.sites or D; assert all(s in D for s in S), "dev sites only"; globals().update(LAPS=a.laps); opt = dict(way=a.way or True, patches=a.patches, ground=a.ground)
    with Pool(a.workers) as pool:
        if a.what == "check":
            for r in pool.imap(check, [(s, k, a.patches) for s in S for k in a.loops[:1]]):
                print(*r[:2], f"{r[2]} frames, accept/refuse differs in {r[3]}, position by at most {r[4] * 1000:.2f} mm")
            return
        kinds = (a.kinds or list(eg.INJECT)) if a.what == "attack" else [None]; jobs = [(s, k, f, q, D[(D.index(s) + 1) % len(D)] if a.what == "offmap" else None, opt) for s in S for k in a.loops for f in ([x for x in a.forms if x != "none"] if a.what == "offmap" else a.forms) for q in kinds]; R = []
        if a.skip:                                                               # flights already in a log of an earlier, broken run
            done = {(q["site"], q["loop"], q["form"], q["attack"]) for q in (json.loads(l[:l.rindex("} strips") + 1]) for l in Path(a.skip).read_text().splitlines() if l.startswith("{"))}; jobs = [j for j in jobs if (j[0], j[1], j[2], j[3]) not in done]
        for r in pool.imap_unordered(fly, jobs, chunksize=1):
            R.append(r); print(json.dumps(r), "strips m off:", [q[1] for q in r["strips"]][:12], flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(R, indent=0))


if __name__ == "__main__":
    main()
