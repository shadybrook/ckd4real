"""Map certification: bound each onboard map's georeferencing error from ARCHIVE imagery only.

Why: no gate or filter can see a constant map offset (west_virginia's map is 7 m off), so the
protection level must carry a map term. Until now that was NAIP's blanket 6 m spec. Here each map
is compared against up to two OTHER NAIP flights of the same window, flown before the mission
(the world image and anything as new as it are never read). The disagreement between independent
flights is a direct sample of how far an archive map can be off.

Method (constants fixed before any certified result was scored):
  - grey, local contrast normalised (sigma 4 m), 4 x 4 tiles of 416 px (250 m)
  - phase correlation per tile (Hanning window); a tile counts if response >= 0.15 and |shift| < 15 m
  - a pair (map, archive year) counts if >= 6 of 16 tiles count; its offset = median tile shift
  - certified if at least one pair counts:  bound = max(2.0, 1.5 * max |pair offset| + 1.0) m
  - otherwise uncertified:                  bound = 6.0 m (NAIP spec)
Writes data/sites/<site>/archive_<date>.png and certificate.json (with checksums).
Usage: python certify_maps.py [--only site ...]   (imports fetch_sites.py from this folder)
"""

import argparse
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

import fetch_sites as fs

TILE, GRID = 416, 4
MIN_RESPONSE, MAX_SHIFT_M, MIN_TILES = 0.15, 15.0, 6
FLOOR_M, FACTOR, MARGIN_M, SPEC_M = 2.0, 1.5, 1.0, 6.0


def lcn(g, res=0.6, sigma_m=4.0):
    g = g.astype(np.float32)
    s = sigma_m / res
    mu = cv2.GaussianBlur(g, (0, 0), s)
    sd = np.sqrt(np.maximum(cv2.GaussianBlur((g - mu) ** 2, (0, 0), s), 1e-6))
    return (g - mu) / (sd + 2.0)


def gray(path):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if im is None or im.shape[2] != 4 or not (im[..., 3] == 255).all():
        raise RuntimeError(f"{path.name}: missing or masked")
    return cv2.cvtColor(np.ascontiguousarray(im[..., :3]), cv2.COLOR_BGR2GRAY)


def register(a, b, res=0.6):
    """Per-tile shift of b relative to a (metres, east/north) and response."""
    A, B = lcn(a, res), lcn(b, res)
    win = cv2.createHanningWindow((TILE, TILE), cv2.CV_32F)
    off = (A.shape[0] - GRID * TILE) // 2
    tiles = []
    for i in range(GRID):
        for j in range(GRID):
            r0, c0 = off + i * TILE, off + j * TILE
            (dx, dy), resp = cv2.phaseCorrelate(A[r0:r0 + TILE, c0:c0 + TILE], B[r0:r0 + TILE, c0:c0 + TILE], win)
            east, north = dx * res, -dy * res           # PNG rows run north to south
            ok = resp >= MIN_RESPONSE and math.hypot(east, north) < MAX_SHIFT_M
            tiles.append(dict(east_m=east, north_m=north, response=float(resp), counted=bool(ok)))
    return tiles


def certify(name):
    d = fs.OUT / name
    man = json.loads((d / "manifest.json").read_text())
    world_dt, map_item = man["files"]["world"]["datetime"], man["files"]["map"]["item"]
    map_year = man["files"]["map"]["datetime"][:4]
    items = [it for it in fs.search("naip", man["lon"], man["lat"]) if fs.contains(it, man["lon"], man["lat"], 0.012)]
    items = [it for it in items if it["properties"]["datetime"] < world_dt[:10]          # before the mission
             and it["properties"]["datetime"][:4] not in (map_year, world_dt[:4])
             and it["id"] != map_item and (it["properties"].get("gsd") or 9) <= 1.0]
    items.sort(key=lambda it: it["properties"]["datetime"], reverse=True)
    picked, years = [], set()
    for it in items:
        y = it["properties"]["datetime"][:4]
        if y not in years:
            picked.append(it); years.add(y)
        if len(picked) == 2:
            break
    x0, y1 = man["top_left_utm"]
    crs = f"coord_crs=epsg:{man['epsg']}&dst_crs=epsg:{man['epsg']}"
    m = gray(d / "map.png")
    pairs = []
    for it in picked:
        dt = it["properties"]["datetime"][:10]
        p = d / f"archive_{dt}.png"
        url = (f"{fs.API}/data/v1/item/bbox/{man['bbox_utm']}/{fs.N_PX}x{fs.N_PX}.png?collection=naip&item={it['id']}"
               f"&assets=image&asset_bidx=image%7C1%2C2%2C3&{crs}&resampling=bilinear")
        if not p.exists():
            p.write_bytes(fs.fetch(url))
        b = p.read_bytes()
        try:
            tiles = register(m, gray(p))
        except RuntimeError as exc:
            pairs.append(dict(item=it["id"], date=dt, file=p.name, sha256=fs.sha(b), counted=False, error=str(exc)))
            continue
        ok = [t for t in tiles if t["counted"]]
        pair = dict(item=it["id"], date=dt, gsd=it["properties"].get("gsd"), file=p.name, url=url, sha256=fs.sha(b),
                    tiles_counted=len(ok), counted=len(ok) >= MIN_TILES, tiles=tiles)
        if pair["counted"]:
            e = float(np.median([t["east_m"] for t in ok])); n = float(np.median([t["north_m"] for t in ok]))
            pair.update(offset_east_m=e, offset_north_m=n, offset_m=math.hypot(e, n))
        pairs.append(pair)
    counted = [p for p in pairs if p["counted"]]
    if counted:
        bound = max(FLOOR_M, FACTOR * max(p["offset_m"] for p in counted) + MARGIN_M)
        status = "certified"
    else:
        bound, status = SPEC_M, "uncertified (NAIP spec)"
    cert = dict(site=name, map_item=map_item, status=status, map_bias_bound_m=bound, pairs=pairs,
                method=dict(tile_px=TILE, grid=GRID, min_response=MIN_RESPONSE, max_shift_m=MAX_SHIFT_M,
                            min_tiles=MIN_TILES, floor_m=FLOOR_M, factor=FACTOR, margin_m=MARGIN_M, spec_m=SPEC_M),
                world_image_read=False, made_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    (d / "certificate.json").write_text(json.dumps(cert, indent=2))
    return cert


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    for name in fs.SITES:
        if args.only and name not in args.only:
            continue
        try:
            c = certify(name)
            desc = ", ".join(f"{p['date'][:4]}: " + (f"{p['offset_m']:.1f} m ({p['tiles_counted']}/16)" if p["counted"]
                                                     else f"not counted ({p.get('tiles_counted', 0)}/16)")
                             for p in c["pairs"])
            print(f"{name:20s} {c['status']:24s} bound {c['map_bias_bound_m']:4.1f} m   [{desc}]", flush=True)
        except Exception as exc:
            print(f"{name}: FAILED {type(exc).__name__}: {exc}", flush=True)


if __name__ == "__main__":
    main()
