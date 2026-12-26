"""Camera delay: the picture taken at t is paired with the attitude and odometry of t + d. A replay of the stored gust flights L2 and L3, no rendering. Marks: results/weather/PASS_MARKS.md.

Geometry of realism.apply_timing: every fix moves by the attitude change within d (onboard sensitivities, linear), truth and odometry go on to t + d. The matches themselves stay as stored.
Usage: python weather_delay.py check | run --system round12|round17 [--workers 4] | report"""
import argparse
import json
import math
import sys
from multiprocessing import Pool

import numpy as np

import weather_vio as wv                                                        # reads --system, brings the right filter
import evaluate_gauntlet as eg
import realism
from gates import stage1

LEVELS, DELAYS, DIR = ("L2", "L3"), (0, 20, 50), wv.OUT / "delay"


def loop_for(k, spec):
    """The flown loop, from its seeds. apply_timing checks it against the stored track."""
    return realism.WeatherLoop(realism.loop_of(k).p, dict(realism.SPEC, **spec), k)


def job(a):
    name, k, level, c, infos, spec = a; o = np.stack([c["odo_x"], c["odo_y"]], 1).astype(float); rows = wv.rows_of(c, np.diff(o, axis=0)); loop = loop_for(k, spec); res = []; av = np.array([not r["v2_reason"] for r in rows])
    pos = lambda q, x, y: np.array([[math.nan if r[x] is None else r[x], math.nan if r[y] is None else r[y]] for r in q], float); F, T = pos(rows, "v2_est_x", "v2_est_y"), pos(rows, "true_x", "true_y")
    for ms in DELAYS:
        q = realism.apply_timing(rows, k, dict(offset_ms=float(ms), jitter_ms=0.0, drift_ms_per_min=0.0), loop=loop); G, U = pos(q, "v2_est_x", "v2_est_y"), pos(q, "true_x", "true_y")
        turn, both = np.hypot(*(G - F).T)[av], np.hypot(*((G - U) - (F - T)).T)[av]
        for bound, info in infos.items():
            eg.map_info = lambda site: info; s = eg.score_loop(wv.system, q, name); e = s.pop("errs_available"); rng = np.random.default_rng([eg.INJ_SEED, k])
            res.append(dict(name=name, k=k, level=level, delay_ms=ms, bound=bound, **s, err_max=max(e) if e else None, attack={x: eg.score_loop(wv.system, eg.inject(q, sp, rng), name)["hmi"] for x, sp in eg.INJECT.items()},
                            turn=[round(float(x), 3) for x in turn] if bound == "main" else None, both=[round(float(x), 3) for x in both] if bound == "main" else None))
    return res


def jobs():
    for place in wv.places():
        for name, k, lv, c, infos in wv.flights(place):
            if lv in LEVELS:
                spec = next(f for f in json.loads((wv.OUT / "gusts" / lv / f"{place}.json").read_text()) if (f["name"], f["k"]) == (name, k))["spec"]; yield name, k, lv, c, infos, spec


def check():
    """Zero delay changes nothing; the linear shift equals exact geometry on a flight in 12 m/s of wind."""
    import attitude
    J = [next(j for j in jobs() if j[2] == "L3" and j[0].startswith("VER") == v) for v in (True, False)]
    for name, k, lv, c, infos, spec in J:
        rows = wv.rows_of(c, np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0)); loop = loop_for(k, spec); z = realism.apply_timing(rows, k, dict(offset_ms=0.0, jitter_ms=0.0, drift_ms_per_min=0.0), loop=loop)
        assert all(a[q] == b[q] for a, b in zip(rows, z) for q in a); E = []
        for r in rows[::5]:
            r0, r1 = loop._state(r["t"])[2], loop._state(r["t"] + 0.05)[2]; f = lambda m: attitude.boresight(m)[:2] * 100 / -attitude.boresight(m)[2]; w = realism._rotvec(r0.T @ r1); y = w[2] / r0[2, 2]
            E.append(np.linalg.norm(f(r1) - f(r0) - attitude.sensitivity(r1, 100.0)[:, :3] @ -np.array([w[0] - r0[2, 0] * y, w[1] - r0[2, 1] * y, y])))
        print(f"{name} flight {k}: loop rebuilt, zero delay unchanged; linear against exact shift at 50 ms: 95 % {np.percentile(E, 95):.3f} m, max {max(E):.3f} m"); assert np.percentile(E, 95) < 0.1


