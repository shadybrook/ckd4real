"""Bad weather in the odometry: replay the stored gust flights with worse odometry, no rendering. Marks and limits: results/weather/PASS_MARKS.md, section on the odometry.

The simulator's odometry is the true motion, turned by a growing heading error, times 1 + a scale error, plus 5 cm of noise per frame (run_s0.py). The noise of each flight is taken from its stored odometry;
drift and scale are put in anew. In a dropout the odometry gives (a) no motion, or (b) the last velocity carried on; afterwards it goes on from there, so the motion lost stays lost.
Matches: as stored ("kept"); without those at frames where the filter's own prediction is over 60 m from the truth ("near", found by repeating until nothing changes, first difference first);
in a dropout also without any match while it lasts ("blind"), as when camera and odometry fail together.
Round 12 is this branch's nav_system.py. Round 17 is nav_system_memory1.py of branch gnss-denied at commit R17, unpacked into the ignored work folder; no file of it is changed.
Usage: python weather_vio.py run --system round12 [--places VER-1 ...] [--workers 1]      python weather_vio.py check"""
import argparse
import json
import math
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; OUT = ROOT / "results" / "weather"; VIO = OUT / "odometry"
R17 = "85e1096742b512bd2c1425842bf6d1f1b9b6b5d5"; R17_DIR = ROOT / "data" / "swarm_work" / "round17"
SYSTEM = sys.argv[sys.argv.index("--system") + 1] if "--system" in sys.argv else "round12"
if SYSTEM == "round17":                                                         # its own estimator comes with it
    if not (R17_DIR / R17).exists():
        R17_DIR.mkdir(parents=True, exist_ok=True); top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()
        a = subprocess.run(["git", "archive", R17, "gnss-denied/sim/s0"], cwd=top, capture_output=True, check=True); subprocess.run(["tar", "x", "-C", R17_DIR], input=a.stdout, check=True); (R17_DIR / R17).touch()
    sys.path.insert(0, str(R17_DIR / "gnss-denied" / "sim" / "s0"))
    import nav_system_memory1 as system
else:
    import nav_system as system
import evaluate_gauntlet as eg                                                  # score_loop and inject are the same in both branches
import run_s0
from gates import stage1

LEVELS, WINDOW_M, STARTS, SEED = ("L1", "L2", "L3"), 60.0, 3, 20261224
DRIFT = {"as stored": (0.5, 0.01), "heading 2": (2.0, 0.01), "heading 4": (4.0, 0.01), "scale 2x": (0.5, 0.02), "scale 5x": (0.5, 0.05)}      # deg/min, share
DROP = [(s, how) for s in (5, 10, 30) for how in ("frozen", "carried on")]
COLS = ["t", "true_x", "true_y", "prior_x", "prior_y", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m"] + [f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw", "height")]


def turned(t, d, rate, scale):
    a = np.radians(rate) / 60.0 * t[1:]; c, s = np.cos(a), np.sin(a); d = d * (1 + scale)
    return np.stack([c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]], 1)


def steps(c, rate=0.5, scale=0.01):
    """Odometry increments with another heading drift and scale error, the flight's own noise."""
    t = c["t"].astype(float); p = np.stack([c["true_x"], c["true_y"]], 1).astype(float); o = np.stack([c["odo_x"], c["odo_y"]], 1).astype(float); d = np.diff(p, axis=0)
    noise = np.diff(o, axis=0) - turned(t, d, math.degrees(run_s0.ODO_YAW_DRIFT_RAD_PER_S) * 60.0, run_s0.ODO_SCALE_ERR)
    return turned(t, d, rate, scale) + noise


def rows_of(c, inc, off=()):
    o = np.array([c["odo_x"][0], c["odo_y"][0]], float) + np.concatenate([np.zeros((1, 2)), np.cumsum(inc, 0)]); n = len(o); v = {q: c[q] for q in COLS}; off = set(off)
    return [dict({q: None if np.isnan(v[q][i]) else float(v[q][i]) for q in COLS}, odo_x=o[i, 0], odo_y=o[i, 1], v2_reason="left_out" if i in off else str(c["v2_reason"][i])) for i in range(n)]


def navigate(rows, info):
    return system.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info)


