"""Control for the second way (results/second_door/PASS_MARKS.md, K6b): windows that do not hold the true place, new seeds, the 13 wide areas and the six one-date areas. Every match taken over 10 m off is wrong.
Usage: python second_door_away.py [--workers 4]"""
import argparse
import json
import math
from multiprocessing import Pool

import india_wide as W                                                           # first: thread limits, paths
import numpy as np

import india
import india_onedate as O
import india_places as I
import repeats

OUT, SEED, OUTSIDE_M = india.ROOT / "results" / "second_door" / "away.json", 20261226, 15.0
_photo, ONE = O.photo, list(O.AREAS)


def series(a):
    """One picture of one square, lines of patches 20 m apart, the window moved by (dx, dy)."""
    kind, area, i, s, k, dx, dy = a; M = _photo(area)[0] if kind == "one" else next(g for j, _, g in W.squares(area) if j == i)
    A = O.fine(M); B = O.fine(O.made(M, s, (sum(map(ord, area)) % 997, 1000 + 10 * i + k))); m = repeats.Map(A, I.R); n, half = A.shape[0], (I.SEARCH - I.N) // 2; u, v = round(dx / I.R), round(dy / I.R); out = []; first = 0; windows = 0; shut = 0
    for y in range(165, n - I.N - 40, 250):
        for x in range(50, n - I.N - 40, round(20 / I.R)):
            x0, y0 = x - half + u, y - half + v
            if 0 <= x0 <= n - I.SEARCH and 0 <= y0 <= n - I.SEARCH:
                windows += 1; q = I.look(A, m.e, B, x, y, x0, y0); ok, ag, _ = O.shares([q]); first += int(ok[0])
                if ag[0]:
                    c, d = int(round(x + q[2] / I.R)), int(round(y + q[3] / I.R)); inside = 0 <= c <= n - I.N and 0 <= d <= n - I.N; z = m.likeness(c, d, I.N)[0] if inside else 1.0; out.append([x, y, round(q[2], 1), round(q[3], 1), round(z, 3)])
    return dict(area=area, kind=kind, square=i, s=s, dx=round(dx, 1), dy=round(dy, 1), windows=windows, first=first, second=out)


def stories(w):
    n = 0
    for y in {q[1] for q in w}:
        l = sorted(q for q in w if q[1] == y); n += sum(l[i + 2][0] - l[i][0] <= 100 / I.R and max(math.hypot(l[i][2] - l[j][2], l[i][3] - l[j][3]) for j in (i + 1, i + 2)) <= 6 for i in range(len(l) - 2))
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args(); O.register(); [_photo(x) for x in ONE]; rng = np.random.default_rng(SEED); J = []; edge = (I.SEARCH - I.N) / 2 * I.R + OUTSIDE_M
    for kind, area, i in [("wide", a_, i) for a_ in W.AREAS for i, _, _ in W.squares(a_)] + [("one", a_, 0) for a_ in ONE]:
        for f in (0.5, 1.0):
            for k in range(4):
                while True:
                    r, phi = rng.uniform(80, 260), rng.uniform(0, 2 * math.pi); dx, dy = r * math.cos(phi), r * math.sin(phi)
                    if max(abs(dx), abs(dy)) >= edge:
                        break
                J.append((kind, area, i, f * W.STRENGTH, k, dx, dy))
    with Pool(a.workers) as pool:
        R = pool.map(series, J, chunksize=2)
    OUT.write_text(json.dumps(R)); print("| Area | Windows | First way | Second way | of these over 10 m off | with the rule | with the rule, over 10 m off | Repeating stories, second way / with the rule |\n|" + "---|" * 8)
    for area in list(dict.fromkeys(r["area"] for r in R)) + ["all"]:
        q = [r for r in R if area in (r["area"], "all")]; n = sum(r["windows"] for r in q); far = lambda r: [w for w in r["second"] if math.hypot(w[2], w[3]) > 10]; rule = lambda w: [x for x in w if x[4] < repeats.LIMIT]; S = lambda f: sum(f(r) for r in q)
        print(f"| {area} | {n:,} | {S(lambda r: r['first'])} | {S(lambda r: len(r['second']))} | {S(lambda r: len(far(r)))} | {S(lambda r: len(rule(r['second'])))} | {S(lambda r: len(rule(far(r))))} ({100 * S(lambda r: len(rule(far(r)))) / max(n, 1):.4f} %) | {S(lambda r: stories(far(r)))} / {S(lambda r: stories(rule(far(r))))} |")
