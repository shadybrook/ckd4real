"""Which photo is right? Every NAIP year of a site registered to USGS 3DEP lidar, which is surveyed, not photographed.

Lidar intensity (near-infrared brightness, 2 m) and height above ground (trees, buildings) are matched to each photo by edge DIRECTION
(matcher_struct), because brightness differs between sensors. Per site 25 tiles of 187 m; a tile votes if its peak beats
the runner-up by MARGIN; the site offset is the median vote and counts if >= 6 tiles lie within 3 m of it.
Diagnosis on random development sites only. It reads the simulator's world image, so no navigation system may use this output.
Usage: python lidar_truth.py IMAGE_DIR [--sites ...]   (needs network: Planetary Computer)
"""
import argparse
import io
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data"))
import certify_maps as cm                                                       # noqa: E402
import fetch_sites as fs                                                        # noqa: E402
from matcher_struct import edge_channels, match_struct                          # noqa: E402

RES, SEARCH, TILE, GRID, MARGIN, NEAR_M, MIN_NEAR = 1.2, 17, 156, 5, 0.02, 3.0, 6   # px at 1.2 m: 20 m search, 187 m tiles
ROOT = None


def lidar(d, man, kind):
    p = d / f"lidar_{kind}.npy"
    if not p.exists():
        n = man["size_px"] // 2; acc = np.full((n, n), np.nan, np.float32); ids = []
        crs = f"coord_crs=epsg:{man['epsg']}&dst_crs=epsg:{man['epsg']}"
        for it in fs.search(f"3dep-lidar-{kind}", man["lon"], man["lat"]):
            url = f"{fs.API}/data/v1/item/bbox/{man['bbox_utm']}/{n}x{n}.npy?collection=3dep-lidar-{kind}&item={it['id']}&assets=data&{crs}&resampling=bilinear"
            a = np.load(io.BytesIO(fs.fetch(url)))
            v, ok = a[0].astype(np.float32), a[-1] > 0
            acc = np.where(np.isnan(acc) & ok, v, acc); ids.append(it["id"])
        np.save(p, acc); (d / f"lidar_{kind}.json").write_text(json.dumps(ids))
    return np.load(p)


def votes(img, L):
    """Offset (E, N) of photo features from lidar features per tile, metres."""
    feat, n, out = edge_channels(img, RES), img.shape[0], []
    off = (n - GRID * TILE) // 2
    for r in range(GRID):
        for c in range(GRID):
            r0, c0 = off + r * TILE, off + c * TILE
            q = L[r0:r0 + TILE, c0:c0 + TILE]
            a, b = r0 - SEARCH, c0 - SEARCH
            if np.isnan(q).mean() > 0.02 or a < 0 or b < 0 or a + TILE + 2 * SEARCH > n or b + TILE + 2 * SEARCH > n or np.nanstd(q) < 1e-6:
                continue
            f = match_struct(np.nan_to_num(q, nan=float(np.nanmedian(q))), feat[a:a + TILE + 2 * SEARCH, b:b + TILE + 2 * SEARCH], RES)
            if f["margin"] >= MARGIN:
                out.append(((f["center_x"] - TILE / 2 - SEARCH) * RES, -(f["center_y"] - TILE / 2 - SEARCH) * RES))
    return np.array(out).reshape(-1, 2)


def job(name):
    cv2.setNumThreads(1)
    d = ROOT / name; man = json.loads((d / "manifest.json").read_text()); res = {}
    try:
        for kind in ("intensity", "hag"):
            L = lidar(d, man, kind)
            if np.isnan(L).mean() > 0.5:
                continue
            hi = np.nanpercentile(L, 99); L = np.clip(L, 0, hi) / max(hi, 1e-6) * 255
            for p in [d / "map.png", d / "world.png"] + sorted(d.glob("archive_*.png")):
                g = cv2.resize(cm.gray(p), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
                v = votes(g, L)
                if len(v):
                    m = np.median(v, 0); near = int((np.hypot(*(v - m).T) < NEAR_M).sum())
                    if near >= MIN_NEAR:
                        res[f"{kind}/{p.stem.replace('archive_', '')[:5].rstrip('-')}"] = (float(m[0]), float(m[1]), near)
    except Exception as e:
        return name, f"{type(e).__name__}: {e}"[:150]
    return name, res


def main():
    global ROOT
    ap = argparse.ArgumentParser(); ap.add_argument("images"); ap.add_argument("--sites", nargs="+"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out"); a = ap.parse_args(); ROOT = Path(a.images)
    names = a.sites or sorted(p.name for p in ROOT.iterdir() if (p / "certificate.json").exists())
    with Pool(a.workers) as pool:
        R = pool.map(job, names, chunksize=1)
    for n, r in R:
        print(n, r if isinstance(r, str) else "  ".join(f"{k} ({v[0]:+.1f},{v[1]:+.1f};{v[2]})" for k, v in r.items()) or "no agreement")
    if a.out:
        Path(a.out).write_text(json.dumps(dict(R)))


if __name__ == "__main__":
    main()
