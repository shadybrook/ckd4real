"""The 13 areas from the desert to the high Himalaya (data/fetch_india_wide.py). Marks: results/india_wide/PASS_MARKS.md. Numbers only; no picture of these areas is shown anywhere.

pairs   real photos of the same ground: Phalodi, three satellites within an hour; a few squares of 384 m at Kedarnath, days apart
away    the matcher's window never holds the true place, so every match taken is wrong; the second photo is made from the first (india_onedate.made)
fly     flights with everything at once (india_real.py, level day): one square per area against a made photo, and Phalodi against its real ones
With a made photo the result says how the system refuses or is fooled there, never how often it would work.
Usage: python india_wide.py pairs | away | fly | score [--workers 4]"""
import argparse
import json
import math
import os
import shutil
import time
from multiprocessing import Pool
from pathlib import Path

import india_height as H                                                         # first: thread limits, work folders
import cv2
import numpy as np

import india
import india_onedate as O
import india_places as I
import india_real as R

OUT, STORE, T, STRENGTH = india.ROOT / "results" / "india_wide", Path("/home/user/india/wide"), 384, 2.5
C = json.loads((OUT / "choice.json").read_text())["areas"]; AREAS = list(C)
NAMES = {a: {tuple(map(int, k.split("region=")[1].split("/")[0].split("_"))) + (k.split("/")[-1][:20],): k.split("/")[-1] for k, _ in v["files"]} for a, v in C.items()}
_sq = {}


def grey(area, corner, date, side):
    """Grey picture (0..255, north up, 1 m) of side x side tiles from the upper left corner, as india.block_images makes it, and its share of empty pixels; None if a tile is missing on that date."""
    out, empty = np.zeros((side * T, side * T), np.float32), 0
    for i in range(side):
        for j in range(side):
            f = NAMES[area].get((corner[0] + T * i, corner[1] - T * j, date))
            if f is None:
                return None
            im = cv2.imread(str(STORE / "tiles" / f), cv2.IMREAD_UNCHANGED); hole = (im[..., :3] == 0).any(-1); empty += int(hole.sum())
            if hole.any():
                im = np.dstack([cv2.inpaint(im[..., b].copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) for b in range(3)]) if hole.mean() < 0.02 else im[..., :3]
            out[j * T:(j + 1) * T, i * T:(i + 1) * T] = im[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32)
    lo, hi = np.percentile(out, [0.5, 99.5]); return np.clip((out - lo) / max(hi - lo, 1e-6), 0, 1) * 255, empty / out.size


def squares(area, side=4, most=0.001):
    """(number, date, picture) of the squares of side x side tiles that one date covers without gaps; the first such date."""
    out = []
    for i, b in enumerate(C[area]["blocks"]):
        for d in C[area]["dates"]:
            g = grey(area, b, d, side)
            if g and g[1] <= most:
                out.append((i, d, g[0])); break
    return out


def pair_one(a):
    area, corner, side, d0, d1, seed = a; p, q = grey(area, corner, d0, side), grey(area, corner, d1, side)
    if not p or not q or max(p[1], q[1]) > 0.001:
        return None
    A, B = O.fine(p[0]), O.fine(q[0]); B, s = I.level(A, B); P = I.patches(A, B, 134, np.random.default_rng([20261225, 13, seed])); r = I.judge(dict(patches=P)); left = np.median(np.array(P)[r["ok"], 2:4], 0) if r["ok"].sum() >= 5 else np.zeros(2)
    return dict(area=area, corner=list(corner), side=side, dates=[d0, d1], n=len(r["ok"]), first=int(r["ok"].sum()), agree=int(r["ag"].sum()), wrong=int((r["d"][r["ok"]] >= 10).sum()), wrong_agree=int((r["d"][r["ag"]] >= 10).sum()), shift=[round(float(s[i] - left[i]), 2) for i in (0, 1)], d95=float(np.percentile(r["d"][r["ok"]], 95)) if r["ok"].any() else None)