def run(workers):
    DIR.mkdir(parents=True, exist_ok=True)
    with Pool(workers) as pool:
        R = [r for q in pool.imap(job, jobs()) for r in q]
    (DIR / f"{wv.SYSTEM}.json").write_text(json.dumps(R)); print(f"{wv.SYSTEM}: {len(R)} runs")


def report():
    R = {s: json.loads((DIR / f"{s}.json").read_text()) for s in ("round12", "round17") if (DIR / f"{s}.json").exists()}; tot = lambda q, k: sum(r[k] for r in q)
    L = ["# Camera delay of 20 and 50 ms", "", "Stored gust flights L2 and L3 replayed, delay constant and unknown to the filter. Fix error added: by turning alone / with the way flown in the delay, matched frames, median / 95 % (m).", "",
         "| Ground, bound | Level | Delay | Flights | Turning alone | With the way flown | Round 12: available, hazardous, misleading, worst error when available | Hazardous under attack, 12 | Round 17: available, hazardous, misleading, under attack |", "|" + "---|" * 9]
    for title, bound, ver in (("Veraval, fixed 4 m", "main", True), ("Veraval, map check's bound", "check", True), ("Wave sites, certificate", "main", False)):
        for lv in LEVELS:
            for ms in DELAYS:
                sel = lambda s, b=bound: [r for r in R.get(s, []) if (r["level"], r["delay_ms"], r["bound"], r["name"].startswith("VER")) == (lv, ms, b, ver)]; a, c, m = sel("round12"), sel("round17"), sel("round12", "main"); p = lambda k: (lambda v: f"{np.median(v):.1f} / {np.percentile(v, 95):.1f}")(np.concatenate([r[k] for r in m]))
                f = lambda q: f"{100 * tot(q, 'available') / tot(q, 'frames'):.1f} %, {tot(q, 'hmi')}, {tot(q, 'mi')}"; att = lambda q: sum(sum(r["attack"].values()) for r in q)
                L.append(f"| {title} | {lv} | {ms} ms | {len(a)} | {p('turn')} | {p('both')} | {f(a)}, {max(r['err_max'] or 0 for r in a):.1f} m | {att(a)} | " + (f"{f(c)}, {att(c)} |" if c else "- |"))
    L += ["", "## Marks", ""]
    for s, q in R.items():
        for b in ("main", "check"):
            z = [r for r in q if r["bound"] == b and r["delay_ms"]]; L.append(f"- {s}, {b} bound: D1 {'met' if not tot(z, 'hmi') else 'MISSED'} ({tot(z, 'hmi')} hazardous), D2 {'met' if not tot(z, 'mi') else 'MISSED'} ({tot(z, 'mi')} misleading)")
    L += ["", "Five worst runs with a delay, round 12, main bound:"] + [f"- {r['name']} flight {r['k']}, {r['level']}, {r['delay_ms']} ms: {r['hmi']} hazardous, {r['mi']} misleading of {r['frames']} frames, largest error when available {r['err_max'] or 0:.1f} m" for r in
          sorted((r for r in R["round12"] if r["bound"] == "main" and r["delay_ms"]), key=lambda r: (-r["hmi"], -r["mi"], -(r["err_max"] or 0)))[:5]]
    md = "\n".join(L) + "\n"; print(md); (wv.OUT / "delay.md").write_text(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "run", "report"]); ap.add_argument("--system", default="round12", choices=["round12", "round17"]); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    dict(check=check, run=lambda: run(a.workers), report=report)[a.what]()
