"""Fetch the gauntlet: 1 km windows over many US terrain types (NAIP imagery + 3DEP elevation).

For each site in SITES: find NAIP items covering the centre (Planetary Computer STAC), take the
newest with gsd <= 0.6 m as the WORLD (what the camera sees) and the newest one flown at least
two years earlier with gsd <= 1.0 m as the MAP (onboard). Both are cropped server-side to the same
1666 x 1666 px, 0.6 m grid in the site's UTM zone (NAD83, EPSG:269zz), plus 3DEP 1/3 arc-second.
Then the PNG alpha is checked (every pixel must have data) and the DEM saved as metres (.npy).

Writes data/sites/<name>/{world.png, map.png, dem.tif, dem_m.npy, manifest.json}.
Re-running skips files already present; checksums go into each manifest.
Usage: python -I fetch_sites.py [--only name ...]
"""

import argparse
import hashlib
import json
import math
import struct
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

API = "https://planetarycomputer.microsoft.com/api"
OUT = Path(__file__).resolve().parent / "sites"
RES, N_PX = 0.6, 1666

# name: (lon, lat, terrain class, split, note). Classes were checked by eye against the fetched images
# and the split balanced per class, both before any gauntlet result existed:
# dev sites may be used for tuning; test sites are scored and reported, never tuned on.
SITES = {
    "kelso_mixed":        (-115.7110, 34.8935, "desert", "dev", "Kelso dune edge, road, wash (S0 window)"),
    "kelso_dunes":        (-115.7315, 34.9216, "dunes", "dev", "Kelso dune field (S0 window)"),
    "white_sands":        (-106.3300, 32.8000, "dunes", "test", "gypsum dunes, sparse shrubs, NM"),
    "nebraska_sandhills": (-101.0000, 42.0000, "grassland", "test", "grass-covered dunes, NE"),
    "gila_bend":          (-112.7500, 32.9500, "desert", "test", "desert scrub, roads, fields edge, AZ"),
    "amboy":              (-115.7900, 34.5450, "desert", "dev", "sand-covered lava hummocks, CA"),
    "craters_moon":       (-113.5500, 43.4200, "desert", "test", "vegetated lava field, ID"),
    "black_rock_playa":   (-119.1000, 40.8500, "playa", "dev", "near-featureless playa, NV (negative control)"),
    "bonneville":         (-113.8500, 40.7700, "playa", "test", "near-featureless salt flat, UT (negative control)"),
    "badlands":           (-102.2500, 43.8500, "rugged", "dev", "eroded badlands, SD"),
    "monument_valley":    (-110.1000, 36.9800, "desert", "test", "red sand plain with outcrops, AZ/UT"),
    "garden_city":        (-100.8500, 37.9500, "built", "dev", "small town: houses, school, sports fields, KS"),
    "champaign":          (-89.4000, 40.1000, "farmland", "test", "fields, solar farm, farmstead, IL"),
    "central_valley":     (-120.0000, 36.6000, "farmland", "dev", "orchards and fields, CA"),
    "west_texas":         (-101.5000, 31.0000, "grassland", "dev", "scrub rangeland with tracks, TX"),
    "ozarks":             (-91.8000, 37.0000, "forest", "dev", "mixed forest and clearings, MO"),
    "west_virginia":      (-80.3000, 38.4000, "forest", "test", "forest, mine benches; world autumn vs map summer, WV"),
    "idaho_conifer":      (-115.5000, 45.0000, "forest", "dev", "conifer forest, ID"),
    "minnesota_lakes":    (-92.5000, 47.8000, "forest", "test", "forest, bog, clearings, MN"),
    "louisiana_marsh":    (-90.5000, 29.3000, "water", "dev", "open water only, LA (negative control)"),
    "outer_banks":        (-75.4700, 35.5900, "built", "test", "coastal village, sound shoreline, NC"),
    "mississippi_delta":  (-91.0000, 33.0000, "farmland", "test", "flooded fields (world) vs bare fields (map), MS"),
    "rocky_mountain":     (-105.6500, 40.3000, "rugged", "test", "alpine cliffs near treeline, 650 m relief, CO"),
    "chandler":           (-111.9000, 33.3000, "farmland", "dev", "fallow and irrigated fields, AZ"),
    "wichita":            (-97.3300, 37.6900, "built", "test", "low-rise city with river, KS"),
}