def measure(rows, out):
    """Counts as in evaluate_gauntlet.score_loop, plus how far the filter's prediction (last position plus odometry step) is from the truth."""
    T, E, O = (np.array([[r[a], r[b]] for r in q], float) for q, a, b in ((rows, "true_x", "true_y"), (out, "est_x", "est_y"), (rows, "odo_x", "odo_y"))); pl = np.array([o["pl"] for o in out])
    err = np.hypot(*(E - T).T); pred = np.r_[math.hypot(rows[0]["prior_x"] - T[0, 0], rows[0]["prior_y"] - T[0, 1]), np.hypot(*(E[:-1] + np.diff(O, axis=0) - T[1:]).T)]; av = pl < eg.ALERT_M
    return dict(frames=len(rows), available=int(av.sum()), hmi=int(((err > eg.ALERT_M) & av).sum()), mi=int((err > pl).sum()), far=int((pred > WINDOW_M).sum()), pred_p50=float(np.median(pred)), pred_p95=float(np.percentile(pred, 95)), pred_max=float(pred.max()),
                err_max=float(err[av].max()) if av.any() else None), pl, pred, err


def near(c, inc, info, always=()):
    """Leave out the matches the matcher would not have looked for. Each round settles at least one more frame from the start, so it ends."""
    off, usable = set(), [i for i in range(len(c["t"])) if not c["v2_reason"][i]]
    for n in range(200):
        rows = rows_of(c, inc, set(always) | off); out = navigate(rows, info); m = measure(rows, out); new = {i for i in usable if m[2][i] > WINDOW_M}
        if new == off:
            return rows, m, len(off - set(always)), True
        off = new                                                               # everything before the first difference is settled
    return rows, m, len(off - set(always)), False


def drops(k, t):
    rng = np.random.default_rng([SEED, k]); a, b = 20.0, t[-1] - 45.0
    return [int(np.searchsorted(t, a + (b - a) * (j + rng.uniform()) / STARTS)) for j in range(STARTS)] if b > a else []


def lost(inc, i0, n, how):
    """Frames i0 .. i0 + n - 1 get no odometry."""
    inc = inc.copy(); inc[i0 - 1:i0 - 1 + n] = 0.0 if how == "frozen" else inc[i0 - 3:i0 - 1].mean(0); return inc


def job(a):
    name, k, level, c, infos = a; res = []; t = c["t"].astype(float); hz = 1 / (t[1] - t[0])
    for bound, info in infos.items():
        eg.map_info = lambda site: info; base = dict(name=name, k=k, level=level, bound=bound)
        for d, (rate, scale) in DRIFT.items():
            inc = steps(c, rate, scale); rows = rows_of(c, inc); m = measure(rows, navigate(rows, info))[0]
            s = eg.score_loop(system, rows, name); assert (s["hmi"], s["mi"], s["available"]) == (m["hmi"], m["mi"], m["available"])
            rng = np.random.default_rng([eg.INJ_SEED, k]); att = {q: eg.score_loop(system, eg.inject(rows, sp, rng), name)["hmi"] for q, sp in eg.INJECT.items()}
            res.append(dict(base, case=d, matches="kept", **m, attack=att))
            rows, m, n, ok = near(c, inc, info)
            res.append(dict(base, case=d, matches="near", **m[0], left_out=n, settled=ok))
        inc = steps(c)
        for j, i0 in enumerate(drops(k, t)):
            for sec, how in DROP:
                n = int(round(sec * hz)); bad = lost(inc, i0, n, how); during = range(i0, i0 + n)
                for matches in ("kept", "blind"):
                    rows = rows_of(c, bad, during if matches == "blind" else ()); m, pl, pred, err = measure(rows, navigate(rows, info)); one = i0 - 1 + int(round(hz)); e = i0 + n - 1; av = pl < eg.ALERT_M
                    res.append(dict(base, case=f"dropout {sec} s, {how}", matches=matches, start=j, i0=i0, **m, pl_before=float(pl[i0 - 1]), pl_1s=float(pl[one]), pl_min=float(pl[i0:e + 1].min()), pl_end=float(pl[e]), err_before=float(err[i0 - 1]), err_end=float(err[e]),
                                    hmi_during=int((av & (err > eg.ALERT_M))[i0:e + 1].sum()), mi_during=int((err > pl)[i0:e + 1].sum())))
    return res


