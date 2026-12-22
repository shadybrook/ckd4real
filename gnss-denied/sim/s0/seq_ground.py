"""Did the ground hold still? Asked with the matcher's own evidence, from ARCHIVE imagery only (before flight).

frontend.StableGround asks phase correlation on 250 m tiles. That mixes up "looks different" (another crop: a
strip still matches, in the right place) with "moved" (dunes: a strip matches, confidently, in the wrong
place). Here each archive year is matched against the map with the evidence seq_match.py uses in flight:
80 m patches every 40 m, both matchers, rank evidence over +-60 m, summed over a 3 x 3 neighbourhood (160 m,
4 independent patches). A spot is usable only if in BOTH archive years the summed evidence peaks within MOVE_M
of that year's own offset to the map (certificate.json) and beats every place >= 6 m away by SCORE_MIN per
sqrt(patch). Moved ground peaks elsewhere, unmatchable ground peaks nowhere: neither may vote.
The world image is never read. Constants set before looking at any flight result with them.

Usage: python seq_ground.py --out DIR [--sites ...]        (dev sites only here)
"""
import argparse
import json
import math
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from matcher_struct import edge_channels
from matcher_v2 import lcn
from seq_match import rank_evidence
from seq_surfaces import LCN_M, dev_sites, ncc_surface
from sites import SITES_DIR, GauntletSite

PATCH_M, STEP_M, REACH_M, MOVE_M, SCORE_MIN, EXCL_M = 80.0, 40.0, 60.0, 3.0, 1.0, 6.0


def archive_gray(path):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    return np.flipud(cv2.cvtColor(np.ascontiguousarray(im[..., :3]), cv2.COLOR_BGR2GRAY)).astype(np.float32)


def job(a):
    site, out = a
    s = GauntletSite(site); res = s.res
    m = s.map_tex.data * np.float32(255.0)
    map_v2, map_st = lcn(m, LCN_M / res)[..., None], edge_channels(m, res)
    n, step, reach = 2 * int(round(PATCH_M / res / 2)), int(round(STEP_M / res)), int(math.ceil(REACH_M / res))
    pos = np.arange(0, m.shape[0] - n + 1, step)
    cert = json.loads((SITES_DIR / site / "certificate.json").read_text())
    held, moved_, info = [], [], []
    for p in cert["pairs"]:
        A = archive_gray(SITES_DIR / site / p["file"])
        ev = np.empty((len(pos), len(pos), 2 * reach + 1, 2 * reach + 1), np.float32)
        for i, r in enumerate(pos):
            for j, c in enumerate(pos):
                q = A[r:r + n, c:c + n]
                ev[i, j] = (rank_evidence(ncc_surface(lcn(q, LCN_M / res), map_v2, None, r, c, reach, "v2"))
                            + rank_evidence(ncc_surface(edge_channels(q, res), map_st, None, r, c, reach, "struct"))) / 2 - 1
        # archive patch at x matches the map at x + s: s = -(archive shift relative to the map) in register()'s sense
        off = np.array([-p.get("offset_east_m", 0.0), -p.get("offset_north_m", 0.0)])
        dx = np.full((len(pos), len(pos), 2), np.nan); sc = np.full((len(pos), len(pos)), -9.0); e = int(math.ceil(EXCL_M / res))
        for i in range(len(pos)):
            for j in range(len(pos)):
                nb = ev[max(0, i - 1):i + 2, max(0, j - 1):j + 2].reshape(-1, 2 * reach + 1, 2 * reach + 1)
                M = cv2.GaussianBlur(nb.sum(0) / 4.0, (0, 0), 1.0)
                y, x = np.unravel_index(int(M.argmax()), M.shape); v = M[y, x]
                Q = M.copy(); Q[max(0, y - e):y + e + 1, max(0, x - e):x + e + 1] = -np.inf
                sc[i, j] = (v - Q.max()) / math.sqrt(len(nb) / 4.0); dx[i, j] = ((x - reach) * res, (y - reach) * res)
        good = (np.hypot(*(dx - off).transpose(2, 0, 1)) <= MOVE_M) & (sc >= SCORE_MIN)
        moved = (np.hypot(*(dx - off).transpose(2, 0, 1)) > MOVE_M) & (sc >= SCORE_MIN)
        held.append(good); moved_.append(moved); info.append((p["date"], round(float(good.mean()), 2), round(float(moved.mean()), 2), np.round(np.median(dx[good], axis=0), 1).tolist() if good.any() else None, off.round(1).tolist()))
    held, moved_ = np.array(held), np.array(moved_)
    np.savez(Path(out) / f"{site}.npz", held=held, moved=moved_, centre_m=(pos + n / 2) * res)
    return site, {r: round(float(usable(held, moved_, r).mean()), 2) for r in ("both", "any")}, info


def usable(held, moved, rule):
    """both: held still in both archive years. any: held still in at least one, and moved in none."""
    if len(held) < 2:                                             # one archive year is not enough to rule out motion
        return np.zeros(held.shape[1:], bool)
    return held.all(0) if rule == "both" else held.any(0) & ~moved.any(0)


class HeldStill:
    """stable(x, y, half_m) like frontend.StableGround, from the maps written above."""

    def __init__(self, site, folder, rule="any"):
        z = np.load(Path(folder) / f"{site}.npz"); self.ok, self.c = usable(z["held"], z["moved"], rule), z["centre_m"]

    def stable(self, x, y, half_m=40.0):
        i, j = int(np.abs(self.c - y).argmin()), int(np.abs(self.c - x).argmin())
        return bool(self.ok[i, j]) and abs(self.c[i] - y) <= STEP_M and abs(self.c[j] - x) <= STEP_M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--sites", nargs="+"); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(); dev = dev_sites(); sites = a.sites or dev
    assert all(s in dev for s in sites), "dev sites only"
    Path(a.out).mkdir(parents=True, exist_ok=True)
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        for r in pool.imap(job, [(s, a.out) for s in sites]):
            print(f"{r[0]:17s} usable {r[1]} | per archive year: date, held still, moved, median shift, certificate offset: {r[2]}", flush=True)


if __name__ == "__main__":
    main()
