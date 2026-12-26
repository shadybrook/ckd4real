"""Stored flights (gauntlet.py --patch-dir) matched again with today's map and with packed ones. Marks: results/onboard_map/PASS_MARKS.md.
Usage: python study.py choose --flights DIR --patches DIR --out F.json      all settings, loop 0, every 2nd picture
       python study.py judge  --flights DIR --patches DIR --out F.json --settings '{"codec": ...}'    loops 1 and 2, every picture, through the reader"""
import argparse
import json
import math
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import reader  # noqa: F401  (first: it sets the paths)
import cv2
import numpy as np

import pack
from evaluate_v2 import load
from frontend import StableGround, fuse
from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2
from navfix import _to_world

SETTINGS = [dict(codec="png")] + [dict(codec="webp", quality=q) for q in (5, 10, 20, 30, 50)] + [dict(codec="jpeg", quality=q) for q in (10, 20, 35, 50)] + [dict(codec="avif", quality=q) for q in (20, 40)] \
    + [dict(codec="webp", quality=q, stored_res_m=r) for r, q in ((0.9, 20), (0.9, 50), (1.2, 30), (1.2, 60))] + [dict(levels=n) for n in (16, 8)] + [dict(levels=n, lcn=True) for n in (8, 4, 2)] + [dict(codec="webp", quality=20, lcn=True)]
WRONG_M, RADIUS_M = 10.0, 60.0


class Whole:
    """The packed map unpacked in one piece: the same numbers as the reader's windows (tested), faster for a study."""

    def __init__(self, m):
        H, W = m.shape
        self.t = m.photo(0, H, 0, W)
        self.f = reader.edges(self.t * np.float32(255.0), m.res, m.h["edge_mean"])


def replay(patches, flight, tex, feat, ground, res, every=1):
    """[(accepted, x, y, error, way)] per picture. tex, feat: anything that takes [r0:r1, c0:c1]."""
    z, rows, out = np.load(patches), load(flight), []
    data = z["data"]
    for i in range(0, len(z["n"]), every):
        n, rc, cc = int(z["n"][i]), int(z["rc"][i]), int(z["cc"][i])
        if n == 0:
            out.append((0, 0, 0, 0, ""))
            continue
        q, s = data[z["off"][i]:z["off"][i + 1]].reshape(n, n), n + 2 * int(math.ceil(RADIUS_M / res))
        r0, c0 = rc - s // 2, cc - s // 2
        p, c = dict(n=n, res=res, rc=rc, cc=cc, r0=r0, c0=c0), z["c_est"][i]
        try:
            v = match_v2(q.astype(np.float32), tex[r0:r0 + s, c0:c0 + s] * np.float32(255.0), res)
            m = match_struct(q, feat[r0:r0 + s, c0:c0 + s], res)
        except reader.NoMapHere:
            out.append((-1, 0, 0, 0, "no_map"))
            continue
        x, y = _to_world(p, c, v["center_x"], v["center_y"])
        e = _to_world(p, c, m["center_x"], m["center_y"])
        f = dict(v2_reason="", v2_est_x=x, v2_est_y=y, **{f"v2_{k}": v[k] for k in ("raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m")})
        way = fuse(f, dict(est_x=e[0], est_y=e[1], margin=m["margin"]), ground, cc * res + x - c[0], rc * res + y - c[1], n * res / 2)[1]
        out.append((int(bool(way)), x, y, math.hypot(x - rows[i]["true_x"], y - rows[i]["true_y"]), way))
    return out


def compare(full, packed):
    """The counts behind marks (a) to (c)."""
    good = lambda r: r[0] == 1 and r[3] <= WRONG_M
    bad = lambda r: r[0] == 1 and r[3] > WRONG_M
    d = [math.hypot(a[1] - b[1], a[2] - b[2]) for a, b in zip(full, packed) if good(a) and good(b)]
    return dict(n=len(full), full_good=sum(map(good, full)), full_bad=sum(map(bad, full)), kept=len(d), new_good=sum(good(b) and not good(a) for a, b in zip(full, packed)),
                bad=sum(map(bad, packed)), new_bad=sum(bad(b) and not bad(a) for a, b in zip(full, packed)), d=[round(v, 3) for v in d],
                err_full=[round(a[3], 3) for a in full if good(a)], err_packed=[round(b[3], 3) for b in packed if good(b)])


def total(rows):
    """Sum over sites; mean and worst size."""
    t = {k: sum(r[k] for r in rows) for k in ("n", "full_good", "full_bad", "kept", "new_good", "bad", "new_bad")}
    d, mb = np.array(sum((r["d"] for r in rows), [])), [r["mb_per_km2"] for r in rows if "mb_per_km2" in r]
    t.update(kept_pct=100 * t["kept"] / max(1, t["full_good"]), d_median=float(np.median(d)), d_p95=float(np.percentile(d, 95)), d_max=float(d.max()))
    for k in ("err_full", "err_packed"):
        e = np.array(sum((r[k] for r in rows), []))
        t[k] = [float(np.median(e)), float(np.percentile(e, 95))]
    if mb:
        t.update(mb_km2=float(np.mean(mb)), mb_km2_worst=float(max(mb)))
    return t


def job(a):
    site, loops, every, settings, whole, patches, flights, start = a
    from sites import GauntletSite
    s, res, out = GauntletSite(site), None, []
    res, g = s.res, StableGround(site)
    feat = edge_channels(s.map_tex.data * np.float32(255.0), res)
    where = [(Path(patches) / site / f"loop{k:03d}.npz", Path(flights) / site / f"loop{k:03d}" / "frames.csv") for k in loops]
    full = sum((replay(p, f, s.map_tex.data, feat, g, res, every) for p, f in where), [])
    with tempfile.TemporaryDirectory() as d:
        for st in settings:
            info = pack.pack_site(s, d + "/m", **st)
            m = reader.open_pack(d + "/m", info["id"])
            w = Whole(m) if whole else None
            got = sum((replay(p, f, w.t if whole else m.map_tex.data, w.f if whole else m.feat, m.ground, res, every) for p, f in where), [])
            out.append(dict(site=site, setting=st, **compare(full, got), **{k: info[k] for k in ("mb_per_km2", "photo_mb_km2", "heights_mb_km2")}))
    print(site, f"{time.time() - start:.0f} s", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("choose", "judge"))
    for k in ("flights", "patches", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--settings", type=json.loads, nargs="+")
    ap.add_argument("--sites", nargs="+")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    sites = a.sites or sorted(p.name for p in Path(a.patches).iterdir())
    st = a.settings or SETTINGS
    loops, every = ([0], 2) if a.what == "choose" else ([1, 2], 1)
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        R = pool.map(job, [(s, loops, every, st, a.what == "choose", a.patches, a.flights, time.time()) for s in sites], chunksize=1)
    T = [dict(setting=x, **total([r[i] for r in R])) for i, x in enumerate(st)]
    Path(a.out).write_text(json.dumps(dict(what=a.what, total=T, sites=[[{k: v for k, v in r.items() if k not in ("d", "err_full", "err_packed")} for r in q] for q in R]), indent=1))
    for t in T:
        print(f"{json.dumps(t['setting']):62s} MB/km2 {t['mb_km2']:.3f} (worst {t['mb_km2_worst']:.3f})  good {t['kept']}/{t['full_good']} = {t['kept_pct']:.1f} % (+{t['new_good']})  wrong {t['bad']} (full {t['full_bad']}, new {t['new_bad']})  moved {t['d_median']:.2f} / {t['d_p95']:.2f} / {t['d_max']:.2f} m")


if __name__ == "__main__":
    main()
