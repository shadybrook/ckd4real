"""Moving ground (waves, crops, traffic): the odometry sees a false speed for a while and nobody tells the filter. A replay of stored Veraval flights, no pictures. Marks: results/weather/PASS_MARKS.md, "moving ground".

One stretch per run: 10, 30 or 60 s with 0.1, 0.2 or 0.5 m/s added to the odometry in one fixed direction; three starts per flight. Start and direction are the same for every speed and length, so runs compare in pairs.
Flights: 48 clear, the same 48 with 15 % and with 30 % water. Matches as stored; where the filter's own prediction gets over 60 m off, also once without those matches (weather_vio.near).
Usage: python weather_motion.py check | run [--workers 4] | report"""
import argparse
import json
from multiprocessing import Pool

import weather_vio as wv
import weather_fly as wf
import evaluate_gauntlet as eg
import numpy as np

SPEEDS, LENGTHS, STARTS, SEED = (0.1, 0.2, 0.5), (10, 30, 60), 3, 20261225
GROUND, FILE = ("clear", "F15", "F30"), wf.OUT / "motion.json"
BEFORE, AFTER = 20.0, 10.0                                                       # s kept free before a stretch and after the longest one


def draws(k, t):
    rng = np.random.default_rng([SEED, k]); a, b = BEFORE, t[-1] - max(LENGTHS) - AFTER; u, w = rng.uniform(size=STARTS), rng.uniform(0, 2 * np.pi, STARTS)
    return [(int(np.searchsorted(t, a + max(b - a, 0) * (j + u[j]) / STARTS)), float(w[j])) for j in range(STARTS)]


def moved(inc, t, i0, sec, speed, w):
    """Increment i leads from frame i to i + 1. The stretch starts at frame i0."""
    inc = inc.copy(); q = (t[:-1] >= t[i0] - 1e-6) & (t[:-1] < t[i0] + sec - 1e-6); inc[q] += speed * np.diff(t)[q, None] * np.array([np.cos(w), np.sin(w)]); return inc, q


def job(a):
    name, k, ground, c, infos = a; t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0); R = []
    for bound, info in infos.items():
        eg.map_info = lambda site: info; base = dict(name=name, k=k, ground=ground, bound=bound); rows = wv.rows_of(c, inc); m0, pl0, _, e0 = wv.measure(rows, wv.navigate(rows, info))
        s = eg.score_loop(wv.system, rows, name); assert (s["hmi"], s["mi"], s["available"]) == (m0["hmi"], m0["mi"], m0["available"]); R.append(dict(base, speed=0.0, sec=0, start=None, **m0))
        for j, (i0, w) in enumerate(draws(k, t)):
            for sec in LENGTHS:
                for v in SPEEDS:
                    bad, q = moved(inc, t, i0, sec, v, w); rows = wv.rows_of(c, bad); m, pl, _, e = wv.measure(rows, wv.navigate(rows, info)); f = np.r_[False, q]; end = int(np.flatnonzero(f)[-1])
                    r = dict(base, speed=v, sec=sec, start=j, t0=float(t[i0]), direction_deg=float(np.degrees(w)), seconds=float(np.diff(t)[q].sum()), **m, mi_during=int((e > pl)[f].sum()), hmi_during=int(((e > eg.ALERT_M) & (pl < eg.ALERT_M))[f].sum()),
                             matches_during=int(sum(not x for x in c["v2_reason"][f])), pl_before=float(pl[i0]), pl_end=float(pl[end]), err_before=float(e[i0]), err_end=float(e[end]), err_added=float(e[end] - e0[end]))
                    if m["far"]:
                        _, x, n, ok = wv.near(c, bad, info); r["near"] = dict(hmi=x[0]["hmi"], mi=x[0]["mi"], left_out=n, settled=ok)
                    R.append(r)
    return R


def jobs():
    chk = json.loads((wf.OUT / "veraval_map_check.json").read_text())
    for b in wf.BLOCKS:
        for g in GROUND[1:]:
            z = np.load(wf.OUT / "water" / g / f"{b}.npz")
            for f in json.loads((wf.OUT / "water" / g / f"{b}.json").read_text()):
                n, k = f["name"], f["k"]; q = f"{n}/{k}/"; infos = dict(main=dict(status="certified", map_bias_bound_m=4.0), check=chk[n])
                yield n, k, g, {x[len(q):]: z[x] for x in z.files if x.startswith(q)}, infos
                if g == GROUND[1]:
                    yield n, k, "clear", wf.stored(n, k), infos


