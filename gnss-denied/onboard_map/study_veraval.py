"""Veraval blocks VER-5 to VER-8 (development set): the later photo, cut at random places, matched with today's map and with packed ones. No flight.
"Contains Satellogic EarthView data, CC BY 4.0." Needs the tiles of data/fetch_india_sets.py in /home/user/india; it never fetches. Usage: python study_veraval.py --out F.json --settings '{...}' ..."""
import argparse
import json
import math
import tempfile
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import reader
import cv2
import numpy as np

import pack
import repeats
from frontend import fuse
from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2
from study import Whole, compare, total

BLOCKS, N, S, PLACES = ("VER-5", "VER-6", "VER-7", "VER-8"), 80, 200, 200


def photos(block):
    """{date: grey 0..255, row 0 in the south}, stretched as in sim/s0/india.py."""
    import fetch_india_sets as F
    split, z, e, n, scenes, _ = F.BLOCKS[block]
    assert split == "dev"
    out = {}
    for q in scenes:
        g = np.zeros((4 * F.T, 4 * F.T), np.float32)
        for i in range(4):
            for j in range(4):
                im = cv2.imread(str(F.ev(z, e + F.T * i, n + F.T * j, q)[1]), cv2.IMREAD_UNCHANGED)
                hole = (im[..., :3] == 0).any(-1)
                if hole.any():
                    im = np.dstack([cv2.inpaint(im[..., b].copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) for b in range(3)])
                g[j * F.T:(j + 1) * F.T, i * F.T:(i + 1) * F.T] = np.flipud(im[..., :3] @ np.array([0.114, 0.587, 0.299], np.float32))
        lo, hi = np.percentile(g, [0.5, 99.5])
        out[q[:8]] = np.round(np.clip((g - lo) / (hi - lo), 0, 1) * 255).astype(np.float32)
    return out


def match(cam, tex, feat, ground, seed):
    rng, out, L = np.random.default_rng(seed), [], tex.shape[0]
    for _ in range(PLACES):
        r, c = rng.integers(S // 2, L - S // 2, 2)                               # centre of the search window
        dy, dx = rng.integers(-50, 51, 2)                                        # where the picture really is
        q = cam[r + dy - N // 2:r + dy + N // 2, c + dx - N // 2:c + dx + N // 2]
        q = np.clip(np.round(q + rng.normal(0, 2, q.shape)), 0, 255).astype(np.uint8)
        r0, c0 = r - S // 2, c - S // 2
        v = match_v2(q.astype(np.float32), tex[r0:r0 + S, c0:c0 + S] * np.float32(255.0), 1.0)
        m = match_struct(q, feat[r0:r0 + S, c0:c0 + S], 1.0)
        x, y = c0 + v["center_x"], r0 + v["center_y"]
        f = dict(v2_reason="", v2_est_x=x, v2_est_y=y, **{f"v2_{k}": v[k] for k in ("raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m")})
        way = fuse(f, dict(est_x=c0 + m["center_x"], est_y=r0 + m["center_y"], margin=m["margin"]), ground, x, y, N / 2)[1]
        out.append((int(bool(way)), x, y, math.hypot(x - c - dx, y - r - dy), way))
    return out


def ground(tex):
    return repeats.Ground(SimpleNamespace(data=np.flipud(tex).copy(), res=1.0))  # it counts rows from the north (check_mirror.py)


def job(a):
    block, settings = a
    P, out = photos(block), {}
    D = sorted(P)
    for k, (mp, cam) in enumerate(((D[0], D[1]), (D[0], D[2]), (D[1], D[2]))):
        t = P[mp] / np.float32(255.0)
        full = match(P[cam], t, edge_channels(P[mp], 1.0), ground(t), k)
        for i, st in enumerate(settings):
            with tempfile.TemporaryDirectory() as d:
                meta = dict(site=block, photo=dict(source="Contains Satellogic EarthView data", date=mp, licence="CC BY 4.0"), check=dict(status="none", bound_m=None, tile_px=384, grid=4, ok=[False] * 16))
                info = pack.pack(d + "/m", P[mp], 1.0, np.zeros_like(t), meta, **st)
                w = Whole(reader.open_pack(d + "/m", info["id"]))
            out.setdefault(i, []).append(dict(compare(full, match(P[cam], w.t, w.f, ground(w.t), k)), block=block, pair=f"{mp[4:]}-{cam[4:]}", mb_per_km2=info["photo_mb_km2"]))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--settings", type=json.loads, nargs="+", required=True)
    a = ap.parse_args()
    with Pool(4, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        R = pool.map(job, [(b, a.settings) for b in BLOCKS], chunksize=1)
    T = [dict(setting=st, **total(sum((r[i] for r in R), []))) for i, st in enumerate(a.settings)]
    Path(a.out).write_text(json.dumps(dict(total=T, pairs=[[{k: v for k, v in r.items() if k not in ("d", "err_full", "err_packed")} for q in R for r in q[i]] for i in range(len(T))]), indent=1))
    for t in T:
        print(f"{json.dumps(t['setting']):50s} photo MB/km2 {t['mb_km2']:.3f}  good {t['kept']}/{t['full_good']} = {t['kept_pct']:.1f} % (+{t['new_good']})  wrong {t['bad']} (full {t['full_bad']}, new {t['new_bad']})  moved {t['d_median']:.2f} / {t['d_p95']:.2f} / {t['d_max']:.2f} m")
