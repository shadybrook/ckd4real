"""Harder test for odometry that is wrong without saying so: stronger and longer false speeds, many fresh starts, and matches only where a flying matcher would look. Marks: results/weather/PASS_MARKS.md, "harder test".
Round 12 runs frame by frame (px4/online.py, the same outputs as nav_system.py); a match counts as absent when the filter's own prediction is over 60 m from the truth. Kept per frame, in the ignored work folder:
match used, level, error, innovation (match minus prediction, x and y; NaN without a match that passes the first gates). Every form of a higher level is worked out from these.
Usage: python weather_motion_hard.py check | run | base tune|judge"""
import json
import math
import sys
from multiprocessing import Pool

import weather_motion as wm
import weather_vio as wv
import weather_fly as wf
import evaluate_gauntlet as eg
import numpy as np
from gates import stage1

sys.path.append(str(wf.OUT.parent.parent / "px4"))
from online import OnlineFilter                                                  # noqa: E402
from nav_system import GATES                                                     # noqa: E402

SPEEDS, LENGTHS, TURNS, STARTS, SEED = (0.3, 0.5, 0.8), (30, 60, 120), (0.0, 1.0), 30, 20261228      # m/s, s, deg/s (sign drawn)
BEFORE, AFTER, SPEC_MPS, SPEC_WAYS, WINDOW_M = 20.0, 10.0, 0.05, 4, 60.0
WORK = wf.OUT.parent.parent / "data" / "swarm_work"; HARD = WORK / "motion_hard"
PART = {"tune": ("VER-1", "VER-2"), "judge": ("VER-3", "VER-4", "VER-5", "VER-7", "VER-8")}
CH = ("used", "pl", "err", "nx", "ny")


def plan(k, t):
    """All runs of a flight: (speed, seconds, turn, start, first frame, direction). First the flight as it is, then the spec's 0.05 m/s all the way, then the stretches; start, direction and turning side are shared by speeds and lengths."""
    rng = np.random.default_rng([SEED, k]); u, w, s = rng.uniform(size=STARTS), rng.uniform(0, 2 * np.pi, STARTS), rng.choice([-1, 1], STARTS); P = [(0.0, 0, 0.0, 0, 0, 0.0)] + [(SPEC_MPS, 999, 0.0, j, 0, float(w[0] + j * np.pi / 2)) for j in range(SPEC_WAYS)]
    for sec in LENGTHS:
        b = max(t[-1] - sec - AFTER - BEFORE, 0.0)
        P += [(v, sec, q * float(s[j]), j, int(np.searchsorted(t, BEFORE + b * u[j])), float(w[j])) for v in SPEEDS for q in TURNS for j in range(STARTS)]
    return P


def planted(inc, t, v, sec, turn, i0, w):
    dt = np.diff(t); on = (t[:-1] >= t[i0] - 1e-6) & (t[:-1] < t[i0] + sec - 1e-6); a = w + np.radians(turn) * (t[:-1] - t[i0]); return inc + (on * v * dt)[:, None] * np.stack([np.cos(a), np.sin(a)], 1)


def fly(rows, info):
    f = OnlineFilter((rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, info); O = np.full((len(CH), len(rows)), np.nan, np.float32)
    for i, r in enumerate(rows):
        p = f.predict_xy(r["odo_x"], r["odo_y"]); r = dict(r, v2_reason="too_far") if math.hypot(p[0] - r["true_x"], p[1] - r["true_y"]) > WINDOW_M else r
        o = f.step({k: v for k, v in r.items() if k not in ("true_x", "true_y")}); O[:3, i] = o["used"], o["pl"], math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"])
        if stage1(r, GATES)[0]:
            O[3:, i] = r["v2_est_x"] - p[0], r["v2_est_y"] - p[1]
    return O


def job(a):
    name, k, ground, c, infos = a; out = HARD / name.split("_")[0] / f"{name}_{k}_{ground}.npz"
    if not out.exists():
        t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0); P = plan(k, t); X = np.stack([[fly(wv.rows_of(c, planted(inc, t, v, sec, q, i0, w)), info) for v, sec, q, _, i0, w in P] for info in infos.values()])
        out.parent.mkdir(parents=True, exist_ok=True); np.savez(out.with_suffix(".tmp.npz"), t=t, plan=np.array(P), x=X); out.with_suffix(".tmp.npz").rename(out)
    return name


