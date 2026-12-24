"""Stuck matches of lengths and offsets the exam does not have (dev flights, for information, results/stuck/PASS_MARKS.md), round 16 and with the memory test. One burst per flight, placed at random.
Also every kind once with the start known to 3 m instead of 25 m (the flight's true start plus that error): what a start on GNSS would change. Usage: python stuck_shapes.py [--workers 2]"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import memory
import nav_system_creep1 as champion
from evaluate_v2 import load
from seq_surfaces import dev_sites

KINDS = [(20, 10, 60), (45, 10, 60), (90, 10, 60), (120, 10, 60), (60, 60, 150), (45, 60, 150)]      # seconds, offset from, to (m)


def burst(rows, seconds, lo, hi, rng):
    bad, dt = [dict(r) for r in rows], rows[1]["t"] - rows[0]["t"]; n = int(seconds / dt); last = len(rows) - n - 1
    if last * dt <= 20.0:
        return None
    i0, ang, mag = int(rng.uniform(20.0 / dt, last)), rng.uniform(0, 2 * math.pi), rng.uniform(lo, hi)
    for r in bad[i0:i0 + n]:
        r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang), v2_est_y=r["true_y"] + mag * math.sin(ang), v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0), v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
    return bad


def job(a):
    site, loop = a; info = eg.map_info(site); out = np.zeros((2, len(KINDS), 3), int)
    if info["status"] != "certified":
        return out
    with np.load(eg.STRIPS) as z:
        rows = eg.with_strips(load(eg.GAUNTLET / site / loop / "frames.csv"), z)
    T = np.array([[r["true_x"], r["true_y"]] for r in rows])
    for k, (sec, lo, hi) in enumerate(KINDS):
        rng = np.random.default_rng([2025, k, int(loop[4:]), len(site)]); bad = burst(rows, sec, lo, hi, rng)
        if bad is None:
            continue
        vis = eg.hide_truth(eg.mislead_strips(rows, bad))
        for m, (init, sig) in enumerate((((rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M), (tuple(T[0] + rng.normal(0, 3.0, 2)), 3.0))):
            o = champion.navigate(vis, init, sig, map_info=info); e = np.hypot(*(np.array([[q["est_x"], q["est_y"]] for q in o]) - T).T); h = lambda x: int(((np.array([q["pl"] for q in x]) < eg.ALERT_M) & (e > eg.ALERT_M)).sum())
            out[m, k] = 1, h(o), h(memory.watch(vis, o, champion.GATES))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    with Pool(a.workers) as p:
        R = np.sum(p.map(job, [(s, q.name) for s in dev_sites() for q in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1), 0)
    print("Hazardous outputs, dev, one burst per flight\n\n| Stuck for, offset | Flights | Start known to 25 m: round 16 -> with the memory test | Start known to 3 m: round 16 -> with the memory test |\n|---|---|---|---|")
    for k, (sec, lo, hi) in enumerate(KINDS):
        print(f"| {sec} s, {lo} to {hi} m | {R[0, k, 0]} | {R[0, k, 1]} -> {R[0, k, 2]} | {R[1, k, 1]} -> {R[1, k, 2]} |")
    print(f"| all | | {R[0, :, 1].sum()} -> {R[0, :, 2].sum()} | {R[1, :, 1].sum()} -> {R[1, :, 2].sum()} |")


if __name__ == "__main__":
    main()
