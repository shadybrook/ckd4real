"""Step 0 of results/motion/MARKS.md: the most that better motion sensing could bring. The 36 practice flights (results/india_live/practice) go once more through the filter that flies (px4/online.OnlineFilter), matches as stored:
  stored    as they were flown; must give the stored levels
  true      the true motion instead of the odometry, never lost
  gaps      the true motion only in the steps where the odometry was lost
  told      as "true", and the filter is told so: no noise, no turning, no scale error, no growth with time. NOT a way to fly (a filter must not be told what no sensor can keep); it bounds what a retuned filter could gain
An approximation: the stored matches were searched around the position believed then; with better motion the search would look elsewhere, and pictures without a match could get one, or a match vanish.
Usage: python motion_limit.py > ../../results/motion/step0.md"""
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import india_real as R

FOLDER = R.india.ROOT / "results" / "india_live" / "practice"; WAYS = ("stored", "true", "gaps", "told"); INFO = dict(status="certified", map_bias_bound_m=4.0)      # as india_real.attack_one; "stored" checks it


def frames(r, why, way):
    c = {x: r[:, i] for i, x in enumerate(R.COLS)}; lost = c["lost"].astype(int) % 2 == 1; true, odo = np.stack([c["true_x"], c["true_y"]], 1), np.stack([c["odo_x"], c["odo_y"]], 1); none = lambda v: None if math.isnan(v) else float(v)
    if way in ("true", "told"):
        odo, lost = true, np.zeros(len(r), bool)
    elif way == "gaps":
        d = np.diff(odo, axis=0); d[lost[1:]] = np.diff(true, axis=0)[lost[1:]]; odo, lost = odo[0] + np.r_[np.zeros((1, 2)), np.cumsum(d, axis=0)], np.zeros(len(r), bool)
    return [dict({x: none(c[x][i]) for x in R.COLS[15:-3]}, v2_reason=str(why[i]), t=float(c["t"][i]), odo_x=float(odo[i, 0]), odo_y=float(odo[i, 1]), **({"odo_lost": True} if lost[i] else {})) for i in range(len(r))]


def run(r, why, way):
    f = R.OnlineFilter((r[0, R.COLS.index("prior_x")], r[0, R.COLS.index("prior_y")]), R.START_SIGMA_M, INFO)
    if way == "told":
        f.cfg = replace(f.cfg, odo_step_sigma_m=0.02, odo_rel_sigma=0.0, theta0_sigma_deg=0.01, scale0_sigma=1e-4, pl_vio_age_mps=0.0, anchor_vio_mps=0.0); f.q_th = f.q_k = 1e-12; f.P[2, 2], f.P[3, 3] = math.radians(0.01) ** 2, 1e-8
        f.rival.cfg = f.doubt.cfg = f.anchors.cfg = f.cfg
    o = [f.step(q) for q in frames(r, why, way)]; return np.array([[q["est_x"], q["est_y"], q["pl"], q["used"]] for q in o])


# What the filter assumes of its odometry (1 sigma): heading at the start, deg, and its wander, deg/sqrt(s); scale and its wander; noise of a step, m, and per metre. None: as it flies today (2, 0.11; 0.03, 0.001; 0.05, 0.01)
ASSUME = {"as today": (None, None, None), "only the noise near zero": (None, None, (0.02, 0.0)), "only the scale known": (None, (1e-4, 1e-6), None), "only the heading known": ((0.01, 1e-5), None, None), "heading and scale known": ((0.01, 1e-5), (1e-4, 1e-6), None),
          "heading 1 deg, scale 2 %": ((1, 0.05), (0.02, 5e-4), None), "heading 0.5 deg, scale 1 %": ((0.5, 0.02), (0.01, 3e-4), None), "heading 0.5 deg, scale 1 %, noise 0.5 % of the way": ((0.5, 0.02), (0.01, 3e-4), (0.05, 0.005))}


def assumed(a):
    p, key, way = a; z = np.load(p); r = z[key]; F, out = frames(r, z[key[:-5] + "/reason"], way), {}
    for n, (th, sc, no) in ASSUME.items():
        f = R.OnlineFilter((r[0, R.COLS.index("prior_x")], r[0, R.COLS.index("prior_y")]), R.START_SIGMA_M, INFO)
        if th:
            f.P[2, 2], f.q_th = math.radians(th[0]) ** 2, math.radians(th[1]) ** 2
        if sc:
            f.P[3, 3], f.q_k = sc[0] ** 2, sc[1] ** 2
        if no:
            f.cfg = f.rival.cfg = f.doubt.cfg = f.anchors.cfg = replace(f.cfg, odo_step_sigma_m=no[0], odo_rel_sigma=no[1])
        o = [f.step(q) for q in F]; e = np.hypot([q["est_x"] for q in o] - r[:, 1], [q["est_y"] for q in o] - r[:, 2]); pl = np.array([q["pl"] for q in o]); out[n] = (int((pl < 15).sum()), int(((pl < 15) & (e > 15)).sum()), int((e > pl).sum()))
    return len(r), out


def one(a):
    p, key = a; z = np.load(p); r = z[key]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; out = dict(level=p.parent.name[:-5], frames=len(r), key=key)
    for w in WAYS:
        o = run(r, z[key[:-5] + "/reason"], w); e = np.hypot(o[:, 0] - c["true_x"], o[:, 1] - c["true_y"]); t = o[:, 2] < 15; out[w] = (int(t.sum()), int((t & (e > 15)).sum()), int((e > o[:, 2]).sum()), int(o[:, 3].sum()))
        if w == "stored":
            out["same"] = float(max(np.abs(o[:, 2] - c["pl"]).max(), np.abs(o[:, 0] - c["est_x"]).max(), np.abs(o[:, 1] - c["est_y"]).max()))
    return out


def table(Q):
    print("| | flights | " + " | ".join(f"{w}: trusted, hazardous / misleading" for w in WAYS) + " | gain of true, points | gain of gaps |\n|" + "---|" * (len(WAYS) + 4))
    for l in [*dict.fromkeys(q["level"] for q in Q), "all"]:
        q = [x for x in Q if l in ("all", x["level"])]; n = sum(x["frames"] for x in q); S = {w: np.sum([x[w] for x in q], 0) for w in WAYS}
        print(f"| {l} | {len(q)} | " + " | ".join(f"{100 * S[w][0] / n:.1f} %, {S[w][1]} / {S[w][2]}" for w in WAYS) + f" | {100 * (S['true'][0] - S['stored'][0]) / n:+.1f} | {100 * (S['gaps'][0] - S['stored'][0]) / n:+.1f} |")


if __name__ == "__main__":
    J = [(p, k) for p in sorted(FOLDER.glob("*_seen/*.npz")) for k in np.load(p).files if k.endswith("/rows")]
    with Pool(4) as pool:
        Q = pool.map(one, J, chunksize=1)
    print(f"{len(Q)} flights. Largest difference between the replay as stored and the flight, position or level: {max(q['same'] for q in Q):.2g} m\n"); table(Q); print("\nWhat the filter assumes of its odometry, all flights: trusted, hazardous / misleading\n\n| the filter assumes | today's odometry, as stored | the true motion |\n|---|---|---|")
    with Pool(4) as pool:
        A = {w: pool.map(assumed, [(p, k, w) for p, k in J], chunksize=1) for w in WAYS[:2]}
    for n in ASSUME:
        print(f"| {n} | " + " | ".join(f"{100 * (S := np.sum([o[n] for _, o in q], 0))[0] / sum(x for x, _ in q):.1f} %, {S[1]} / {S[2]}" for q in A.values()) + " |")
