"""False alarms of the start as evidence, third try (start.py), in recorded closed-loop flights without attack, against round 17's tests on the same frames. In flights with the ground lock the odometry is rebuilt as the live filter had it:
it starts again from the corrected path each time the lock has measured VIO's error (px4/flight.py, renavigate); the log alone shows a jump there. Usage: python start_replay.py DIR_OR_GLOB ... [--workers 2]"""
import argparse
import glob
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import creep
import memory
import start
from nav_system import GATES

COLS = dict(v2_est_x="fix_x", v2_est_y="fix_y", **{k: k for k in ("v2_ncc_best", "v2_ncc_margin", "v2_agree_m", "v2_raw_std", *start.FIELDS)})


def paths(m, z):
    """[(first frame, last frame + 1, odometry from the start as the filter had it then)]"""
    t = z["t"].astype(float); odo = np.stack([z["odo_x"], z["odo_y"]], 1).astype(float); L, at = [], 0
    if not m.get("lock"):
        return [(0, len(t), odo)]
    vio, hover = np.stack([z["vio_x"], z["vio_y"]], 1).astype(float), np.isin(z["phase"], (4, 5))
    for q in [*m.get("renavigated", []), None]:
        end = len(t) if q is None else int(np.searchsorted(t, q["t"] - 1e-3)); L.append((at, end, odo.copy())); at = end
        if q is not None:
            d = np.where(hover[1:, None], np.diff(odo, axis=0), np.diff(vio, axis=0) - np.outer(np.diff(t), q["vio_error"]))[:end - 1]; odo[1:end] = odo[0] + np.cumsum(d, axis=0)
    return L


def job(p):
    with np.load(p) as f:
        z = {k: f[k] for k in f.files}
    if "odo_x" not in z or z["attacked"].any():
        return None
    m = json.loads(Path(p).with_suffix(".json").read_text()); n = len(z["t"]); a, b = np.zeros(n), np.zeros(n); e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"])
    for lo, hi, odo in paths(m, z):
        F = [dict(t=float(z["t"][i]), odo_x=float(odo[i, 0]), odo_y=float(odo[i, 1]), v2_reason=str(z["v2_reason"][i]), **{k: float(z[c][i]) for k, c in COLS.items()}) for i in range(hi)]
        C = creep.watch(F, [dict(pl=float(z["pl"][i]), used=bool(z["used"][i])) for i in range(hi)], GATES)
        a[lo:hi] = [o["pl"] for o in memory.watch(F, C, GATES)][lo:]; b[lo:hi] = [o["pl"] for o in start.watch(F, C, GATES, (m["init_xy"], m["init_sigma_m"]))][lo:]
    return Path(p).parent.name, Path(p).stem, n, int((a < 15).sum()), int((b < 15).sum()), int(((a < 15) & (e > 15)).sum()), int(((b < 15) & (e > 15)).sum())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", nargs="+"); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    P = [q for w in a.what for q in sorted(glob.glob(f"{w}/*.npz") or glob.glob(w))]
    with Pool(a.workers) as p:
        R = [r for r in p.map(job, P, chunksize=1) if r]
    print("| Set (PX4, recorded, no attack) | Flights | Trusted, round 17's tests | With the start | Points | Flights that lose | Hazardous before -> after |\n|---|---|---|---|---|---|---|")
    for s in dict.fromkeys(x[0] for x in R):
        r = [x for x in R if x[0] == s]; n = sum(x[2] for x in r); u, v = (100 * sum(x[k] for x in r) / n for k in (3, 4)); print(f"| {s} | {len(r)} | {u:.1f} % | {v:.1f} % | {v - u:+.2f} | {sum(x[4] < x[3] for x in r)} | {sum(x[5] for x in r)} -> {sum(x[6] for x in r)} |")
    print("\nWorst:", ", ".join(f"{x[0]}/{x[1]} {100 * (x[4] - x[3]) / x[2]:+.1f}" for x in sorted(R, key=lambda x: (x[4] - x[3]) / x[2])[:6] if x[4] < x[3]))


if __name__ == "__main__":
    main()