def places():
    return sorted({p.stem for lv in LEVELS for p in (OUT / "gusts" / lv).glob("*.npz")}, key=lambda p: (not p.startswith("VER"), p))


def flights(place):
    chk = json.loads((OUT / "veraval_map_check.json").read_text()); ver = place.startswith("VER"); w = None if ver else json.loads((ROOT / "results" / "swarm" / "wave1" / f"{place}.json").read_text())
    for lv in LEVELS:
        p = OUT / "gusts" / lv / f"{place}.npz"
        if p.exists():
            z = np.load(p)
            for f in json.loads(p.with_suffix(".json").read_text()):
                q = f"{f['name']}/{f['k']}/"; infos = dict(main=dict(status="certified", map_bias_bound_m=4.0), check=chk[f["name"]]) if ver else dict(main=dict(status=w["map_status"], map_bias_bound_m=w["map_bound_m"]))
                yield f["name"], f["k"], lv, {x[len(q):]: z[x] for x in z.files if x.startswith(q)}, infos


def check():
    """The rebuilt odometry must be the stored one, and a planted error must come back."""
    name, k, lv, c, infos = next(flights(places()[0])); o = np.stack([c["odo_x"], c["odo_y"]], 1).astype(float); info = infos["main"]
    r = rows_of(c, steps(c)); e = max(math.hypot(q["odo_x"] - o[i, 0], q["odo_y"] - o[i, 1]) for i, q in enumerate(r)); assert e < 1e-6, e; print(f"odometry rebuilt to {e:.1e} m")
    d = np.diff(np.stack([c["true_x"], c["true_y"]], 1).astype(float), axis=0); g = steps(c, 4.0, 0.05); a = np.unwrap(np.arctan2(g[:, 1], g[:, 0]) - np.arctan2(d[:, 1], d[:, 0])); t = c["t"].astype(float)
    rate = math.degrees(np.polyfit(t[1:], a, 1)[0]) * 60; sc = np.hypot(*g.T).sum() / np.hypot(*d.T).sum() - 1; assert abs(rate - 4) < 0.3 and abs(sc - 0.05) < 0.005, (rate, sc); print(f"planted 4 deg/min and 5 %: found {rate:.2f} and {100 * sc:.2f} %")
    i0 = drops(k, t)[1]; f = lost(steps(c), i0, 20, "frozen"); assert (f[i0 - 1:i0 + 19] == 0).all() and (f[i0 + 19:] == steps(c)[i0 + 19:]).all() and (f[:i0 - 1] == steps(c)[:i0 - 1]).all(); print("a dropout touches its own frames only")
    old = navigate([dict(q, odo_x=o[i, 0], odo_y=o[i, 1]) for i, q in enumerate(r)], info); new = navigate(r, info); print("largest change of the filter's output:", max(abs(a["pl"] - b["pl"]) + abs(a["est_x"] - b["est_x"]) for a, b in zip(old, new)))


def run(a):
    VIO.mkdir(parents=True, exist_ok=True); t0 = time.time()
    for place in a.places or places():
        f = VIO / f"{SYSTEM}_{place}.json"; F = list(flights(place))
        if f.exists() and {(r["name"], r["k"], r["level"]) for r in json.loads(f.read_text())} == {q[:3] for q in F}:
            continue
        with Pool(a.workers) as pool:
            R = [r for q in pool.imap(job, F[:a.first] if a.first else F) for r in q]
        if a.first:                                                             # timing only, no result is shown
            return print(f"{len(R)} runs of {a.first} flights, {time.time() - t0:.0f} s, all settled: {all(r.get('settled', True) for r in R)}")
        f.write_text(json.dumps(R)); print(f"{SYSTEM} {place}: {len(F)} flights, {len(R)} runs, total {(time.time() - t0) / 60:.0f} min", flush=True)
    print("ALL REPLAYED", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["run", "check"]); ap.add_argument("--system", default="round12", choices=["round12", "round17"]); ap.add_argument("--places", nargs="+"); ap.add_argument("--workers", type=int, default=1); ap.add_argument("--first", type=int); a = ap.parse_args()
    check() if a.what == "check" else run(a)
