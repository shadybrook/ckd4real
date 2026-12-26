"""Go through a recorded flight (px4_fly.py --record) again without PX4: the layer is told exactly what it was told, and what it noticed when is looked at. It does not fly: its answers move nothing.

For every thing that comes closer than NEAR_M to the drone: distance and time to the closest approach when the camera could first see it, when the layer took it for moving, and when it first turned away for any reason.
Usage: python replay.py FOLDER [moving|wires|gentle|all] [--hits]"""
import gzip
import pickle
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import px4_fly as F
from layer import CX, CY, FX, FY, H, RADIUS, W

NEAR_M = 1.5


def one(a):
    p, who = a; d = pickle.load(gzip.open(p)); seed = int(p.name.split(".")[0]); w = F.Things(seed); L = F.LAYERS[who](**F.VEHICLE); S = d["seen"]; T, X = np.array([q[0] for q in S]), np.array([q[1] for q in S]); C = w.start[:, None] + w.vel[:, None] * T[None, :, None]; D = np.linalg.norm(C - X[None], axis=2); out = []
    pick = [i for i in range(len(D)) if D[i].min() < NEAR_M and T[int(D[i].argmin())] > 0.8]; first = {i: {} for i in pick}; n = -1; pic = {}; false = {}
    for q in d["tape"]:
        if q[0] == "tick":
            L.tick(*q[1:])
        elif q[0] == "see":
            n += 1; L.see(*q[1:]); at = L.pics[0].at
            for i in pick:
                k = int(D[i].argmin())
                if n > k:
                    continue
                m = C[i, n] - X[n]; r = m @ q[2]; f = first[i]; v = None
                if r[2] > 0.4:
                    u, v = int(round(r[0] / r[2] * FX + CX)), int(round(r[1] / r[2] * FY + CY)); inside = 0 <= u < W and 0 <= v < H; ok = inside and (np.abs(q[1][max(0, v - 1):v + 2, max(0, u - 1):u + 2] - (r[2] - 0.2)) < 0.5 + 0.006 * r[2] ** 2).any(); pic.setdefault(i, []).append((round(T[k] - T[n], 2), round(float(D[i, n]), 1), v, bool(ok)))
                    if ok and "seen" not in f and D[i, n] < 12:
                        f["seen"] = (round(T[k] - T[n], 2), round(float(D[i, n]), 1), v)
                if "known" not in f and any(x.moves() and np.linalg.norm(x.at(L.pics[0].t) - at - m) < 1.0 + 0.05 * D[i, n] for x in L.things):
                    f["known"] = (round(T[k] - T[n], 2), round(float(D[i, n]), 1), v)
            for x in L.things:                                                   # taken for moving where nothing moves
                if x.moves():
                    e = np.linalg.norm(x.at(L.pics[0].t) - at - (C[:, n] - X[n]), axis=1).min(); false[id(x)] = min(false.get(id(x), 9e9), e)
        else:
            L.command(*q[1:3])
    return [dict(seed=seed, hit=d["hit"] and int(D[i].argmin()) >= len(T) - 4, near=round(float(D[i].min()) - 0.3 - RADIUS, 2), ball=i, **first[i], pic=pic.get(i, [])) for i in pick] + [dict(seed=seed, false=sum(e > 1.5 for e in false.values()), true=sum(e <= 1.5 for e in false.values()), seconds=T[-1])]


if __name__ == "__main__":
    who = next((x for x in sys.argv[2:] if x in F.LAYERS), "moving")
    with Pool(4) as pool:
        R = [r for q in pool.imap(one, [(p, who) for p in sorted(Path(sys.argv[1]).glob("*.pkl.gz"))], chunksize=1) for r in q]
    G = [r for r in R if "false" in r]; R = [r for r in R if "near" in r]; print(f"things taken for moving where nothing moves: {sum(r['false'] for r in G)} in {sum(r['seconds'] for r in G):.0f} s, right: {sum(r['true'] for r in G)}")
    s = np.array([r.get("seen", (0, 0, 0))[0] for r in R]); k = np.array([r.get("known", (0, 0, 0))[0] for r in R]); print(f"{len(R)} things came within {NEAR_M} m; seconds before the closest approach: first in the picture (nearer than 12 m) median {np.median(s):.2f}, a tenth less than {np.percentile(s, 10):.2f}; taken for moving median {np.median(k):.2f}, a quarter less than {np.percentile(k, 25):.2f}, a tenth less than {np.percentile(k, 10):.2f}; never {np.mean(k == 0) * 100:.0f} %")
    if "--save" in sys.argv:
        import json
        json.dump(R, open(sys.argv[sys.argv.index("--save") + 1], "w"), default=float)
    for r in R:
        if r["hit"] or "--hits" not in sys.argv:
            print({k: v for k, v in r.items() if k != "pic"})
