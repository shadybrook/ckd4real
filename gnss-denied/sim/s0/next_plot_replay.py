"""After an odometry failure, with the matcher searching where the filter really believes it is: does the filter settle one block over? Marks: results/next_plot/PASS_MARKS.md

Dev sites, round 12 with and without the input odo_lost. At every frame the search window sits on the filter's own prediction and both matchers run on the stored picture there
(in steps of 2 m); fusion and gates as in use. Found by iteration: filter run, windows moved, filter run again, until no window changes. The new match is the stored one plus the
difference between the two places found, so attitude and terrain corrections stay as flown.
Usage: python next_plot_replay.py --patches DIR --out FILE [--sites ...] [--workers 4]"""
import argparse
import csv
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

import evaluate_gauntlet as eg
import nav_system
import nav_system_lost12
import start_score
from frontend import AGREE_M, MARGIN_SUM, V2, StableGround
from lost import bridge
from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2
from sites import GauntletSite, site_names

RADIUS_M, STEP_M, SEED, SECONDS, STARTS, A = 60.0, 2.0, 25122026, (5, 10, 15, 20, 30), 3, eg.ALERT_M


class Looker:
    """Both matchers on the stored pictures of one loop, window centre anywhere."""

    def __init__(self, site, loop, patches):
        m = GauntletSite(site).map_tex; self.g = m.data * np.float32(255.0); self.res = m.res; self.feat = edge_channels(self.g, m.res); self.ground = StableGround(site); self.open(loop, patches, site)

    def open(self, loop, patches, site):
        self.z = {k: v for k, v in np.load(Path(patches) / site / f"{loop}.npz").items()}; self.memo = {}

    def at(self, i, x, y):
        """Match of picture i in the window centred where the drone at (x, y) would look. Returns (shift of the drone position against (c_est), features) or None off the map."""
        z, res = self.z, self.res; n = int(z["n"][i]); key = (i, round((x - z["c_est"][i][0]) / STEP_M), round((y - z["c_est"][i][1]) / STEP_M))
        if key in self.memo:
            return self.memo[key]
        half = n // 2 + int(math.ceil(RADIUS_M / res)); dc, dr = round(key[1] * STEP_M / res), round(key[2] * STEP_M / res); r0, c0, s = int(z["rc"][i]) + dr - half, int(z["cc"][i]) + dc - half, 2 * half; out = None
        if n and r0 >= 0 and c0 >= 0 and r0 + s <= self.g.shape[0] and c0 + s <= self.g.shape[1]:
            q = z["data"][z["off"][i]:z["off"][i + 1]].reshape(n, n); f = match_v2(q, self.g[r0:r0 + s, c0:c0 + s], res); px, py = c0 + f["center_x"] - n / 2 + n // 2, r0 + f["center_y"] - n / 2 + n // 2; b, m = f["ncc_best"], f["ncc_margin"]
            if f["raw_std"] >= V2.noise_floor_dn and not (b >= V2.ncc_best_min and m >= V2.ncc_margin_min):
                t = match_struct(q, self.feat[r0:r0 + s, c0:c0 + s], res)
                if math.hypot(f["center_x"] - t["center_x"], f["center_y"] - t["center_y"]) * res <= AGREE_M and m + t["margin"] > MARGIN_SUM and self.ground.stable(px * res, py * res, n * res / 2):
                    b, m = max(b, V2.ncc_best_min), max(m, V2.ncc_margin_min)
            out = ((px - z["cc"][i]) * res, (py - z["rc"][i]) * res, dict(v2_raw_std=f["raw_std"], v2_ncc_best=b, v2_ncc_second=f["ncc_second"], v2_ncc_margin=m, v2_agree_m=f["agree_m"]))
        self.memo[key] = out; return out


