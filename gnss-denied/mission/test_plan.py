"""Checks without a flight. Run: python test_plan.py"""
import copy
import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "sim" / "s0"), str(ROOT / "mission")]
import numpy as np                                                               # noqa: E402

import plan as P                                                                 # noqa: E402
from frames import Camera                                                        # noqa: E402
from decisions import DecisionLog                                                    # noqa: E402

CAM = Camera()


class Flat:                                                                      # a small flat piece of the earth, for the tests only
    k = math.pi / 180 * 6378137.0; to_xy = lambda s, lat, lon: ((lon - 70) * s.k * math.cos(math.radians(21)), (lat - 21) * s.k); to_latlon = lambda s, x, y: (21 + y / s.k, 70 + x / s.k / math.cos(math.radians(21)))


F = Flat(); ll = lambda *q: list(F.to_latlon(*q))
GOOD = dict(name="test", takeoff=ll(400, 300), takeoff_sigma_m=3.0, landing=ll(410, 300), area=[ll(*q) for q in ((450, 400), (1050, 400), (1050, 800), (450, 800))], height_m=100.0, speed_mps=5.0, side_overlap=0.3)


def fly(L, step=2.0):
    return [l.a + np.linspace(0, 1, max(2, int(l.length / step)))[:, None] * (l.b - l.a) for l in L]


def views(L):
    q = [(p, l.heading) for l, T in zip(L, fly(L)) for p in T]; return [a for a, _ in q], [b for _, b in q]


def main():
    f = tempfile.mkdtemp() + "/p.json"; open(f, "w").write(json.dumps(GOOD)); p = P.read(f); L = P.legs(p, F, CAM); kinds = [l.kind for l in L]
    assert kinds[0] == "out" and kinds[-1] == "home" and kinds[1:-1] == ["line", "cross"] * (len(kinds[1:-1]) // 2) + ["line"], kinds
    assert all(np.allclose(a.b, b.a) for a, b in zip(L[:-1], L[1:])) and np.allclose(L[0].a, (400, 300), atol=1e-3) and np.allclose(L[-1].b, (410, 300), atol=1e-3)
    area = [F.to_xy(*q) for q in p["area"]]; assert P.seen(area, *views(L), CAM, 100.0) > 0.999
    for A in ([(0, 0), (600, 100), (500, 500), (200, 300)], [(0, 0), (500, 0), (500, 400), (300, 400), (300, 150), (0, 150)], [(0, 0), (700, 0), (700, 30), (0, 30)]):      # slanted, with a notch, narrow
        for h in (None, 37.0):
            W = P.lines(A, 98.0, h); C = [P.Leg("line", *w) for w in W]; assert P.seen(A, *views(C), CAM, 100.0) > 0.99, (A, h)
            u = np.array([-(W[0][1] - W[0][0])[1], (W[0][1] - W[0][0])[0]]); u = u / np.hypot(*u); assert all(0 < (b[0] - a[0]) @ u <= 98.0 + 1e-6 for a, b in zip(W[:-1], W[1:])), "lines too far apart"
    T = fly(L); R = P.turns_flown(L, T); assert len(R) == len(L) - 1 and all(r["right"] for r in R)
    M = [np.c_[q[:, 0], 2 * L[1].a[1] - q[:, 1]] if i == 2 else q for i, q in enumerate(T)]; R = P.turns_flown(L, M); assert [r["right"] for r in R[:3]] == [True, False, False], "a turn to the wrong side has to show"      # the cross leg flown mirrored
    assert P.turns_flown(L, T[:3] + [T[3][:1]] * (len(T) - 3))[2]["right"] is None, "not flown is not right"
    assert abs(P.off_route(L, 1, L[1].a + [0, 7.0])[0] - 7.0) < 1e-6 and P.on_map([(100, 100), (900, 900)], 1000, 60) and not P.on_map([(100, 100), (950, 900)], 1000, 60)
    for k, v in (("height_m", 5.0), ("height_m", "high"), ("takeoff_sigma_m", 10.0), ("side_overlap", 1.0), ("takeoff", [95.0, 70.0]), ("landing", [21.0, math.nan]), ("area", GOOD["area"][:2]), ("speed_mps", None)):
        try:
            P.check(dict(copy.deepcopy(GOOD), **{k: v}))
        except ValueError:
            continue
        raise AssertionError((k, v, "should be refused"))
    for k in P.NEED:
        try:
            P.check({a: b for a, b in GOOD.items() if a != k}); raise AssertionError(k)
        except ValueError:
            pass
    D = DecisionLog(); D.leg(0, 1, L[1], P.turns(L)[0]); o = dict(est_x=1, est_y=2, pl=9.0, used=True)
    for i, (q, why) in enumerate([(o, None), (o, None), (dict(o, used=False), "weak_peak"), (dict(o, used=False), "weak_peak"), (dict(o, used=False, pl=20.0), "weak_peak")]):
        D.frame(i, q, why)
    assert [r["what"] for r in D.rows] == ["leg", "trust", "trust", "trust"] and D.rows[-1]["on"] == "nothing" and D.rows[2]["match"] == "refused: weak_peak"; D.frame(30, dict(o, used=False)); assert D.rows[-1]["on"] == "motion alone"
    n = sum(l.length for l in L); print(f"plan, lines, turns, log: all checks pass; example: {kinds.count('line')} lines, {n / 1000:.2f} km, {n / p['speed_mps'] / 60:.1f} min at {p['speed_mps']:.0f} m/s, area {0.6 * 0.4:.2f} km2")


if __name__ == "__main__":
    main()
