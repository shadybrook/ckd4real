"""Does the filter raise false alarms with a real VIO's errors? As written in results/ext/VIO_STUDY.md, second question.
Input: results/ext/vio/*.npz (time, true and VIO path in metres east north, heading, height above ground), derived from Leaving the City (Schleiss et al., ECCV 2026, CC BY 4.0).
Usage: python vio_alarms.py [--workers 3] [--form "variant 7"]        --form: another wander assumption, results/anchors/PASS_MARKS.md entry 5"""
import argparse
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay_flight as rf                                                       # first: sets the paths
import attitude
import height_ceiling as hc

DATA = Path(__file__).resolve().parents[3] / "results" / "ext" / "vio"
FORMS = {"round 12": {}, "variant 7": dict(theta_rw_deg_per_sqrt_s=0.065, scale_rw_per_sqrt_s=0.0016), "scale only": dict(scale_rw_per_sqrt_s=0.0016)}
KINDS, AGL, DT = ("VIO, positions", "VIO, velocity summed up", "S1's model", "no VIO error"), 100.0, 0.5


def fly(a):
    path, kind, seed, form = a
    z = np.load(path); k = float(z["agl"]) / AGL; t = np.arange(z["t"][0], z["t"][-1], DT); at = lambda q: np.stack([np.interp(t, z["t"], z[q][:, i]) for i in (0, 1)], 1) / k
    xy, vio, vel, yaw, rng = at("true"), at("vio"), at("vel"), np.interp(t, z["t"], np.unwrap(z["yaw"])), np.random.default_rng([seed, int(Path(path).stem)]); t = t - t[0]
    if kind == "S1's model":
        odo = rf.s1_odometry(t, np.column_stack([xy, np.full(len(xy), AGL)]), rng, bias_mps=0.05)
    else:
        odo = {"VIO, positions": vio, "VIO, velocity summed up": vel, "no VIO error": xy}[kind] + np.cumsum(rng.normal(0, 0.05, xy.shape), 0)
    far = lambda q: np.hypot(*(q[-1] - q[0])); assert abs(far(odo) / far(xy) - 1) < 0.2, (path, kind, far(odo), far(xy))
    err = rf.persistent_errors(t, rng); flt = rf.make_filter(xy[0] + rng.normal(0, 2, 2), 3.0, dict(map_bias_bound_m=4.0, status="measured"), 1.0, **FORMS[form]); dz, out = rf.BARO_BIAS_M, []
    for i in range(len(xy)):
        r = rf.rot_z(yaw[i]); r_est = rf.rot_z(err[i][2]) @ r @ rf.rot_x(err[i][0]) @ rf.rot_y(err[i][1]); g = lambda q, h: attitude.boresight(q)[:2] * h / -attitude.boresight(q)[2]
        p = xy[i] + g(r, AGL) - g(r_est, AGL + dz) + rng.normal(0, hc.NOISE_M, 2)
        f = dict(t=t[i], odo_x=odo[i][0], odo_y=odo[i][1], v2_reason="", v2_est_x=p[0], v2_est_y=p[1], v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, AGL + dz).ravel().tolist())); o = flt.step(f)
        out.append((o["pl"], math.hypot(o["est_x"] - xy[i][0], o["est_y"] - xy[i][1]), o["reason"] == "anchor_alarm", o["anchor_stat"]))
    pl, e, al, st = np.array(out, float).T
    return Path(path).stem, kind, t[-1] / 3600, int(al.sum()), 100 * (pl < 15).mean(), e.max(), int(((e > 15) & (pl < 15)).sum()), int((e > pl).sum()), 100 * (st > 6).mean(), np.hypot(*np.diff(xy, axis=0).T).mean() / DT, t[al > 0].round().astype(int).tolist()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--seeds", type=int, default=20); ap.add_argument("--form", choices=list(FORMS), default="round 12"); a = ap.parse_args(); P = sorted(map(str, DATA.glob("*.npz")))
    with Pool(a.workers) as pool:
        R = pool.map(fly, [(p, k, s, a.form) for p in P for k in KINDS for s in range(a.seeds)], chunksize=4)
    print("| Stretch (speed at 100 m) | Odometry | False alarms per hour | Available | Worst error | Hazardous / misleading |\n|---|---|---|---|---|---|")
    for p in [Path(q).stem for q in P] + ["all"]:
        for k in KINDS:
            q = [r for r in R if r[1] == k and p in (r[0], "all")]
            print(f"| {p} ({np.mean([r[9] for r in q]):.0f} m/s) | {k} | {sum(r[3] for r in q) / sum(r[2] for r in q):.1f} ({sum(r[3] for r in q)} in {sum(r[2] for r in q):.1f} h) | {np.mean([r[4] for r in q]):.1f} % | {max(r[5] for r in q):.1f} m | {sum(r[6] for r in q)} / {sum(r[7] for r in q)} |")

    print("\nWhen the alarms came (s into the stretch, all seeds; the seeds share one VIO run, so alarms at one time are one event):")
    for p in [Path(q).stem for q in P]:
        for k in KINDS[:2]:
            print(f"- {p}, {k}: {sorted(x for r in R if r[0] == p and r[1] == k for x in r[10])}")


if __name__ == "__main__":
    main()
