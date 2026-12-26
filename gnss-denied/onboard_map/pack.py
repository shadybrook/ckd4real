"""Cut the map one flight can need out of a site, pack it small, seal it. The reader is reader.py; the marks are in results/onboard_map/PASS_MARKS.md.

Usage: python pack.py --site NAME --plan plan.json --out flight.obmap
plan.json: {"waypoints_m": [[x, y], ...] in map metres (x east, y north from the south-west corner), "height_m": above ground, "drift_m": the largest
            distance from the plan that the flight may reach and still want a map, "tilt_deg": largest bank (default 30)}
Without --plan the whole site is packed. Prints the file number (SHA-256): keep it with the flight plan and give it to open_pack().
"""
import argparse
import hashlib
import json
import math
import struct
import zlib
from datetime import datetime, timezone

import cv2
import numpy as np

from reader import INDEX, MAGIC, channel_margin, stored_shape, tile_hash

PATCH_M, SEARCH_M = 80.0, 60.0                                                  # the largest patch and the search radius of px4/chain.py
DEFAULT = dict(codec="jpeg", quality=45, stored_res_m=None, levels=0, lcn=False, tile_px=256)          # results/onboard_map/REPORT.md; 75 for photos of 1 m pixels
DEM_STEP_PX, DEM_UNIT_M = 16, 0.1


def encode_photo(im, codec, quality, levels):
    if levels:
        im = np.round(im.astype(np.float32) / 255 * (levels - 1)).astype(np.uint8)
        codec, quality = "png", 0
    args = {"webp": [cv2.IMWRITE_WEBP_QUALITY, quality], "jpeg": [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_OPTIMIZE, 1], "avif": [cv2.IMWRITE_AVIF_QUALITY, quality, cv2.IMWRITE_AVIF_SPEED, 4],
            "png": [cv2.IMWRITE_PNG_COMPRESSION, 9]}[codec]
    ok, b = cv2.imencode({"jpeg": ".jpg"}.get(codec, "." + codec), im, args)
    assert ok, codec
    return b.tobytes()


def encode_heights(q):
    d = np.diff(np.diff(q, axis=0, prepend=0), axis=1, prepend=0)
    assert np.abs(d).max() < 32768, "heights too steep for 16 bits"
    d = d.astype(np.int16).view(np.uint16).ravel()
    return zlib.compress(np.concatenate([(d & 255).astype(np.uint8), (d >> 8).astype(np.uint8)]).tobytes(), 9)


def local_contrast(grey, res):
    """What matcher_v2 makes of the photo first (its lcn, sigma 4 m), kept as 0 to 255 for -3 to +3."""
    from matcher_v2 import lcn
    return np.clip((lcn(grey, 4.0 / res) + 3) / 6 * 255, 0, 255)


def edge_mean(grey, res):
    g = cv2.GaussianBlur(grey.astype(np.float32), (0, 0), 0.6 / res)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    return float(np.sqrt(gx * gx + gy * gy).mean())


