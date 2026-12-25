"""Can the map photo alone tell, before the flight, where the ground will do? Marks: results/ground_map/PASS_MARKS.md. Changes nothing that flies.

For places 32 m apart: numbers from the 128 m of map around them (strength of detail at 1 to 4, 4 to 16, 16 to 64 m, edges, likeness to the surroundings, green), and from these the expected share of accepted matches.
Usage: python ground_map.py learn            which numbers to use, leaving out one Veraval block at a time; writes results/ground_map/model.json
       python ground_map.py judge            once, on ground never used for learning
"""
import json
import math
import sys
from multiprocessing import Pool

import india_height as H                                                         # first: thread limits, work folders
import cv2
import numpy as np

import india
import india_real as R
import repeats

OUT, STEP, HALF = india.ROOT / "results" / "ground_map", 32, 64
NAMES = ["fine", "middle", "coarse", "edges", "likeness", "green"]
SETS = {"fine detail": [0], "detail at three sizes": [0, 1, 2], "+ edges": [0, 1, 2, 3], "+ likeness": [0, 1, 2, 3, 4], "+ green": [0, 1, 2, 3, 5], "all": [0, 1, 2, 3, 4, 5]}
WIN = india.windows(100)


def numbers(grey, green=None):
    """(rows, columns, 6) for places STEP apart, the first at HALF metres from the upper left corner."""
    g = grey.astype(np.float32); b = [g] + [cv2.GaussianBlur(g, (0, 0), s) for s in (1.0, 4.0, 16.0, 64.0)]; P = [np.log(np.sqrt(cv2.blur((b[i] - b[i + 1]) ** 2, (2 * HALF,) * 2)) + 0.3) for i in (1, 2, 3)]; m = repeats.Map(g, 1.0)
    e = np.log(cv2.blur(np.sqrt(m.e2), (2 * HALF,) * 2) + 1e-3); n = np.arange(HALF, g.shape[0] - HALF + 1, STEP); n[-1] = min(n[-1], g.shape[0] - HALF); at = np.ix_(np.minimum(n, g.shape[0] - 1), np.minimum(n, g.shape[1] - 1)); like = np.array([[m.likeness(x - HALF, y - HALF, 2 * HALF)[0] for x in n[::2]] for y in n[::2]]); like = like.repeat(2, 0).repeat(2, 1)[:len(n), :len(n)]          # every 64 m, it is slow
    return np.stack([p[at] for p in P] + [e[at], like, (cv2.blur(green.astype(np.float32), (2 * HALF,) * 2) if green is not None else np.zeros_like(g))[at]], -1)


def colour(files):
    """Share of green (near infrared against red) from the four bands; files: {(row, column): path}."""
    out = np.zeros((1536, 1536), np.float32)
    for (r, c), p in files.items():
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED).astype(np.float32); out[r * 384:(r + 1) * 384, c * 384:(c + 1) * 384] = (im[..., 3] - im[..., 2]) / np.maximum(im[..., 3] + im[..., 2], 1)
    return out


def pictures(z, k):
    """Place (metres right and down from the block's upper left corner) of every camera picture, and whether its match was accepted."""
    r = z[k]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; ox, oy = WIN["abcd".index(k.split("/")[0][-1])]; ok = np.isfinite(c["shot_x"]); return np.stack([ox + c["shot_x"], oy + 999.6 - c["shot_y"]], 1)[ok], c["accepted"][ok] > 0


def look(F, p):
    i = np.clip(np.rint((p - HALF) / STEP).astype(int), 0, F.shape[0] - 1); return F[i[:, 1], i[:, 0]]


def one(a):
    """All pictures of one block: numbers under them, accepted or not. a: (file of flights, {date: (grey, green)}, date of the map per flight name)"""
    path, maps, date = a; z = np.load(path); F = {}; X, Y = [], []
    for k in z.files:
        if k.endswith("/rows"):
            d = date(k)
            if d not in F:
                F[d] = numbers(*maps[d])
            p, y = pictures(z, k); X.append(look(F[d], p)); Y.append(y)
    return np.concatenate(X), np.concatenate(Y)


