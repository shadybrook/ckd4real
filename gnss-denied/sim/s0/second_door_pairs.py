"""How often are the two matchers right together over Indian ground? 19 real pairs of dates of the Veraval blocks, patches of 80 m, and the same pictures with the window at a wrong place.
Diagnosis behind results/second_door/PASS_MARKS.md; no flight. Usage: python second_door_pairs.py [--workers 2]"""
import argparse
import json
import math
from multiprocessing import Pool

import india_onedate as O                                                        # first: thread limits, paths
import numpy as np

import india
import india_places as I

OUT, STEP = india.ROOT / "results" / "second_door" / "real_pairs.json", 150


def job(a):
    site, b, mp, cam = a; im, _ = O._real(site, b)
    if mp not in im or cam not in im:
        return None
    A, B = O.fine(im[mp]), O.fine(im[cam]); B, _ = I.level(A, B); ok, ag, q = O.shares(I.patches(A, B, STEP, np.random.default_rng([20261225, 7, ord(b[-1]), int(mp)])))
    c = np.median(q[ok, 2:4], 0) if ok.sum() >= 5 else np.array([np.nan, np.nan]); d = np.hypot(*(q[:, 2:4] - c).T); E = I.edge_channels(A, I.R); n, half = A.shape[0], (I.SEARCH - I.N) // 2; out = []; rng = np.random.default_rng([20261225, 8, ord(b[-1]), int(mp)])
    for y in range(40, n - I.N - 40, 150):
        for x in range(40, n - I.N - 40, 150):
            r, f = rng.uniform(90, 250), rng.uniform(0, 2 * math.pi); x0, y0 = x - half + round(r * math.cos(f) / I.R), y - half + round(r * math.sin(f) / I.R)
            if 0 <= x0 <= n - I.SEARCH and 0 <= y0 <= n - I.SEARCH:
                out.append(I.look(A, E, B, x, y, x0, y0))
    o2, a2, _ = O.shares(out)
    return dict(b=b, p=f"{mp}-{cam}", n=len(q), ok=int(ok.sum()), okw=int((ok & (d > 10)).sum()), ag=int(ag.sum()), ag5=int((ag & (d > 5)).sum()), ag10=int((ag & (d > 10)).sum()), c=np.round(c, 1).tolist(), right=int((d < 5).sum()), aw=len(out), awok=int(o2.sum()), awag=int(a2.sum()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args(); O.H.india.SITES.update(O.H.SETS["dev"]); O.H.link("ver2")
    with Pool(a.workers) as p:
        R = [r for r in p.map(job, [(s, b, mp, cam) for s, b in O.BLOCKS for mp, cam in O.H.OLD["pairs"]], chunksize=1) if r]
    OUT.write_text(json.dumps(R)); s = lambda k: sum(r[k] for r in R); print("| Block, dates | Patches | First way (over 10 m off) | Second way only (over 5, over 10 m off) | Best place right | Wrong window: taken of |\n|" + "---|" * 6)
    for r in R + [dict(b="all", p="", **{k: s(k) for k in ("n", "ok", "okw", "ag", "ag5", "ag10", "right", "aw", "awok", "awag")})]:
        print(f"| {r['b']} {r['p']} | {r['n']:,} | {100 * r['ok'] / r['n']:.0f} % ({r['okw']}) | {100 * r['ag'] / r['n']:.0f} % ({r['ag5']}, {r['ag10']}) | {100 * r['right'] / r['n']:.0f} % | {r['awok'] + r['awag']} of {r['aw']:,} |")
