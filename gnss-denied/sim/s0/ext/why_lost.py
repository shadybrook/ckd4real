"""Why trust is lost on real pictures: the 718 pictures of the development stretch (MARKS.md, "First run on real pictures"), diagnosis only, no version is chosen from it. Results: results/ext/why_lost.md
Usage: python why_lost.py match     every picture against the map, window within 40 m of the truth, the flight's own attitude, the real VIO as odometry; every match saved in full (90 s)
       python why_lost.py filter    the same matches through the filter, one brake after the other released (20 s)"""
import collections
import math
import pickle
import sys

import ltc_run as L
import numpy as np
from gates import stage1
from nav_system import GATES

OUT, WRONG_M = L.WORK / "rows_why_lost.pkl", 10.0                                # times k


def match():
    import batch_s0
    rf = L.rf; fl, m = rf.Flight.load(L.WORK / "flight"), rf.ReplayMap.load(L.WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; fl.a["r_wc_meas"] = fl.a["true_r_wc"].copy()
    z = np.load(L.REPO / "results" / "ext" / "vio" / "203000.npz"); t = z["t"] - z["t"][0]; at = lambda q: np.stack([np.interp(fl.a["t"] + (L.FIRST_S - z["t"][0]), t, z[q][:, i]) for i in (0, 1)], 1)      # as ltc_run.run, kind f
    A, B = at("true") - at("true")[0], fl.a["true_xyz"][:, :2] - fl.a["true_xyz"][0, :2]; a, b = A[:, 0] + 1j * A[:, 1], B[:, 0] + 1j * B[:, 1]; g = (np.conj(a) @ b) / (np.conj(a) @ a)
    v = at("vel"); v = (v[:, 0] - v[0, 0] + 1j * (v[:, 1] - v[0, 1])) * g; sim = fl.a["odo_xy"]; fl.a["odo_xy"] = np.stack([v.real, v.imag], 1) + fl.meta["init_xy"]
    rng = np.random.default_rng(2026); off = batch_s0.make_prior(rng.uniform(0, 2 * math.pi, 4)); fl.a["prior_xy"] = fl.a["true_xyz"][:, :2] + np.array([off("drift", q, rng) for q in fl.a["t"]])      # as kind d
    rows, _ = rf.replay(fl, m, k, window="prior", say=120); pickle.dump(dict(rows=rows, k=k, init=fl.meta["init_xy"], sigma=fl.meta["init_sigma_m"], info=m.info["map_info"], sim_odo=sim), open(OUT, "wb"))


def through(d, T, over, odo=None):
    R, f, why, tr, hz, mi, best = d["rows"], L.rf.make_filter(d["init"], d["sigma"], d["info"], d["k"], **over), [], 0, 0, 0, math.inf
    for i, r in enumerate(R):
        q = {a: b for a, b in r.items() if a not in ("true_x", "true_y", "est_x", "est_y", "pl", "used", "why", "prior_x", "prior_y")}
        if odo is not None:
            q.update(odo_x=float(odo[i][0]), odo_y=float(odo[i][1]))
        o = f.step(q); e = math.hypot(o["est_x"] - T[i][0], o["est_y"] - T[i][1]); ok = o["pl"] < 15; tr += ok; hz += ok and e > 15; mi += e > o["pl"]; best = min(best, o["pl"]); why.append("used" if o["used"] else (o["reason"] or "refused"))
    return tr / len(R), hz, mi, best, why


def report():
    d = pickle.load(open(OUT, "rb")); R, k = d["rows"], d["k"]; T = np.array([(r["true_x"], r["true_y"]) for r in R]); O = np.array([(r["odo_x"], r["odo_y"]) for r in R]); nan = lambda v: np.nan if v is None else v
    M = np.array([(nan(r["v2_est_x"]), nan(r["v2_est_y"])) for r in R], float); e = np.hypot(*(M - T).T); s = np.r_[0, np.cumsum(np.hypot(*np.diff(T, axis=0).T))]; acc = np.array([bool(stage1(r, GATES)[0]) for r in R]); right = e < WRONG_M * k
    print(f"{len(R)} pictures, {s[-1] / 1000:.1f} km. Accepted {acc.sum()}, right (within {WRONG_M * k:.0f} m) {(acc & right).sum()}, median error {np.median(e[acc]):.1f} m, 95 % {np.percentile(e[acc], 95):.1f} m")
    ref = ~acc; print(f"Refused {ref.sum()} {dict(collections.Counter(stage1(r, GATES)[1] for r, a in zip(R, acc) if not a))}: the best place was right in {(ref & right).sum()} ({100 * (ref & right).sum() / ref.sum():.0f} %), median error of these {np.median(e[ref & right]):.1f} m; by chance {100 * (WRONG_M / 60) ** 2:.0f} %\n")
    B, true = dict(L.matcher_metres(k), **L.INS), T - T[0] + O[0]
    print("| Filter | Trusted | Hazardous / misleading | Best level, m | Accepted matches: used / suspect / unconfirmed |\n|---|---|---|---|---|")
    for n, over, odo in (("as it is", {}, None), ("told its real attitude sensor", L.INS, None), ("lengths scaled with height", L.matcher_metres(k), None), ("both", B, None), ("both, new story needs only equal ground", dict(B, conflict_ratio=1.0, unproven_ratio=1.0), None),
                         ("both, agreement twice as wide", dict(B, support_consistency_m=12.0 * k), None), ("both, perfect odometry", B, true), ("both, S1's simulated odometry", B, d["sim_odo"])):
        tr, hz, mi, best, w = through(d, T, over, odo); print(f"| {n} | {100 * tr:.1f} % | {hz} / {mi} | {best:.1f} | {w.count('used')} / {w.count('suspect')} / {w.count('unconfirmed')} |")
        if n == "both":
            keep = w
    held = acc & np.isin(keep, ["suspect", "unconfirmed", "innovation_gate"]); print(f"\nWith both: {held.sum()} accepted matches held back, {(held & right).sum()} of them right.\n"); D, I = M - O, np.flatnonzero(acc & right)
    g = np.array([(s[j] - s[i], np.hypot(*(D[j] - D[i]))) for a, i in enumerate(I) for j in I[a + 1:] if 270 < s[j] - s[i] < 1900]); print("| Two right matches, distance apart | Median difference, odometry taken off | Over the filter's limit of " + f"{6 * k:.0f} m |\n|---|---|---|")
    for lo, hi in ((270, 600), (600, 1000), (1000, 1900)):
        v = g[(g[:, 0] >= lo) & (g[:, 0] < hi)]; print(f"| {lo} to {hi} m | {np.median(v[:, 1]):.1f} m ({100 * np.median(v[:, 1] / v[:, 0]):.1f} % of the distance) | {100 * (v[:, 1] > 6 * k).mean():.0f} % |")


if __name__ == "__main__":
    dict(match=match, filter=report)[sys.argv[1]]()
