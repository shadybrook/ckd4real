"""How often will this ground match? Predicted before flight, from archive imagery only. (Study, not adopted.)

Cuts 80 m patches from each archive year (as if it were today's camera), matches them against the onboard map
with the flight's own two matchers and fusion rule, and counts how many give a fix, and how many of those are
wrong. The world image is never read. Usage: python matchability.py [site ...]   (default: dev sites)
"""
import json
import math
import sys
from multiprocessing import Pool

import cv2
import numpy as np

import evaluate_gauntlet as eg
from frontend import AGREE_M, MARGIN_SUM, V2, StableGround
from gates import stage1
from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2

RADIUS_M, PATCH_M, SIDE = 60.0, 80.0, 11


def job(a):
    site, name = a
    cv2.setNumThreads(1)
    d = eg.SITES / site
    grey = lambda f: np.flipud(cv2.cvtColor(cv2.imread(str(d / f), cv2.IMREAD_UNCHANGED)[..., :3], cv2.COLOR_BGR2GRAY)).astype(np.float32)
    old, mp, res, ground = grey(name), grey("map.png"), 0.6, StableGround(site)
    rng = np.random.default_rng([99, len(site)])
    old = cv2.GaussianBlur(old, (0, 0), 0.8) + rng.normal(0, 2, old.shape).astype(np.float32)      # camera-like softness and noise
    feat, n, r = edge_channels(mp, res), 2 * round(PATCH_M / res / 2), math.ceil(RADIUS_M / res)
    m, size, got, wrong, tot = n // 2 + r + math.ceil(25 / res) + 2, mp.shape[0], 0, 0, 0
    for cy in np.linspace(m, size - m - 1, SIDE):
        for cx in np.linspace(m, size - m - 1, SIDE):
            ox, oy = rng.uniform(-25, 25, 2) / res                          # the search window is off by a prior error
            x0, y0 = int(cx) - n // 2, int(cy) - n // 2
            wx, wy = int(cx + ox) - n // 2 - r, int(cy + oy) - n // 2 - r
            q, win = old[y0:y0 + n, x0:x0 + n], mp[wy:wy + n + 2 * r, wx:wx + n + 2 * r]
            f = match_v2(q, win, res); s = match_struct(q, feat[wy:wy + n + 2 * r, wx:wx + n + 2 * r], res)
            px, py = (wx + f["center_x"]) * res, (wy + f["center_y"]) * res
            row = dict(v2_reason="", v2_raw_std=f["raw_std"], v2_ncc_best=f["ncc_best"], v2_ncc_margin=f["ncc_margin"], v2_agree_m=f["agree_m"])
            ok = stage1(row, V2)[0] or (math.hypot(f["center_x"] - s["center_x"], f["center_y"] - s["center_y"]) * res <= AGREE_M
                                        and f["ncc_margin"] + s["margin"] > MARGIN_SUM and f["raw_std"] >= V2.noise_floor_dn
                                        and ground.stable(px, py, PATCH_M / 2))
            tot += 1; got += ok; wrong += ok and math.hypot(px - (x0 + n / 2) * res, py - (y0 + n / 2) * res) > 10
    return site, name, got, wrong, tot


def main():
    lock = json.loads(eg.LOCK.read_text())["sites"]
    sites = sys.argv[1:] or [s for s, m in lock.items() if m["split"] == "dev" and eg.map_info(s)["status"] == "certified"]
    with Pool(4) as pool:
        R = pool.map(job, [(s, p.name) for s in sites for p in sorted((eg.SITES / s).glob("archive_*.png"))], chunksize=1)
    from evaluate_v2 import load
    print("| Site | Predicted from archive years | Really in flight |\n|---|---|---|")
    for s in sites:
        rows = [r for p in (eg.GAUNTLET / s).glob("loop*") for r in load(p / "frames.csv")]
        real = np.mean([stage1(r, V2)[0] for r in rows])
        print(f"| {s} | " + ", ".join(f"{n[8:12]}: {100 * g / t:.0f}%" + (f" ({w} wrong)" if w else "") for q, n, g, w, t in R if q == s) + f" | {100 * real:.0f}% |")


if __name__ == "__main__":
    main()
