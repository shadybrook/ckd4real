"""Diagnosis on random development sites: when map and world disagree, WHICH image is the odd one out?

The simulator uses the newest NAIP image as the real world. Its own georeferencing error then looks like map error. Here all images of
a site (map, world, two archive years) are registered against the map tile by tile, and the one furthest from the
others is named. If open ground shifts less than tree cover, the cause is trees leaning in the photo, not georeferencing.
The certificate never reads the world image; this script does, so its result may not be used by any navigation system.
Usage: python which_image_is_off.py IMAGE_DIR      (site folders with map.png, world.png, archive_*.png)
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data"))
import certify_maps as cm                                                       # noqa: E402
from swarm_maps import sites                                                    # noqa: E402

cm.MAX_SHIFT_M = 25.0                                                           # look further than the certificate does


def tree_share(path):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(float)
    b, g, r = im[..., 0], im[..., 1], im[..., 2]
    return ((g > r) & (g > b) & (im[..., :3].mean(2) < 115)).astype(np.float32)  # dark green: crude


def job(d):
    cv2.setNumThreads(1)
    d = Path(d); m = cm.gray(d / "map.png"); trees = tree_share(d / "map.png"); out = {}
    off = (m.shape[0] - cm.GRID * cm.TILE) // 2
    share = [float(trees[off + r * cm.TILE:off + (r + 1) * cm.TILE, off + c * cm.TILE:off + (c + 1) * cm.TILE].mean())
             for r in range(cm.GRID) for c in range(cm.GRID)]
    for p in [d / "world.png"] + sorted(d.glob("archive_*.png")):
        t = cm.register(m, cm.gray(p))
        out[p.stem.replace("archive_", "")[:5].rstrip("-")] = [(q["east_m"], q["north_m"]) if q["counted"] else None for q in t]
    return d.name, out, share


def main():
    root = Path(sys.argv[1]); info = {r["site"]: (r, X) for r, X in sites("wave1")}
    with Pool(4) as pool:
        R = pool.map(job, [str(p) for p in sorted(root.iterdir()) if (p / "world.png").exists()], chunksize=1)
    print("offsets from the map, east/north m (tiles)            | odd one out            | world shift: open tiles / tree tiles")
    odd = {}; T = []
    for name, out, share in R:
        r, X = info[name]; typ = float(np.median(X[:, 2])); bad = typ > r["map_bound_m"]
        P = {"map": np.zeros(2)}
        for k, t in out.items():
            ok = [q for q in t if q]
            if len(ok) >= cm.MIN_TILES:
                P[k] = np.median(ok, 0)
        who = "too few images"
        if len(P) >= 4 or (len(P) == 3 and "world" in P):
            far = {k: float(np.median([np.hypot(*(v - w)) for q, w in P.items() if q != k])) for k, v in P.items()}
            best = max(far, key=far.get); rest = [np.hypot(*(P[a] - P[b])) for a in P for b in P if a < b and best not in (a, b)]
            who = f"{best} ({far[best]:.1f} m; others within {max(rest):.1f})" if far[best] > 2 * max(rest) else f"none clear (spread {max(far.values()):.1f} m)"
        if bad:
            key = who.split(" (")[0]; odd[key if key in ("world", "map", "none clear", "too few images") else "an archive year"] = odd.get(key if key in ("world", "map", "none clear", "too few images") else "an archive year", 0) + 1
        W = [(np.array(q), s) for q, s in zip(out["world"], share) if q]
        o, f = [q for q, s in W if s < 0.25], [q for q, s in W if s > 0.6]
        g = lambda v: f"{np.hypot(*np.median(v, 0)):.1f} m ({len(v)})" if len(v) >= 3 else "-"
        if len(o) >= 3 and len(f) >= 3:
            T.append((name, np.hypot(*np.median(o, 0)), np.hypot(*np.median(f, 0))))
        print(f"{name}{'*' if bad else ' '} " + " ".join(f"{k}:({v[0]:+.1f},{v[1]:+.1f})" for k, v in P.items() if k != "map").ljust(56) + f"| {who:38s} | {g(o)} / {g(f)}")
    print("\n* = typical fix error above the certified bound. Odd one out at those sites:", odd)
    print("sites with both open and wooded tiles:", [(n, round(a, 1), round(b, 1)) for n, a, b in T])


if __name__ == "__main__":
    main()
