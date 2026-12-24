"""False alarms of the creep test, or with --test memory | start of the memory test on top of it, without or with the start as evidence, in recorded closed-loop flights in PX4 (no attack in any of them). The test only raises the level, so the flight itself would have been the same as long as nothing reacts to the level.
Only dev sites and random sites; logs without odometry (s1_moving) cannot be replayed. Usage: python creep_replay.py [--test memory | start] [--workers 2]"""
import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import creep
import memory
from nav_system import GATES
from seq_surfaces import dev_sites

ROOT = Path(__file__).resolve().parents[2] / "results" / "closed_loop"
SETS = ["s1_confirm", "random_sites", "random_sites_lock", "live14_poor", "live14_poor_r12"]


def job(a):
    p, test = a
    with np.load(p) as f:
        z = {k: f[k] for k in f.files}                                          # unpacked once, not per frame
    if "odo_x" not in z:
        return None
    n = len(z["t"]); ok = z["pl"] < 15.0; F, O = [], []
    if z["attacked"].any():
        return None
    for i in range(n):
        F.append(dict(t=float(z["t"][i]), odo_x=float(z["odo_x"][i]), odo_y=float(z["odo_y"][i]), v2_est_x=float(z["fix_x"][i]), v2_est_y=float(z["fix_y"][i]), v2_reason=str(z["v2_reason"][i]), v2_ncc_best=float(z["v2_ncc_best"][i]),
                      v2_ncc_margin=float(z["v2_ncc_margin"][i]), v2_agree_m=float(z["v2_agree_m"][i]), v2_raw_std=float(z["v2_raw_std"][i])))
        O.append(dict(pl=float(z["pl"][i]), used=bool(z["used"][i])))
    C = creep.watch(F, O, GATES)
    if test != "creep":
        m = json.loads(p.with_suffix(".json").read_text()); a = memory.watch(F, C, GATES); ok = np.array([o["pl"] for o in (C if test == "memory" else a)]) < 15.0
        C = a if test == "memory" else memory.watch(F, C, GATES, (tuple(m["init_xy"]), m["init_sigma_m"]))
    w = np.array([o["pl"] for o in C]) < 15.0; e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]); ph = z["phase"].astype(str)
    return p.parent.name, p.stem, n, int(ok.sum()), int(w.sum()), int((ok & (e > 15)).sum()), int((w & (e > 15)).sum()), {k: (int((ok & (ph == k)).sum()), int((w & (ph == k)).sum()), int((ph == k).sum())) for k in np.unique(ph)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--test", choices=["creep", "memory", "start"], default="creep"); a = ap.parse_args(); D = set(dev_sites()); P = []
    for s in SETS:
        for p in sorted((ROOT / s).glob("*.npz")):
            if (p.stem[0] == "r" and p.stem[1:4].isdigit()) or any(p.stem.startswith(d) for d in D):
                P.append((p, a.test))
    with Pool(a.workers) as q:
        R = [r for r in q.map(job, P, chunksize=2) if r]
    print(f"| Set (PX4, recorded, no attack) | Flights | Healthy, {'as flown' if a.test == 'creep' else 'with the creep test' if a.test == 'memory' else 'with the memory test'} | With {dict(creep="the creep test", memory="the memory test", start="the start as evidence too")[a.test]} | Flights that lose healthy time | Hazardous, before -> after |\n|---|---|---|---|---|---|")
    for s in SETS:
        r = [x for x in R if x[0] == s]; n = sum(x[2] for x in r)
        print(f"| {s} | {len(r)} | {100 * sum(x[3] for x in r) / n:.1f} % | {100 * sum(x[4] for x in r) / n:.1f} % | {sum(x[4] < x[3] for x in r)} | {sum(x[5] for x in r)} -> {sum(x[6] for x in r)} |")
    print("\nBy phase, healthy before -> after (all sets):")
    for k in sorted({k for x in R for k in x[7]}):
        v = np.sum([x[7].get(k, (0, 0, 0)) for x in R], 0); print(f"- {k}: {100 * v[0] / v[2]:.1f} -> {100 * v[1] / v[2]:.1f} %")
    print("\nWorst:", ", ".join(f"{x[0]}/{x[1]} {100 * (x[4] - x[3]) / x[2]:+.0f}" for x in sorted(R, key=lambda x: (x[4] - x[3]) / x[2])[:8]))


if __name__ == "__main__":
    main()