# The two Kelso sites reuse the S0 windows exactly (UTM 11N top-left corners from data/kelso).
TOPLEFT = {"kelso_mixed": (616999.8, 3861991.8), "kelso_dunes": (615000.0, 3865000.2)}


def utm_from_lonlat(lon, lat):
    """Forward transverse Mercator (GRS80, Snyder 1987). Good to centimetres inside a zone."""
    zone = int((lon + 180) // 6) + 1
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2)
    lam0 = math.radians(-183 + 6 * zone)
    phi, lam = math.radians(lat), math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    T = math.tan(phi) ** 2; C = ep2 * math.cos(phi) ** 2; A = math.cos(phi) * (lam - lam0)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * phi
             - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * phi)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * phi)
             - (35 * e2 ** 3 / 3072) * math.sin(6 * phi))
    E = 500000 + k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120)
    Nn = k0 * (M + N * math.tan(phi) * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
                                        + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720))
    return zone, E, Nn


def fetch(url, timeout=600):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            if attempt == 3:
                raise
            print(f"  retry {attempt + 1} after {exc}")
            time.sleep(5 * (attempt + 1))


def search(collection, lon, lat):
    body = json.dumps(dict(collections=[collection], limit=100,
                           intersects=dict(type="Point", coordinates=[lon, lat]))).encode()
    req = urllib.request.Request(f"{API}/stac/v1/search", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["features"]


def contains(item, lon, lat, margin_deg):
    b = item["bbox"]
    return (b[0] + margin_deg < lon < b[2] - margin_deg) and (b[1] + margin_deg < lat < b[3] - margin_deg)


def read_tiff_f32(b):
    off = struct.unpack("<I", b[4:8])[0]; n = struct.unpack("<H", b[off:off + 2])[0]
    tags = {}
    for i in range(n):
        e = b[off + 2 + 12 * i: off + 14 + 12 * i]
        tag, typ, cnt = struct.unpack("<HHI", e[:8])
        size = {3: 2, 4: 4, 12: 8}.get(typ)
        if size is None:
            continue
        fmt = {3: "H", 4: "I", 12: "d"}[typ]
        raw = e[8:8 + size * cnt] if size * cnt <= 4 else b[struct.unpack("<I", e[8:12])[0]:][:size * cnt]
        tags[tag] = struct.unpack("<" + fmt * cnt, raw)
    spp = tags.get(277, (1,))[0]
    assert tags[259][0] == 1 and tags.get(284, (1,))[0] == 1, "expected an uncompressed, chunky TIFF"
    assert all(v == 32 for v in tags[258]) and all(v == 3 for v in tags.get(339, (3,) * spp)), "expected float32"
    w, h = tags[256][0], tags[257][0]
    data = b"".join(b[o:o + c] for o, c in zip(tags[273], tags[279]))
    arr = np.frombuffer(data, "<f4", count=w * h * spp).reshape(h, w, spp)
    return arr[..., 0], arr[..., 1:]       # band 1 = elevation; further bands = mask (255 = valid)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def snap_to_quarter_quad(lon, lat):
    """NAIP tiles are 3.75' (0.0625 deg) quarter-quads; round-number coordinates sit on their corners.
    Move to the nearest tile centre (at most ~3.5 km) so one item per year covers the whole window."""
    q = 0.0625
    return (math.floor(lon / q) * q + q / 2, math.floor(lat / q) * q + q / 2)


def fetch_site(name, lon, lat, cls, split, note):
    if name not in TOPLEFT:
        lon, lat = snap_to_quarter_quad(lon, lat)
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    zone, E, Nn = utm_from_lonlat(lon, lat)
    epsg = 26900 + zone
    x0 = round((E - RES * N_PX / 2) / RES) * RES          # window corners on a 0.6 m grid
    y1 = round((Nn + RES * N_PX / 2) / RES) * RES
    if name in TOPLEFT:
        x0, y1 = TOPLEFT[name]
    bbox = f"{x0:.1f},{y1 - RES * N_PX:.1f},{x0 + RES * N_PX:.1f},{y1:.1f}"
    items = [it for it in search("naip", lon, lat) if contains(it, lon, lat, 0.012)]
    items.sort(key=lambda it: it["properties"]["datetime"], reverse=True)
    world = next(it for it in items if (it["properties"].get("gsd") or 9) <= 0.6)
    wy = int(world["properties"]["datetime"][:4])
    mp = next(it for it in items if int(it["properties"]["datetime"][:4]) <= wy - 2
              and (it["properties"].get("gsd") or 9) <= 1.0)
    dem_items = [it for it in search("3dep-seamless", lon, lat)
                 if it["properties"].get("gsd") == 10 and contains(it, lon, lat, 0.012)]
    dem_item = dem_items[0]
    crs = f"coord_crs=epsg:{epsg}&dst_crs=epsg:{epsg}"
    files = {}
    for role, it in (("world", world), ("map", mp)):
        url = (f"{API}/data/v1/item/bbox/{bbox}/{N_PX}x{N_PX}.png?collection=naip&item={it['id']}"
               f"&assets=image&asset_bidx=image%7C1%2C2%2C3&{crs}&resampling=bilinear")
        p = d / f"{role}.png"
        if not p.exists():
            p.write_bytes(fetch(url))
        b = p.read_bytes()
        files[role] = dict(file=p.name, url=url, item=it["id"], datetime=it["properties"]["datetime"],
                           gsd=it["properties"].get("gsd"), bytes=len(b), sha256=sha(b))
    url = (f"{API}/data/v1/item/bbox/{bbox}/{N_PX}x{N_PX}.tif?collection=3dep-seamless&item={dem_item['id']}"
           f"&assets=data&{crs}&resampling=bilinear")
    p = d / "dem.tif"
    if not p.exists():
        p.write_bytes(fetch(url))
    b = p.read_bytes()
    files["dem"] = dict(file=p.name, url=url, item=dem_item["id"], bytes=len(b), sha256=sha(b))
    z, mask = read_tiff_f32(b)
    z = z.astype(np.float32)
    if mask.size and not (mask == 255).all():
        raise RuntimeError("DEM has masked (no-data) pixels in the window")
    np.save(d / "dem_m.npy", z)
    man = dict(name=name, lon=lon, lat=lat, nominal_lonlat=list(SITES[name][:2]), terrain=cls, split=split, note=note, epsg=epsg,
               top_left_utm=[x0, y1], bbox_utm=bbox, res_m=RES, size_px=N_PX, files=files,
               dem_range_m=[float(z.min()), float(z.max())], dem_finite=bool(np.isfinite(z).all()),
               fetched_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    (d / "manifest.json").write_text(json.dumps(man, indent=2))
    return man


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    for name, spec in SITES.items():
        if args.only and name not in args.only:
            continue
        try:
            m = fetch_site(name, *spec)
            print(f"{name}: world {m['files']['world']['datetime'][:10]} ({m['files']['world']['gsd']} m), "
                  f"map {m['files']['map']['datetime'][:10]} ({m['files']['map']['gsd']} m), "
                  f"DEM {m['dem_range_m'][0]:.0f}-{m['dem_range_m'][1]:.0f} m", flush=True)
        except Exception as exc:
            print(f"{name}: FAILED {type(exc).__name__}: {exc}", flush=True)


if __name__ == "__main__":
    main()
