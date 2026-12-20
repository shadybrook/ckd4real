"""Fetch 1 km windows of real desert imagery and elevation over Kelso Dunes, CA.

Source: Microsoft Planetary Computer (public, no account).
  NAIP 0.6 m aerial imagery (USDA FSA, public domain), three years per window.
  USGS 3DEP seamless 1/3 arc-second (~10 m) DEM. No 1-2 m lidar covers this site.

The server crops and reprojects to UTM 11N (EPSG:26911). Every window's corners
sit on NAIP 2024's native 0.6 m pixel grid. For each window one GeoTIFF of the
2024 image is also fetched, so its embedded tags can prove the grid the PNGs use.

Usage: python -I fetch_kelso.py   (writes ./kelso/, skips files already present)
"""

import hashlib
import json
import struct
import time
import urllib.request
from pathlib import Path

API = "https://planetarycomputer.microsoft.com/api"
OUT = Path(__file__).resolve().parent / "kelso"
RES = 0.6
N_PX = 1666                      # 1666 * 0.6 = 999.6 m
WINDOWS = {                      # top-left corner (UTM 11N), on NAIP 2024's grid
    "mixed": (616999.8, 3861991.8),  # dune edge, dirt road, dry wash
    "dunes": (615000.0, 3865000.2),  # dune field only (stress test)
}
NAIP = {
    "2024": "ca_m_3411503_sw_11_060_20240502",          # world: what the camera sees
    "2020": "ca_m_3411503_sw_11_060_20200416",          # map: same season (April)
    "2018": "ca_m_3411503_sw_11_060_20180831_20190208", # map: late summer
}
DEM_ITEM = "n35w116-13"


def get(url: str, path: Path) -> dict:
    if not path.exists():
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=600) as r:
                    data = r.read()
                    ctype = r.headers.get("Content-Type")
                break
            except Exception as exc:  # network hiccup: back off and retry
                if attempt == 3:
                    raise
                print(f"  retry {attempt + 1} after {exc}")
                time.sleep(5 * (attempt + 1))
        path.write_bytes(data)
        print(f"  {path.name}: {len(data) / 1e6:.1f} MB ({ctype})")
    data = path.read_bytes()
    return dict(file=path.name, url=url, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def stac_item(collection: str, item: str) -> dict:
    with urllib.request.urlopen(f"{API}/stac/v1/collections/{collection}/items/{item}", timeout=60) as r:
        return json.load(r)


def geotiff_grid(path: Path) -> dict:
    """Read ModelPixelScale (33550) and ModelTiepoint (33922) from a little-endian TIFF."""
    b = path.read_bytes()
    assert b[:2] == b"II", "expected a little-endian TIFF"
    off = struct.unpack("<I", b[4:8])[0]
    n = struct.unpack("<H", b[off:off + 2])[0]
    out = {}
    for i in range(n):
        e = b[off + 2 + 12 * i: off + 14 + 12 * i]
        tag, typ, cnt = struct.unpack("<HHI", e[:8])
        if tag in (33550, 33922) and typ == 12:
            p = struct.unpack("<I", e[8:12])[0]
            out[tag] = struct.unpack("<" + "d" * cnt, b[p:p + 8 * cnt])
    return dict(pixel_size=out[33550][:2], top_left=out[33922][3:5])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = dict(source="Microsoft Planetary Computer data API (bbox crop)", crs="EPSG:26911",
                    res_m=RES, size_px=N_PX, windows={}, items={})
    for year, item in NAIP.items():
        props = stac_item("naip", item)["properties"]
        manifest["items"][item] = dict(datetime=props.get("datetime"), gsd=props.get("gsd"),
                                       proj_transform=props.get("proj:transform"))
    props = stac_item("3dep-seamless", DEM_ITEM)["properties"]
    manifest["items"][DEM_ITEM] = dict(gsd=props.get("gsd"), datetime=props.get("datetime"))

    for name, (x0, y1) in WINDOWS.items():
        bbox = f"{x0},{y1 - RES * N_PX:.1f},{x0 + RES * N_PX:.1f},{y1}"
        crs = "coord_crs=epsg:26911&dst_crs=epsg:26911"
        print(f"window {name}: bbox {bbox}")
        files = {}
        for year, item in NAIP.items():
            url = (f"{API}/data/v1/item/bbox/{bbox}/{N_PX}x{N_PX}.png?collection=naip&item={item}"
                   f"&assets=image&asset_bidx=image%7C1%2C2%2C3&{crs}&resampling=nearest")
            files[f"naip_{year}"] = get(url, OUT / f"{name}_naip_{year}.png")
        url = (f"{API}/data/v1/item/bbox/{bbox}/{N_PX}x{N_PX}.tif?collection=naip&item={NAIP['2024']}"
               f"&assets=image&{crs}&resampling=nearest")
        files["naip_2024_geotiff"] = get(url, OUT / f"{name}_naip_2024_check.tif")
        files["naip_2024_geotiff"]["grid"] = geotiff_grid(OUT / f"{name}_naip_2024_check.tif")
        url = (f"{API}/data/v1/item/bbox/{bbox}/{N_PX}x{N_PX}.tif?collection=3dep-seamless&item={DEM_ITEM}"
               f"&assets=data&{crs}&resampling=bilinear")
        files["dem"] = get(url, OUT / f"{name}_dem.tif")
        files["dem"]["grid"] = geotiff_grid(OUT / f"{name}_dem.tif")
        manifest["windows"][name] = dict(bbox_utm=bbox, top_left_utm=[x0, y1], files=files)
    manifest["fetched_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    total = sum(f["bytes"] for w in manifest["windows"].values() for f in w["files"].values())
    print(f"done: {total / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
