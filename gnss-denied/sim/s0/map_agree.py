"""Can the other dates of a place put its map right? A map photo is moved to where the dates agree (mean of all, the map one of them), and gets a bound from dates left out. Numbers only, no pictures, no flights.
US: photo years against surveyed lidar (results/swarm/lidar_wave1.json): truth is the ground. Veraval: the dates against each other (results/india_sets/sentinel.md): truth is a date left out, as in the flights.
Marks: results/mapcheck/AGREE_MARKS.md. Usage: python map_agree.py"""
import itertools
import json
import math
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]; FLOOR = 4.0
norm = lambda v: float(np.hypot(*v)); frozen = lambda x, m: max(FLOOR, 1.5 * max(norm(x[j] - x[m]) for j in range(len(x)) if j != m) + 1.0)


def us():
    """{site: photos x 2}, error of each photo year against lidar."""
    D = json.loads((ROOT / "results/swarm/lidar_wave1.json").read_text()); out = {}
    for s, d in D.items():
        if isinstance(d, dict) and d:
            q = {}
            for k, v in d.items():
                kind, role = k.split("/", 1)
                if v and len(v) > 2 and v[2] >= 10 and (role not in q or kind == "intensity"):
                    q[role] = np.array(v[:2], float)
            if len(q) >= 3:
                out[s] = np.array(list(q.values()))
    return out


def veraval():
    """{block: 3 dates x 2} from the three direct comparisons, least squares, the first date at 0."""
    t = (ROOT / "results/india_sets/sentinel.md").read_text(); P = {}
    for b, a, c, x, y in re.findall(r"^\| (VER-\d) \| (\d{4}) - (\d{4}) \| ([-+\d.]+) / ([-+\d.]+)", t, re.M):
        P.setdefault(b, {})[a, c] = (float(x), float(y))
    out = {}
    for b, p in P.items():
        n = sorted({q for k in p for q in k}); A = np.zeros((len(p), len(n))); B = np.array(list(p.values()))
        for i, (a, c) in enumerate(p):
            A[i, n.index(a)], A[i, n.index(c)] = 1, -1
        X = np.linalg.lstsq(A[:, 1:], B, rcond=None)[0]; out[b] = np.vstack([[0, 0], X])
    return out


def bound(x, how):
    """x: dates used, map among them. Bound of the mean of them."""
    n = len(x); c = x.mean(0)
    if how == "spread":                                                          # largest distance of a date from the mean of the others, times what a mean of n has less
        left = max(norm(x[j] - np.delete(x, j, 0).mean(0)) for j in range(n)); return max(FLOOR, 1.5 * left * math.sqrt((n - 1) / n) / math.sqrt(n) * math.sqrt(2) + 1.0)
    return max(FLOOR, 1.5 * max(norm(q - c) for q in x) + 1.0)


def table(name, S, held):
    """held: truth is a date left out (Veraval); else truth is 0 (lidar)."""
    R = []
    for s, x in S.items():
        for m in range(len(x)):
            for t in ([j for j in range(len(x)) if j != m] if held else [None]):
                u = [j for j in range(len(x)) if j != t]; y, g = x[u], x[t] if held else np.zeros(2); k = u.index(m); R.append((s, norm(y[k] - g), frozen(y, k), norm(y.mean(0) - g), bound(y, "far"), bound(y, "spread"), len(y)))
    e0, b0, e1, b1, b2 = (np.array([r[i] for r in R]) for i in range(1, 6)); q = lambda v: f"{np.median(v):.1f} / {np.percentile(v, 90):.1f} / {v.max():.1f}"
    print(f"\n### {name}: {len(S)} places, {len(R)} maps\n\n| Map | Error, median / 90 % / largest | Bound, median / 90 % / largest | Error over the bound | Bound under 6 m |\n|---|---|---|---|---|")
    for w, e, b in (("as it is, rule in use", e0, b0), ("moved, bound from the farthest date", e1, b1), ("moved, bound from dates left out", e1, b2)):
        print(f"| {w} | {q(e)} | {q(b)} | {int((e > b).sum())} ({100 * (e > b).mean():.1f} %) | {100 * (b < 6).mean():.0f} % |")
    big = b0 >= 6; print(f"\nOf the {big.sum()} maps with a bound of 6 m or more now: error {q(e0[big])} -> {q(e1[big])}, bound {q(b0[big])} -> {q(b2[big])}, over the bound {int((e0 > b0)[big].sum())} -> {int((e1 > b2)[big].sum())}") if big.any() else None
    return R


if __name__ == "__main__":
    table("US, against lidar", us(), False); table("Veraval, against a date left out", veraval(), True)