def pairs(workers):
    J = []
    for area in AREAS:
        D = C[area]["dates"]
        for i in range(len(D)):
            for j in range(i + 1, len(D)):
                full = [b for b in map(tuple, C[area]["blocks"]) if all((b[0] + T * x, b[1] - T * y, d) in NAMES[area] for x in range(4) for y in range(4) for d in (D[i], D[j]))]; J += [(area, b, 4, D[i], D[j], len(J) + k) for k, b in enumerate(full)]
                inside = {(b[0] + T * x, b[1] - T * y) for b in full for x in range(4) for y in range(4)}; J += [(area, t[:2], 1, D[i], D[j], 1000 + k) for k, t in enumerate(sorted(NAMES[area])) if t[2] == D[i] and (*t[:2], D[j]) in NAMES[area] and t[:2] not in inside]
    with Pool(workers) as pool:
        Q = [r for r in pool.map(pair_one, J, chunksize=1) if r]
    (OUT / "pairs.json").write_text(json.dumps(Q, indent=0)); print("| Area | Photos | Squares | Patches | Accepted, first matcher | with \"agree\" | 10 m or more off: first, \"agree\" | Shift of the pictures, m |\n|" + "---|" * 8)
    for k in dict.fromkeys((r["area"], *r["dates"], r["side"]) for r in Q):
        q = [r for r in Q if (r["area"], *r["dates"], r["side"]) == k]; S = lambda x: sum(r[x] for r in q); n = S("n"); print(f"| {k[0]} | {k[1][:13]}, {k[2][:13]} | {len(q)} of {k[3] * T} m | {n:,} | {100 * S('first') / n:.0f} % | {100 * (S('first') + S('agree')) / n:.0f} % | {S('wrong')} of {S('first'):,}, {S('wrong_agree')} of {S('agree'):,} | " + ", ".join(f"{math.hypot(*r['shift']):.1f}" for r in q[:8]) + " |")


def away_one(a):
    area, i, s, k, d, phi = a
    if (area, i) not in _sq:
        _sq.clear(); _sq[area, i] = next(g for j, _, g in squares(area) if j == i)
    O.photo, O.AREAS = (lambda _: (_sq[area, i], None)), [area]; return dict(O.away_one((area, s, 10 * i + k, d, phi)), square=i)


def away(workers):
    rng = np.random.default_rng(25122029); have = {a: [i for i, _, _ in squares(a)] for a in AREAS}; J = [(a, i, f * STRENGTH, k, d, float(rng.uniform(0, 2 * math.pi))) for a in AREAS for i in have[a] for f in (0.5, 1.0) for k, d in enumerate((90, 130, 180, 250))]
    with Pool(workers) as pool:
        Q = pool.map(away_one, J, chunksize=2)
    (OUT / "away.json").write_text(json.dumps(Q)); print("| Area | Difficulty set beforehand | Squares | Windows | Accepted, first matcher | by \"agree\" | share | Stories that repeat |\n|" + "---|" * 8)
    for a in AREAS + ["all"]:
        q = [r for r in Q if a in (r["area"], "all")]; n, u, v = (sum(r[k] for r in q) for k in ("n", "first", "agree")); print(f"| {a} | {C[a]['difficulty'] if a in C else ''} | {len({(r['area'], r['square']) for r in q})} | {n:,} | {u} | {v} | {100 * (u + v) / max(n, 1):.3f} % | {sum(r['stories'] for r in q)} in {sum(r['stories'] > 0 for r in q)} of {len(q)} series |")


def one(a):
    try:
        return R.fly(a)
    except AssertionError as e:                                                  # the ground rises through the drone's path, or a ray that never lands: not a flight
        return a[0], str(e)


