"""Small trial: chosen landmarks instead of a photo (the OSIRIS-REx way). One try, thresholds from loop 0, counted on loops 1 and 2.
Rule, written before the run: one landmark per 20 m cell, 16 x 16 pixels of 1.2 m, local contrast in 4 steps (2 bits), the spot of the cell with the strongest corner. 64 bytes of picture + 3 of place and
strength; no other compression counted. Every landmark is correlated with the camera patch, the correlations are laid on top of each other per shift. Best shift and runner-up 6 m away, as matcher_v2.
Accepted if the margin is above the largest margin of any wrong best shift on loop 0, all sites together. Usage: python landmarks.py --flights DIR --patches DIR --out F.json"""
import argparse
import json
import math
from multiprocessing import Pool
from pathlib import Path

import reader  # noqa: F401
import cv2
import numpy as np

from evaluate_v2 import load
from matcher_v2 import lcn
from sites import GauntletSite

PX, L, CELL_M, R = 1.2, 16, 20.0, 50                                             # R: search radius in pixels (60 m)


def coarse(im):
    return cv2.resize(im, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)      # pixel (i, j) covers fine pixels 2i, 2i+1: centre at 2i + 0.5


def landmarks(grey):
    v = lcn(coarse(grey), 4.0 / PX)
    q = (np.clip(np.floor(v / 0.8) + 2, 0, 3) - 1.5).astype(np.float32)
    s, step, out = cv2.cornerMinEigenVal(v, L), CELL_M / PX, []
    for i in range(int(v.shape[0] / step)):
        for j in range(int(v.shape[1] / step)):
            a, b = max(L // 2, int(i * step)), max(L // 2, int(j * step))
            w = s[a:min(int((i + 1) * step), v.shape[0] - L // 2), b:min(int((j + 1) * step), v.shape[1] - L // 2)]
            if w.size:
                y, x = np.unravel_index(int(w.argmax()), w.shape)
                y, x = a + y - L // 2, b + x - L // 2
                out.append((y, x, q[y:y + L, x:x + L]))
    return out


def job(a):
    site, flights, patches = a
    s, out = GauntletSite(site), []
    M = landmarks(s.map_tex.data * 255.0)
    pos = np.array([(y, x) for y, x, _ in M])
    for k in (0, 1, 2):
        z, rows = np.load(Path(patches) / site / f"loop{k:03d}.npz"), load(Path(flights) / site / f"loop{k:03d}" / "frames.csv")
        for i in range(0, len(z["n"]), 2 if k == 0 else 1):
            n = int(z["n"][i])
            if n == 0:
                continue
            r0, c0 = int(z["rc"][i]) - n // 2, int(z["cc"][i]) - n // 2          # fine pixel of the patch corner on the map
            q = lcn(coarse(z["data"][z["off"][i]:z["off"][i + 1]].reshape(n, n).astype(np.float32)), 4.0 / PX)
            m, c, y0, x0 = q.shape[0], 2 * R + 1, r0 / 2.0, c0 / 2.0
            tot, cnt = np.zeros((c, c), np.float32), np.zeros((c, c), np.float32)
            for h in np.flatnonzero((np.abs(pos[:, 0] - y0 - (m - L) / 2) < R + m / 2) & (np.abs(pos[:, 1] - x0 - (m - L) / 2) < R + m / 2)):
                y, x, t = M[h]
                e = cv2.matchTemplate(q, t, cv2.TM_CCOEFF_NORMED)                # e[u, v]: landmark seen at (u, v) of the patch -> shift = place on the map - place seen
                dy, dx = int(math.floor(y - y0)), int(math.floor(x - x0))
                u0, u1, v0, v1 = max(0, dy - R), min(e.shape[0] - 1, dy + R), max(0, dx - R), min(e.shape[1] - 1, dx + R)
                if u0 > u1 or v0 > v1:
                    continue
                f = e[u0:u1 + 1, v0:v1 + 1][::-1, ::-1]
                a0, b0 = dy - u1 + R, dx - v1 + R
                tot[a0:a0 + f.shape[0], b0:b0 + f.shape[1]] += f
                cnt[a0:a0 + f.shape[0], b0:b0 + f.shape[1]] += 1
            sc = np.where(cnt >= 4, tot / np.sqrt(np.maximum(cnt, 1)), -1)       # fewer landmarks: less certain
            _, best, _, (bx, by) = cv2.minMaxLoc(sc)
            sc[max(0, by - 5):by + 6, max(0, bx - 5):bx + 6] = -1
            fy, fx = y0 - math.floor(y0), x0 - math.floor(x0)
            ex, ey = z["c_est"][i][0] + (bx - R - fx) * PX, z["c_est"][i][1] + (by - R - fy) * PX
            out.append((k, float(best - sc.max()), math.hypot(ex - rows[i]["true_x"], ey - rows[i]["true_y"])))
    return site, len(M) / 0.9992, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("flights", "patches", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    with Pool(4, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        Q = pool.map(job, [(s, a.flights, a.patches) for s in sorted(p.name for p in Path(a.patches).iterdir())], chunksize=1)
    gate = max(m for _, _, o in Q for k, m, e in o if k == 0 and e > 10)
    r = dict(gate=gate, per_km2=float(np.mean([n for _, n, _ in Q])), mb_km2=float(np.mean([n for _, n, _ in Q])) * 67 / 1e6, sites={})
    for s, _, o in Q:
        t = [(m, e) for k, m, e in o if k]
        r["sites"][s] = dict(n=len(t), good=sum(m > gate and e <= 10 for m, e in t), wrong=sum(m > gate and e > 10 for m, e in t), best_shift_right=sum(e <= 10 for _, e in t))
    e = [e for _, _, o in Q for k, m, e in o if k and m > gate and e <= 10]
    r["total"] = {k: sum(v[k] for v in r["sites"].values()) for k in ("n", "good", "wrong", "best_shift_right")} | dict(err_median=float(np.median(e)), err_p95=float(np.percentile(e, 95)))
    Path(a.out).write_text(json.dumps(r, indent=1))
    print(json.dumps({k: v for k, v in r.items() if k != "sites"}))