def map_date(k):
    return k.split("_")[1]


def block_maps(site, block, s, dates):
    im, _ = india.block_images(site, block); out = {}
    for d in dates:
        f = {(r, c): india.TILES / site / f"{s['dates'][d]}_{e}_{n}.tif" for e, n, r, c in india.tile_keys(site, block)}; out[d] = im[d], colour(f)
    return out


def fit(X, y, w=None, ridge=1.0):
    m, s = X.mean(0), X.std(0) + 1e-9; A = np.column_stack([np.ones(len(X)), (X - m) / s]); b = np.zeros(A.shape[1]); w = np.ones(len(y)) if w is None else w
    for _ in range(30):
        p = 1 / (1 + np.exp(-A @ b)); g = A.T @ (w * (y - p)) - ridge * np.r_[0, b[1:]]; h = (A * (w * p * (1 - p))[:, None]).T @ A + ridge * np.diag(np.r_[0, np.ones(len(b) - 1)]); b = b + np.linalg.solve(h, g)
    return dict(mean=m.tolist(), std=s.tolist(), weights=b.tolist())


def expect(m, X):
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), (X - m["mean"]) / np.array(m["std"])]) @ np.array(m["weights"]))))


def auc(p, y):
    o = np.argsort(p, kind="stable"); r = np.empty(len(p)); r[o] = np.arange(1, len(p) + 1); u, i = np.unique(p, return_inverse=True); r = (np.bincount(i, r) / np.bincount(i))[i]; n = y.sum(); return float((r[y].sum() - n * (n + 1) / 2) / max(n * (len(y) - n), 1))


def jobs(which, level, blocks):
    india.SITES.update(H.SETS[which]); J = []
    for site, s in H.SETS[which].items():
        for b in s["blocks"]:
            p = R.OUT / level / f"{b}.npz"
            if b in blocks and p.exists():
                J.append((b, p, block_maps(site, b, s, {map_date(k) for k in np.load(p).files if k.endswith("/rows")})))
    return J


def _run(q):
    return q[0], one((q[1], q[2], map_date))


def learn():
    J = jobs("dev", "calm", {f"VER-{i}" for i in range(1, 9)})
    with Pool(3) as pool:
        D = dict(pool.map(_run, J, chunksize=1))
    np.savez_compressed(H.WORK / "ground_dev.npz", **{f"{b}/{n}": v for b, q in D.items() for n, v in zip("xy", q)}); W = {b: np.full(len(y), 1 / len(y)) * 1000 for b, (_, y) in D.items()}; best = None
    print("| Numbers used | area under the curve, block left out: mean / least | per block | expected - real share, mean size |\n|---|---|---|---|")
    for name, c in SETS.items():
        A, E = [], []
        for b in D:
            o = [q for q in D if q != b]; m = fit(np.concatenate([D[q][0][:, c] for q in o]), np.concatenate([D[q][1] for q in o]), np.concatenate([W[q] for q in o])); p = expect(m, D[b][0][:, c]); A.append(auc(p, D[b][1])); E.append(100 * (p.mean() - D[b][1].mean()))
        print(f"| {name} | {np.mean(A):.3f} / {min(A):.3f} | " + ", ".join(f"{b} {a:.2f}" for b, a in zip(D, A)) + f" | {np.mean(np.abs(E)):.0f} points |"); score = np.mean(A) - np.mean(np.abs(E)) / 200
        if best is None or score > best[0] + 0.005:
            best = score, name, c
    m = fit(np.concatenate([D[q][0][:, best[2]] for q in D]), np.concatenate([D[q][1] for q in D]), np.concatenate([W[q] for q in D])); m.update(name=best[1], columns=best[2], numbers=[NAMES[i] for i in best[2]]); OUT.mkdir(exist_ok=True); (OUT / "model.json").write_text(json.dumps(m, indent=1)); print("\ntaken:", best[1], dict(zip(m["numbers"], np.round(m["weights"][1:], 2))))


if __name__ == "__main__":
    learn() if sys.argv[1] == "learn" else sys.exit("judge: not written yet")