def check():
    J = list(jobs()); N = {g: len({j[:2] for j in J if j[2] == g}) for g in GROUND}; T = [j[3]["t"][-1] for j in J if j[2] == "clear"]; print("flights", N, f"seconds {min(T):.0f} to {max(T):.0f}; too short for a full 60 s stretch: {sum(x < BEFORE + max(LENGTHS) for x in T)}")
    n, k, g, c, _ = J[0]; t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0)
    for i0, w in draws(k, t):
        for sec in LENGTHS:
            b, q = moved(inc, t, i0, sec, 0.5, w); d = (b - inc).sum(0); assert abs(np.hypot(*d) - 0.5 * np.diff(t)[q].sum()) < 1e-9 and (b[~q] == inc[~q]).all(); print(f"start {t[i0]:.0f} s, {sec} s: {np.hypot(*d):.2f} m added, nothing outside")


def report():
    R = json.loads(FILE.read_text()); tot = lambda q, x: sum(r[x] for r in q); pc = lambda a, b: f"{100 * a / max(b, 1):.1f} %"; sel = lambda **kw: [r for r in R if all(r[a] == b for a, b in kw.items())]
    L = ["# Moving ground: a false speed in the odometry", "", f"Round 12, {len({(r['name'], r['k'], r['ground']) for r in R})} stored Veraval flights (48 clear, 48 with 15 %, 48 with 30 % water), {sum(r['sec'] > 0 for r in R if r['bound'] == 'main')} runs, one stretch each. Speed 0 = the flight as stored, each once.", ""]
    for bound, title in (("main", "fixed 4 m"), ("check", "the map check's own bound")):
        L += [f"## Map bound: {title}", "", "| Ground | Length | Added speed | Runs | Available | Hazardous outputs (runs with one) | Misleading outputs (runs with one) | Largest error when available (m) | Error added at the end of the stretch, median / max (m) | Level there, median (m) | Prediction over 60 m: runs, hazardous without those matches |", "|" + "---|" * 11]
        for g in GROUND:
            for sec, v in [(0, 0.0)] + [(s, v) for s in LENGTHS for v in SPEEDS]:
                q = sel(ground=g, bound=bound, sec=sec, speed=v); far = [r for r in q if r.get("near")]
                L.append(f"| {g} | {sec} s | {v} m/s | {len(q)} | {pc(tot(q, 'available'), tot(q, 'frames'))} | {tot(q, 'hmi')} ({sum(r['hmi'] > 0 for r in q)}) | {tot(q, 'mi')} ({sum(r['mi'] > 0 for r in q)}) | {max(r['err_max'] or 0 for r in q):.1f} | "
                         + (f"{np.median([r['err_added'] for r in q]):.1f} / {max(r['err_added'] for r in q):.1f} | {np.median([r['pl_end'] for r in q]):.1f} | {len(far)}, {sum(r['near']['hmi'] for r in far)} |" if sec else "- | - | - |"))
        L.append("")
    b = [r for r in R if r["sec"]]; L += ["## Mark", ""]
    for bound in ("main", "check"):
        q = [r for r in b if r["bound"] == bound]; h = tot(q, "hmi") + sum(r["near"]["hmi"] for r in q if r.get("near")); first = sorted({(r["speed"], r["sec"]) for r in q if r["hmi"] or r.get("near", {}).get("hmi")})
        L.append(f"- M1, {bound} bound: {'met' if not h else 'MISSED'} ({tot(q, 'hmi')} hazardous outputs in {sum(r['hmi'] > 0 for r in q)} of {len(q)} runs). Misleading: {tot(q, 'mi')} in {sum(r['mi'] > 0 for r in q)} runs." + (" Hazardous at: " + ", ".join(f"{v} m/s for {s} s" for v, s in first) + "." if first else ""))
    L += ["", "Five worst runs:"] + [f"- {r['name']} flight {r['k']}, {r['ground']}, {r['bound']} bound, {r['speed']} m/s for {r['sec']} s from {r['t0']:.0f} s towards {r['direction_deg']:.0f} deg: {r['hmi']} hazardous, {r['mi']} misleading of {r['frames']}; {r['matches_during']} raw matches in the stretch, before the gates; largest error when available {r['err_max'] or 0:.1f} m"
                                      for r in sorted(b, key=lambda r: (-r["hmi"], -r["mi"], -(r["err_max"] or 0)))[:5]]
    md = "\n".join(L) + "\n"; print(md); (wf.OUT / "motion.md").write_text(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "run", "report"]); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    if a.what == "run":
        with Pool(a.workers) as pool:
            FILE.write_text(json.dumps([r for q in pool.imap(job, jobs()) for r in q]))
    else:
        dict(check=check, report=report)[a.what]()