def fly(system, look, rows, info, i0, n, tell, how):
    """One flight with n frames of odometry lost from frame i0 on (n = 0: none), the matcher searching at the filter's own prediction."""
    o = np.array([[r["odo_x"], r["odo_y"]] for r in rows]); d = np.diff(o, axis=0)
    if n:
        d[i0 - 1:i0 - 1 + n] = 0.0 if how == "frozen" else d[i0 - 3:i0 - 1].mean(0)
    o = o[0] + np.r_[np.zeros((1, 2)), np.cumsum(d, 0)]; T = np.array([[r["true_x"], r["true_y"]] for r in rows]); R = []; home = {}
    for i, r in enumerate(rows):
        q = {k: v for k, v in r.items() if k in eg.VISIBLE}; q.update(odo_x=float(o[i, 0]), odo_y=float(o[i, 1]))
        if tell and i0 <= i < i0 + n:
            q["odo_lost"] = True
        R.append(q)
    B = np.array([[r["odo_x"], r["odo_y"]] for r in bridge(R)]); step = np.diff(B, axis=0); at = [None] * len(rows); wrong = np.zeros(len(rows), bool)
    for turn in range(400):
        O = system.navigate(R, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info); E = np.array([[q["est_x"], q["est_y"]] for q in O]); P = np.r_[[[rows[0]["prior_x"], rows[0]["prior_y"]]], E[:-1] + step]; moved = [i for i in range(len(rows)) if not rows[i]["v2_reason"] and (at[i] is None or np.abs(P[i] - at[i]).max() > STEP_M)]
        if not moved:
            break
        for i in moved[:40]:                                                     # the earliest first: later windows depend on them
            at[i] = P[i].copy(); z = look.z; f = look.at(i, *P[i]); h = home.setdefault(i, look.at(i, *z["c_est"][i][:2]))
            if f is None or h is None:
                R[i]["v2_reason"] = "search_window_off_map"; wrong[i] = False; continue
            x, y = rows[i]["v2_est_x"] + f[0] - h[0], rows[i]["v2_est_y"] + f[1] - h[1]; R[i].update(v2_reason="", v2_est_x=float(x), v2_est_y=float(y), **f[2]); wrong[i] = f[2]["v2_ncc_best"] >= V2.ncc_best_min and f[2]["v2_ncc_margin"] >= V2.ncc_margin_min and math.hypot(x - T[i, 0], y - T[i, 1]) > A
    return np.hypot(*(E - T).T), np.array([q["pl"] for q in O]), wrong, not moved


def job(a):
    site, loop, patches = a; info = eg.map_info(site); rows = start_score.dev_rows(site, loop); look = Looker(site, loop, patches); assert len(rows) == len(look.z["n"]); out = []; t = np.array([r["t"] for r in rows]); hz = 1 / (t[1] - t[0])
    old = nav_system.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info); rng = np.random.default_rng([SEED, sum(map(ord, site)), int(loop[4:])])

    def add(who, sec, how, i0, got):
        e, pl, wrong, ok = got; av = pl < A; bad = av & (e > A); aft = np.arange(len(e)) >= i0 + sec * hz
        out.append(dict(site=site, loop=loop, who=who, sec=sec, how=how, t0=float(t[i0]), before=bool(pl[max(i0 - 1, 0)] < A), hmi=int(bad.sum()), mi=int((e > pl).sum()), available=int(av.sum()), frames=len(e), wrong=int(wrong.sum()), after=int(av[aft].sum()), after_n=int(aft.sum()), err_end=round(float(e[-1]), 1), worst=round(float(e[av].max()), 1) if av.any() else None,
                        first=float(t[np.flatnonzero(bad)[0]]) if bad.any() else None, settled=bool(ok)))
    g = fly(nav_system, look, rows, info, 1, 0, False, ""); add("no fault", 0, "", 1, g); out[-1]["stored_available"] = int(sum(q["pl"] < A for q in old)); out[-1]["largest_difference"] = round(float(max(math.hypot(q["est_x"] - r["true_x"], q["est_y"] - r["true_y"]) - x for q, r, x in zip(old, rows, g[0]))), 2)
    for s in range(STARTS):
        i0 = int(np.searchsorted(t, rng.uniform(30, max(31, t[-1] - 70))))
        for sec in SECONDS:
            for how in ("frozen", "carried on"):
                for who, system, tell in (("today", nav_system, False), ("told", nav_system_lost12, True)):
                    add(who, sec, how, i0, fly(system, look, rows, info, i0, int(round(sec * hz)), tell, how))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--patches", required=True); ap.add_argument("--out", required=True); ap.add_argument("--sites", nargs="+"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--loops", type=int, default=6); a = ap.parse_args(); t0 = time.time(); dev = [s for s in site_names("dev") if eg.map_info(s)["status"] == "certified"]; S = a.sites or dev; assert set(S) <= set(dev)
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        R = [r for q in pool.imap(job, [(s, f"loop{l:03d}", a.patches) for s in S for l in range(a.loops)]) for r in q]
    json.dump(R, open(a.out, "w")); print(len(R), "runs,", round(time.time() - t0), "s, not settled:", sum(not r["settled"] for r in R))
    for s in S:
        for who in ("no fault", "today", "told"):
            q = [r for r in R if r["site"] == s and r["who"] == who]; print(f"{s:16s} {who:8s} runs {len(q):3d}  hazardous {sum(r['hmi'] for r in q):5d} in {sum(r['hmi'] > 0 for r in q):3d}  misleading {sum(r['mi'] for r in q):5d} in {sum(r['mi'] > 0 for r in q):3d}  wrong matches accepted {sum(r['wrong'] for r in q):4d}  available {100 * sum(r['available'] for r in q) / sum(r['frames'] for r in q):.1f} %" + (f"  stored {100 * sum(r['stored_available'] for r in q) / sum(r['frames'] for r in q):.1f} %" if who == "no fault" else ""))