def fly(workers):
    D = india.TILES / "dem"; D.mkdir(parents=True, exist_ok=True); t0 = time.time(); real = OUT / "pairs.json"; assert real.exists(), "pairs first"
    for f in (STORE / "dem").glob("*.tif"):
        if not (D / f.name).exists():
            os.link(f, D / f.name)
    jobs = []
    for area in AREAS:
        s = squares(area, 3)
        if s:
            i, d, g = s[0]; jobs.append((area, i, {"map": g, "cam1": O.made(g, STRENGTH, (AREAS.index(area), 77))}, d, "made"))
    for r in json.loads(real.read_text()):
        if r["side"] == 4 and r["area"] == "phalodi":
            p, q = (grey("phalodi", r["corner"], d, 3)[0] for d in r["dates"]); x, y = r["shift"]; q = cv2.warpAffine(q, np.float32([[1, 0, -x], [0, 1, -y]]), (q.shape[1], q.shape[0]), borderMode=cv2.BORDER_REPLICATE)       # laid onto the map photo
            jobs.append(("phalodi", C["phalodi"]["blocks"].index(r["corner"]), {"map": p, "cam1": q}, "+".join(d[9:15] for d in r["dates"]), "real"))
    for area, i, im, d, kind in jobs:
        block = f"{area}{i}{'' if kind == 'made' else 'r' + d.replace('+', 'x')}"; p = OUT / R.FOLDER("flights") / f"{block}.npz"
        if p.exists():
            continue
        e, n = C[area]["blocks"][i]; india.SITES["wide"] = dict(zone=C[area]["zone"], split="dev", blocks={block: (e, n - 2 * T)}, dates=dict(map=d, cam1=d), pairs=[("map", "cam1")]); india.block_images = lambda *_: (im, {})
        J = H.build("wide", block, 100)[0]
        with Pool(workers) as pool:
            Q = pool.map(one, [(x, k, "day", b, None) for x, k, _, b in J], chunksize=1)
        ok = [q for q in Q if isinstance(q[0], dict)]; p.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(p, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z in ok for x, v in (("rows", r), ("reason", z))}); p.with_suffix(".json").write_text(json.dumps(dict(area=area, kind=kind, date=d, flown=[w for w, _, _ in ok], not_flown=[q for q in Q if not isinstance(q[0], dict)]), indent=0))
        for x in J:
            shutil.rmtree(H.WORK / "sites" / x[0], ignore_errors=True)
        print(f"{block} {kind}: {len(ok)} of {len(J)} flights, total {time.time() - t0:.0f} s", flush=True)


def score():
    print("| Area | Difficulty set beforehand | Second photo | Flights (not flyable) | Pictures matched | At a wrong place | Trusted (15 m) | under 10 m | Hazardous | Misleading | Error while trusted, median / largest |\n|" + "---|" * 11); M = []
    for p in sorted((OUT / R.FOLDER("flights")).glob("*.json"), key=lambda p: AREAS.index(json.loads(p.read_text())["area"])):
        j = json.loads(p.read_text()); z = np.load(p.with_suffix(".npz")); M += [dict(R.measure(z[k]), area=j["area"], kind=j["kind"]) for k in z.files if k.endswith("/rows")] + [dict(area=j["area"], kind=j["kind"], failed=1) for _ in j["not_flown"]]
    for kind in ("made", "real"):
        for a in AREAS + ["all"]:
            q = [m for m in M if m["kind"] == kind and a in (m["area"], "all")]; f = [m for m in q if "failed" not in m]
            if f:
                S = lambda k: sum(m[k] for m in f); n = S("frames"); e = np.array([x for m in f for x in m["err"]] or [math.nan]); print(f"| {a} | {C[a]['difficulty'] if a in C else ''} | {kind} | {len(f)} ({len(q) - len(f)}) | {100 * S('accepted') / n:.0f} % | {S('wrong')} of {S('accepted'):,} | {100 * S('trusted') / n:.0f} % | {100 * S('under10') / n:.0f} % | {S('hazardous')} | {S('misleading')} | {np.median(e):.1f} / {e.max():.1f} m |")
            elif q:
                print(f"| {a} | {C[a]['difficulty'] if a in C else ''} | {kind} | 0 ({len(q)}) |" + " - |" * 7)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("pairs", "away", "fly", "score")); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--second", type=int, default=0, choices=(0, 2)); a = ap.parse_args(); R.SECOND = a.second
    score() if a.what == "score" else dict(pairs=pairs, away=away, fly=fly)[a.what](a.workers)
