"""The second way (repeats.py: both matchers agreeing count where the map does not look like itself within 200 m) on real drone photos. Marks: results/second_door/REAL_MARKS.md
Usage: python second_real.py run [--workers 4]      -> results/second_door/real_flights.json      python second_real.py score"""
import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import replay_flight as rf                                                       # noqa: E402  first: sets the paths
import ltc_run as L                                                              # noqa: E402
import ohio_run as O                                                             # noqa: E402
import repeats                                                                   # noqa: E402

OUT = rf.HERE.parents[2] / "results" / "second_door" / "real_flights.json"; sr = O.sr


class Scaled:
    """repeats.Ground in the matcher's metres: k times higher up everything is k times larger, the 200 m too (as replay_flight.FrontEnd scales the matchers)."""

    def __init__(self, tex):
        self.k = tex.res / rf.MAP_RES_M; self.g = repeats.Ground(SimpleNamespace(data=tex.data, res=rf.MAP_RES_M))

    def stable(self, x, y, half_m):
        return self.g.stable(x / self.k, y / self.k, half_m / self.k)


def grounds(way):
    """Which ground the front end is given: "shut", or "open" by the rule."""
    rf.ReplayMap.ground = property((lambda m: rf.NoArchive()) if way == "shut" else (lambda m: Scaled(m.map_tex)))


def rows_of(rows, fl, m):
    out = []
    for i, r in enumerate(rows):
        hit = r["match_x"] is not None and bool(O.stage1(r, O.V2)[0]); p = sr.perfect_match(fl, m, i, (r["prior_x"], r["prior_y"])) if hit else (0, 0)
        out.append(dict(source=r["fix_source"] if hit else "", off=[r["match_x"] - p[0], r["match_y"] - p[1]] if hit else None, err=math.hypot(r["est_x"] - r["true_x"], r["est_y"] - r["true_y"]), pl=r["pl"], used=bool(r["used"])))
    return out


def german(way):
    grounds(way); fl, m = rf.Flight.load(L.WORK / "flight"), rf.ReplayMap.load(L.WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; fl.a["r_wc_meas"] = fl.a["true_r_wc"].copy()
    rows, _ = rf.replay(fl, m, k, over=dict(L.matcher_metres(k), **L.INS)); return rows_of(rows, fl, m)


def ohio(a):
    f, draw, way = a; grounds(way); fl, m = rf.Flight.load(O.WORK / f"flight{f}"), rf.ReplayMap.load(O.WORK / "map"); rng = np.random.default_rng([2026, f, draw]); A = fl.a; off = O.batch_s0.make_prior(rng.uniform(0, 2 * math.pi, 4))
    A["prior_xy"] = A["true_xyz"][:, :2] + np.array([off("drift", t, rng) for t in A["t"]]); A["odo_xy"] = rf.exam_odometry(A["t"], A["true_xyz"][:, :2], rng); fl.meta["init_xy"] = A["prior_xy"][0].tolist()
    A["z_meas"] = rf.degrade_height(A["true_xyz"][:, 2], rng); A["r_wc_meas"] = rf.degrade_attitude(A["t"], A["true_r_wc"], rng); rows, _ = rf.replay(fl, m, 1.0); return rows_of(rows, fl, m)


def away(a):
    """German pictures, each searched where the flight was some seconds later (wrapping round), at least 1 km off: whatever is taken is wrong."""
    shift, part = a; grounds("open"); fl, m = rf.Flight.load(L.WORK / "flight"), rf.ReplayMap.load(L.WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; A, front, R = fl.a, rf.FrontEnd(fl.cam(0), m, k), []
    ground = lambda p: float(np.ravel(m.map_dem.sample(np.array([p[0]]), np.array([p[1]])))[0])
    for i in range(part, len(fl), 2):
        t, u = A["true_xyz"][i], A["true_xyz"][(i + shift) % len(fl)]; front.cam = fl.cam(i)
        if math.hypot(t[0] - u[0], t[1] - u[1]) < 1000:
            continue
        try:
            r = front.fix(fl.image(i), np.array([u[0], u[1], t[2] - ground(t) + ground(u)]), rf.body_from_camera(A["true_r_wc"][i]))
        except ValueError as x:                                                  # the camera would be below the highest hill of the map
            assert "below the highest terrain" in str(x); continue
        R.append(r["fix_source"] if O.stage1(r, O.V2)[0] else "")
    return R


def job(a):
    return a, dict(german=german, ohio=ohio, away=away)[a[0]](a[1])


def run(workers):
    assert not OUT.exists(), "run once"
    J = [("german", "open"), ("german", "shut")] + [("away", (s, p)) for s in (60, 120) for p in (0, 1)] + [("ohio", (f, d, w)) for w in ("shut", "open") for f in (1, 2) for d in range(10)]
    with Pool(workers) as p:
        R = p.map(job, J, chunksize=1)
    OUT.write_text(json.dumps([dict(job=list(a), rows=r) for a, r in R]))


def score():
    D = json.loads(OUT.read_text()); W = [s for d in D if d["job"][0] == "away" for s in d["rows"]]; print(f"wrong places: {len(W)} windows, taken by the first way {W.count('v2')}, by the second {W.count('agree')}\n\n| Flight | Second way | Pictures | First way: taken, over 10 m / over the wrong-place limit off | Second way alone: taken, over 10 m / over the wrong-place limit off | Trusted | Hazardous | Misleading | Largest error while trusted |\n|" + "---|" * 9)
    k = rf.ReplayMap.load(L.WORK / "map").info["scale_k"]
    for name, way, R in [("Germany", w, d["rows"]) for w in ("shut", "open") for d in D if d["job"] == ["german", w]] + [("Ohio, 100 m, 2 x 10 draws", w, [r for d in D if d["job"][0] == "ohio" and d["job"][1][2] == w for r in d["rows"]]) for w in ("shut", "open")]:
        o = {s: np.array([r["off"] for r in R if r["source"] == s], float).reshape(-1, 2) for s in ("v2", "agree")}; shift = np.median(np.concatenate(list(o.values())), 0) if "Ohio" in name else np.zeros(2); lim = 10 * (k if name == "Germany" else 1); far = {s: f"{int((np.hypot(*(q - shift).T) > 10).sum())} / {int((np.hypot(*(q - shift).T) > lim).sum())}" for s, q in o.items()}; worst = {s: float(np.hypot(*(q - shift).T).max(initial=0)) for s, q in o.items()}
        e, p = np.array([r["err"] for r in R]), np.array([r["pl"] for r in R]); ok = p < 15; print(f"| {name} | {way} | {len(R)} | {len(o['v2'])}, {far['v2']} (largest {worst['v2']:.1f} m) | {len(o['agree'])}, {far['agree']} (largest {worst['agree']:.1f} m) | {100 * ok.mean():.1f} % | {int((ok & (e > 15)).sum())} | {int((e > p).sum())} | {e[ok].max(initial=0):.1f} m |")
    print(f"\nScale of the German flight: {k:.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("run", "score")); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args(); run(a.workers) if a.what == "run" else score()