def flights(part, grounds=wm.GROUND):
    for b in PART[part]:
        for p in sorted((HARD / b).glob("*.npz")):
            if p.stem.rsplit("_", 1)[1] in grounds:
                z = np.load(p); yield p.stem, p.stem.rsplit("_", 1)[1], z["t"], z["plan"], z["x"]


def bad(x, pl):
    """Per run: hazardous outputs, misleading outputs, trusted outputs, largest error while trusted. x: (..., channels, frames)."""
    e = x[..., 2, :]; a = pl < eg.ALERT_M; return (a & (e > eg.ALERT_M)).sum(-1), (e > pl).sum(-1), a.sum(-1), np.where(a, e, 0).max(-1)


def base(part):
    R = [(g, P, *bad(x, x[:, :, 1])) for _, g, _, P, x in flights(part)]; print(f"Round 12 alone, part {part} ({', '.join(PART[part])}): {len(R)} flights of 3 grounds, {sum(len(r[1]) - 1 - SPEC_WAYS for r in R)} runs per map bound\n\n| Map bound | Direction | Speed | " + " | ".join(f"Hazardous / misleading runs, {s} s" for s in LENGTHS) + " |\n|" + "---|" * 6)
    for b, how in enumerate(("fixed 4 m", "map check's own")):
        for turning in (False, True):
            for v in SPEEDS:
                S = [tuple(sum(int((r[2 + m][b][(r[1][:, 0] == v) & (r[1][:, 1] == s) & ((r[1][:, 2] != 0) == turning)] > 0).sum()) for r in R) for m in (0, 1)) for s in LENGTHS]; print(f"| {how} | {'turning' if turning else 'fixed'} | {v} m/s | " + " | ".join(f"{h} / {m}" for h, m in S) + " |")
        q = [r[1][:, 0] > SPEC_MPS for r in R]; print(f"| {how} | all | all | **{sum(int((r[2][b][i] > 0).sum()) for r, i in zip(R, q))} hazardous, {sum(int((r[3][b][i] > 0).sum()) for r, i in zip(R, q))} misleading runs** in {sum(bool((r[2][b][i] > 0).any()) for r, i in zip(R, q))} / {sum(bool((r[3][b][i] > 0).any()) for r, i in zip(R, q))} of {len(R)} flights | | |")


def check():
    import time
    J = [j for j in wm.jobs() if j[0].startswith("VER-1")][:3]; t0 = time.time(); n = 0
    for name, k, g, c, infos in J:
        t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0); rows = wv.rows_of(c, inc)
        for info in infos.values():
            o = wv.navigate(rows, info); m, pl, pred, e = wv.measure(rows, o); O = fly(rows, info); n += 1; assert m["far"] == 0 and np.allclose(O[1], pl, atol=1e-3) and np.allclose(O[2], e, atol=1e-3) and (O[0] == [q["used"] for q in o]).all()
        for v, sec, q, j, i0, w in plan(k, t)[5::97]:
            d = planted(inc, t, v, sec, q, i0, w) - inc; L = np.hypot(*d.T).sum(); assert abs(L - v * min(sec, t[-1] - t[i0])) < v * 0.51, (L, v, sec)
    print("frame by frame equals nav_system.py:", n, f"flights; {(time.time() - t0) / n / 2:.3f} s a run"); T = [j[3]["t"][-1] for j in wm.jobs() if j[2] == "clear"]; print(f"flights last {min(T):.0f} to {max(T):.0f} s; runs in all: {len(plan(1, np.arange(0, 170, .5))) * 288}")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        with Pool(4) as pool:
            for i, n in enumerate(pool.imap(job, wm.jobs())):
                print(i + 1, n, flush=True) if i % 12 == 11 else None
    else:
        check() if sys.argv[1] == "check" else base(sys.argv[2])
