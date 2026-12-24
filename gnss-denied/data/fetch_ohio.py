"""Map crops and ground height for the 77 real drone photos of OpenDroneMap's Aukerman set (Ohio, June 29 2016, CC0; https://github.com/OpenDroneMap/odm_data_aukerman). Approved by the owner 2026-12-24 19:10 UTC.

Three NAIP years, none of them 2016: 2017-06-02 as the map (nearest in time and season), 2015 and 2019 for the map check. One window of 1666 x 1666 px at 0.6 m around the photos, as fetch_sites.py makes them, plus 3DEP elevation.
Writes OUT/{naip_YYYY.png, dem.tif, dem_m.npy} outside the repository and results/ohio/manifest.json. Files already there are kept. Usage: python fetch_ohio.py"""
import json
import time
from pathlib import Path

import cv2
import numpy as np

import fetch_sites as fs

OUT, MAN = Path("/home/user/ohio/map"), Path(__file__).resolve().parent.parent / "results" / "ohio" / "manifest.json"
BOX = (-81.7568, 41.3012, -81.7476, 41.3075); WEST_M = 60.0                       # the photos, and a shift that keeps the window on the western tile
ITEMS = {"2017": "oh_m_4108142_se_17_1_20170602_20171207", "2015": "oh_m_4108142_se_17_1_20150716_20151023", "2019": "oh_m_4108142_se_17_060_20191009_20200108"}


def main():
    lon, lat = (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2; zone, E, N = fs.utm_from_lonlat(lon, lat); half = fs.RES * fs.N_PX / 2; x0, y1 = round((E - WEST_M - half) / fs.RES) * fs.RES, round((N + half) / fs.RES) * fs.RES; side = fs.RES * fs.N_PX
    for q in ((BOX[0], BOX[1]), (BOX[0], BOX[3]), (BOX[2], BOX[1]), (BOX[2], BOX[3])):
        _, e, n = fs.utm_from_lonlat(*q); assert x0 < e < x0 + side and y1 - side < n < y1, q
    OUT.mkdir(parents=True, exist_ok=True); MAN.parent.mkdir(parents=True, exist_ok=True); bbox = f"{x0:.1f},{y1 - side:.1f},{x0 + side:.1f},{y1:.1f}"; crs = f"coord_crs=epsg:{26900 + zone}&dst_crs=epsg:{26900 + zone}"; F = {}
    def get(name, url, **more):
        p = OUT / name
        if not p.exists():
            p.write_bytes(fs.fetch(url))
        b = p.read_bytes(); F[name] = dict(url=url, bytes=len(b), sha256=fs.sha(b), **more); return b
    for y, item in ITEMS.items():
        get(f"naip_{y}.png", f"{fs.API}/data/v1/item/bbox/{bbox}/{fs.N_PX}x{fs.N_PX}.png?collection=naip&item={item}&assets=image&asset_bidx=image%7C1%2C2%2C3&{crs}&resampling=bilinear", item=item)
        im = cv2.imread(str(OUT / f"naip_{y}.png"), cv2.IMREAD_UNCHANGED); assert im.shape[:2] == (fs.N_PX, fs.N_PX); F[f"naip_{y}.png"]["share_with_data"] = float((im[..., 3] == 255).mean()) if im.shape[2] == 4 else 1.0
    d = [i for i in fs.search("3dep-seamless", lon, lat) if i["properties"].get("gsd") == 10 and fs.contains(i, lon, lat, 0.012)][0]
    z, mask = fs.read_tiff_f32(get("dem.tif", f"{fs.API}/data/v1/item/bbox/{bbox}/{fs.N_PX}x{fs.N_PX}.tif?collection=3dep-seamless&item={d['id']}&assets=data&{crs}&resampling=bilinear", item=d["id"])); assert not mask.size or (mask == 255).all(); np.save(OUT / "dem_m.npy", z.astype(np.float32))
    m = dict(epsg=26900 + zone, top_left_utm=[x0, y1], res_m=fs.RES, size_px=fs.N_PX, dem_range_m=[float(z.min()), float(z.max())], files=F, fetched_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())); MAN.write_text(json.dumps(m, indent=1)); print({k: (round(v["bytes"] / 1e6, 1), v.get("share_with_data")) for k, v in F.items()}, m["dem_range_m"])


if __name__ == "__main__":
    main()