def needed_tiles(plan, shape, res, T):
    """A tile is packed if any search window (with the edge matcher's border) of any place within reach touches it."""
    ny, nx = (-(-s // T) for s in shape)
    if plan is None:
        return np.ones((ny, nx), bool)
    w = np.array(plan["waypoints_m"], float)
    p = np.concatenate([np.linspace(a, b, max(2, int(math.dist(a, b) / 2) + 1)) for a, b in zip(w, w[1:])] or [w])
    half = PATCH_M / 2 + SEARCH_M + channel_margin(res) * res + 2
    reach = plan["drift_m"] + plan["height_m"] * math.tan(math.radians(plan.get("tilt_deg", 30.0))) + 2     # the camera looks to the side in a bank
    keep = np.zeros((ny, nx), bool)
    for i in range(ny):
        for j in range(nx):
            y0, y1, x0, x1 = i * T * res - half, (i + 1) * T * res + half, j * T * res - half, (j + 1) * T * res + half
            keep[i, j] = np.hypot(np.maximum(np.maximum(x0 - p[:, 0], p[:, 0] - x1), 0), np.maximum(np.maximum(y0 - p[:, 1], p[:, 1] - y1), 0)).min() <= reach
    return keep


def pack(out, grey, res, dem, meta, plan=None, dem_step=DEM_STEP_PX, dem_unit=DEM_UNIT_M, **setting):
    """grey: 0..255 (float or uint8), dem: metres, both rows south to north. meta: site, check, source, dates, licence, place. Returns a summary."""
    s = dict(DEFAULT, **setting)
    T, k, (H, W) = s["tile_px"], (s["stored_res_m"] or res) / res, grey.shape
    assert T % dem_step == 0 and dem.shape == grey.shape
    img = grey.astype(np.float32)
    if s["lcn"]:
        img = local_contrast(img, res).astype(np.float32)
    mean = edge_mean(img, res)
    if k != 1.0:                                                                 # blur to what the coarser pixels can hold, then take them
        gx, gy = np.meshgrid((np.arange(stored_shape(grey.shape, k)[1]) * k).astype(np.float32), (np.arange(stored_shape(grey.shape, k)[0]) * k).astype(np.float32))
        img = cv2.remap(cv2.GaussianBlur(img, (0, 0), 0.5 * math.sqrt(k * k - 1)), gx, gy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    img = np.clip(np.round(img), 0, 255).astype(np.uint8)
    base = float(np.floor(dem.min()))
    g, keep = T // dem_step, needed_tiles(plan, grey.shape, res, T)
    first = lambda t: int(np.ceil(t * T / k - 1e-9))
    index, blobs, off, photo_bytes, dem_bytes, lo, hi, area = [], [], 0, 0, 0, math.inf, -math.inf, 0.0
    for i in range(keep.shape[0]):
        for j in range(keep.shape[1]):
            if not keep[i, j]:
                index.append(INDEX.pack(0, 0, 0, b"\0" * 8))
                continue
            a = encode_photo(np.ascontiguousarray(img[first(i):first(i + 1), first(j):first(j + 1)]), s["codec"], s["quality"], s["levels"])
            r, c = np.minimum(i * T + np.arange(g + 1) * dem_step, H - 1), np.minimum(j * T + np.arange(g + 1) * dem_step, W - 1)
            z = dem[np.ix_(r, c)]
            b = encode_heights(np.round((z - base) / dem_unit).astype(np.int32))
            lo, hi = min(lo, float(z.min())), max(hi, float(z.max()))
            index.append(INDEX.pack(off, len(a), len(b), tile_hash((i, j), a, b)))
            blobs += [a, b]
            off, photo_bytes, dem_bytes = off + len(a) + len(b), photo_bytes + len(a), dem_bytes + len(b)
            area += (min(H, (i + 1) * T) - i * T) * (min(W, (j + 1) * T) - j * T) * res * res / 1e6
    header = dict(meta, shape=[H, W], res_m=res, stored_res_m=res * k, tile_px=T, codec=s["codec"] if not s["levels"] else "png", quality=s["quality"], levels=s["levels"], local_contrast=s["lcn"], edge_mean=mean,
                  dem=dict(step_px=dem_step, unit_m=dem_unit, base_m=base, min_m=lo, max_m=hi), plan=plan, area_km2=round(area, 6))
    h = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    body = b"".join([MAGIC, struct.pack("<I", len(h)), h, *index, *blobs])
    digest = hashlib.sha256(body)
    with open(out, "wb") as f:
        f.write(body + digest.digest())
    return dict(id=digest.hexdigest(), bytes=len(body) + 32, km2=area, mb_per_km2=(len(body) + 32) / 1e6 / area, photo_mb_km2=photo_bytes / 1e6 / area, heights_mb_km2=dem_bytes / 1e6 / area, tiles=int(keep.sum()))


def site_meta(name, manifest):
    """Header fields of a NAIP site: where, when, licence, and the map check tile by tile (as frontend.StableGround reads it)."""
    from frontend import StableGround
    from sites import SITES_DIR
    c = json.loads((SITES_DIR / name / "certificate.json").read_text())
    return dict(site=name, epsg=manifest["epsg"], top_left_utm=manifest["top_left_utm"], packed_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                photo=dict(source="USDA NAIP, " + manifest["files"]["map"]["item"], date=manifest["files"]["map"]["datetime"], licence="US public domain"), heights=dict(source="USGS 3DEP 1/3 arc-second", licence="US public domain"),
                check=dict(status=c["status"], bound_m=c["map_bias_bound_m"], made_utc=c["made_utc"], tile_px=c["method"]["tile_px"], grid=c["method"]["grid"], ok=StableGround(name).ok))


def pack_site(site, out, plan=None, **setting):
    """site: sites.GauntletSite"""
    return pack(out, np.round(site.map_tex.data * 255.0), site.res, site.map_dem.data, site_meta(site.name, site.manifest), plan, **setting)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from sites import GauntletSite
    print(json.dumps(pack_site(GauntletSite(a.site), a.out, json.load(open(a.plan)) if a.plan else None), indent=1))
