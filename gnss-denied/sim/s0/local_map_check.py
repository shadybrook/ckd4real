"""Study on random development sites: does a LOCAL archive check catch fixes that break the certified map bound?

The certificate promises "map error <= bound" from one median per archive year. Rule tested: refuse a fix on ground where an archive
year, registered locally with the certificate's own method and thresholds, is shifted from the map by more than that bound. No
new threshold; only the tile size varies. Archive images only; the world image is used solely through the logged fix errors.
Usage: python local_map_check.py IMAGE_DIR [--workers 4]
"""
import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data"))
import certify_maps as cm                                                       # noqa: E402
from swarm_maps import sites                                                    # noqa: E402

RES = 0.6
ROOT = None


def local_shift(m, a, tile, step):
    """Grid of |shift| in metres (nan where not registered) between two LCN images, tiles centred on the grid nodes."""
    n, win = m.shape[0], cv2.createHanningWindow((tile, tile), cv2.CV_32F)
    c = np.arange(tile // 2, n - tile // 2 + 1, step)
    out = np.full((len(c), len(c)), np.nan)
    for i, r in enumerate(c):
        for j, k in enumerate(c):
            s = np.s_[r - tile // 2:r + tile // 2, k - tile // 2:k + tile // 2]
            (dx, dy), resp = cv2.phaseCorrelate(m[s], a[s], win)
            d = float(np.hypot(dx, dy)) * RES
            if resp >= cm.MIN_RESPONSE and d < cm.MAX_SHIFT_M:
                out[i, j] = d
    return c, out


def job(a):
    name, bound, X, tiles = a
    cv2.setNumThreads(1)
    d = ROOT / name; m = cm.lcn(cm.gray(d / "map.png")).astype(np.float32); n, res = m.shape[0], {}
    arch = [cm.lcn(cm.gray(p)).astype(np.float32) for p in sorted(d.glob("archive_*.png"))]
    for tile, step in tiles:
        L = [local_shift(m, q, tile, step) for q in arch]
        c = L[0][0]; g = np.stack([q[1] for q in L]); worst = np.where(np.isnan(g).all(0), np.nan, np.nanmax(np.nan_to_num(g, nan=-1), 0))
        col = np.abs(X[:, 0, None] / RES - c[None]).argmin(1); row = np.abs(n - 1 - X[:, 1, None] / RES - c[None]).argmin(1)
        res[tile] = worst[row, col]
    return name, bound, X[:, 2], res


def main():
    global ROOT
    ap = argparse.ArgumentParser(); ap.add_argument("images"); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    ROOT = Path(a.images); tiles, jobs = [(416, 104), (200, 50), (134, 50)], []
    for r, X in sites("wave1"):
        if len(X) >= 20 and r["map_status"] == "certified" and len(list((ROOT / r["site"]).glob("archive_*.png"))) and (ROOT / r["site"] / "certificate.json").exists():
            z = np.load(Path(__file__).resolve().parents[2] / "results/swarm/wave1" / f"{r['site']}.npz"); T = []
            for f in r["flights"]:
                g = lambda q: z[f"{f['k']}/{q}"]
                ok = (g("v2_reason") == "") & (g("v2_ncc_best") >= .2) & (g("v2_ncc_margin") >= .15) & (g("v2_raw_std") >= 4)
                T.append(np.stack([g("v2_est_x"), g("v2_est_y"), g("match_err_m")], 1)[ok])
            jobs.append((r["site"], r["map_bound_m"], np.concatenate(T), tiles))
    with Pool(a.workers) as pool:
        R = pool.map(job, jobs, chunksize=1)
    E = np.concatenate([e for _, _, e, _ in R]); B = np.concatenate([np.full(len(e), b) for _, b, e, _ in R])
    over, far = E > B + 2, E > 10                                                 # 2 m: matching and geometry noise of a single fix
    print(f"{len(R)} sites, {len(E)} fixes; error beyond bound + 2 m: {over.sum()} ({100 * over.mean():.1f} %), beyond 10 m: {far.sum()}")
    print("| Tile | Fixes refused | of those beyond bound + 2 m | caught of all beyond | caught of > 10 m | good fixes lost | unregistered ground |\n|---|---|---|---|---|---|---|")
    for t, _ in tiles:
        L = np.concatenate([q[t] for *_, q in R]); hit = np.nan_to_num(L, nan=0) > B
        print(f"| {t * RES:.0f} m | {100 * hit.mean():.1f} % | {100 * over[hit].mean():.0f} % | {100 * hit[over].mean():.0f} % | {100 * hit[far].mean():.0f} % | {100 * hit[~over].mean():.1f} % | {100 * np.isnan(L).mean():.1f} % |")
    s = [(n, int((e > b + 2).sum()), int((np.nan_to_num(q[200], nan=0)[e > b + 2] > b).sum())) for n, b, e, q in R if (e > b + 2).sum() > 20]
    print("sites with > 20 fixes beyond (120 m tiles): site, beyond, caught:", s)


if __name__ == "__main__":
    main()
