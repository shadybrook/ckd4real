"""Two example pictures for the report. Development site Veraval and Porbandar only, never Visakhapatnam.

  python india_pictures.py match OUT.png     one accepted match of a Veraval flight (VER-1, Oct 23 as the map, Nov 1 as the camera, flown again), drawn at random among those of typical error
  python india_pictures.py shift OUT.png     the same coordinates at Porbandar on Dec 20 and on Dec 27"""
import argparse
import csv
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import india                                                                     # first: sets the paths
from india import WORK, gauntlet, run_s0, sites

FONT = lambda s, w="Medium": ImageFont.truetype(f"/usr/share/fonts/opentype/inter/Inter-{w}.otf", s)
P, INK, INK2, ORANGE, BLUE = 720, "#191919", "#666666", "#f47230", "#257de0"
tone = lambda a: np.clip((a - np.percentile(a, 1)) / (np.percentile(a, 99) - np.percentile(a, 1)) * 255, 0, 255).astype(np.uint8)


def canvas(tiles, heads, title, foot):
    W = 40 + len(tiles) * (P + 30) + 10; can = Image.new("RGB", (W, P + 182 + 34 * len(foot)), "white"); d = ImageDraw.Draw(can); d.text((40, 30), title, fill=INK, font=FONT(38, "SemiBold"))
    for i, (t, h) in enumerate(zip(tiles, heads)):
        can.paste(t, (40 + i * (P + 30), 145)); d.text((40 + i * (P + 30), 100), h, fill=INK, font=FONT(26))
    for i, f in enumerate(foot):
        d.text((40, P + 165 + 34 * i), f, fill=INK2, font=FONT(22, "Regular"))
    return can


def big(a, marks=(), res=None, scale_m=20):
    """a: grey, north up. marks: (x, y, colour, kind) in pixels of a."""
    k = P / a.shape[0]; im = Image.fromarray(cv2.resize(tone(a), (P, P), interpolation=cv2.INTER_CUBIC)).convert("RGB"); d = ImageDraw.Draw(im)
    for x, y, c, kind in marks:
        x, y = x * k, y * k
        if kind == "cross":
            for w, col in ((9, "white"), (4, c)):
                d.line([(x - 24, y), (x + 24, y)], fill=col, width=w); d.line([(x, y - 24), (x, y + 24)], fill=col, width=w)
        elif kind == "ring":
            d.ellipse([x - 17, y - 17, x + 17, y + 17], outline="white", width=10); d.ellipse([x - 15, y - 15, x + 15, y + 15], outline=c, width=5)
        else:
            d.rectangle([x - kind * k, y - kind * k, x + kind * k, y + kind * k], outline="white", width=8); d.rectangle([x - kind * k + 2, y - kind * k + 2, x + kind * k - 2, y + kind * k - 2], outline=c, width=4)
    if res:
        w = scale_m / res * k; d.rectangle([P - 30 - w - 12, P - 68, P - 18, P - 16], fill="white"); d.line([(P - 30 - w + 6, P - 28), (P - 24, P - 28)], fill=INK, width=5); d.text((P - 27 - w / 2 + 3, P - 48), f"{scale_m} m", fill=INK, font=FONT(22), anchor="mm")
    return im


def match(out):
    name, k = "VER-1_1023_1101_100a", 200000; india.build("veraval", "VER-1", 100); run_s0.AGL_OVER_HIGHEST_M = 100.0
    st = gauntlet.task((name, k, str(WORK / "raw"), 2.0, [80.0, 70.0, 60.0, 50.0], str(WORK / "patches"))); assert st[2] in ("ok", "skipped"), st
    rows = list(csv.DictReader(open(WORK / "raw" / name / f"loop{k:03d}" / "frames.csv"))); z = np.load(WORK / "patches" / name / f"loop{k:03d}.npz"); s = sites.GauntletSite(name)
    kept = np.load(india.OUT / "flights" / "veraval_100" / "VER-1.npz"); c = lambda q: kept[f"{name}/{k}/{q}"]; v = np.stack([c("match_dx"), c("match_dy")], 1); e = np.hypot(*v.T)
    from gates import stage1
    fl = [r for n, kk, r in india.flights("veraval", 100) if n == name and kk == k][0]; ok = np.array([stage1(f, india.frontend.V2)[0] for f in fl]); med = np.median(e[ok])
    i = int(np.random.default_rng(1).choice(np.flatnonzero(ok & (np.abs(e - med) < 0.3)))); n, o = int(z["n"][i]), z["off"]; patch = np.flipud(z["data"][o[i]:o[i + 1]].reshape(n, n)); res = s.res
    m = s.map_tex.data * (255 if s.map_tex.data.max() <= 1.01 else 1); shift = np.array([float(rows[i]["v2_est_x"]) - z["c_est"][i][0], float(rows[i]["v2_est_y"]) - z["c_est"][i][1]])
    found = np.array([z["cc"][i], z["rc"][i]], float) + shift / res; true = found - v[i] / res; H = 150; c0 = np.clip(np.round(found).astype(int), H, m.shape[0] - H)      # columns east, rows north
    area = np.flipud(m[c0[1] - H:c0[1] + H, c0[0] - H:c0[0] + H]); at = lambda q: (q[0] - c0[0] + H, H - (q[1] - c0[1])); a, b = np.round(found).astype(int) - n // 2
    spot = np.flipud(m[b:b + n, a:a + n]); print("frame", i, "of", len(rows), "patch", n * res, "m, match error", e[i].round(2), "median of the flight", med.round(2), "accepted", ok.sum(), "| patch against the found place, correlation", np.corrcoef(patch.ravel().astype(float), spot.ravel())[0, 1].round(3))
    canvas([big(patch, res=res), big(spot, res=res), big(area, [(*at(found), BLUE, n / 2), (*at(true), ORANGE, "cross")], res=res, scale_m=50)],
           ["Drone's view, November 1, 2022", "Place found on the map, October 23, 2022", "On the wider map"], f"Found on the map, {e[i]:.1f} m from the true place",
           ["Blue square: where the software puts the view. Orange cross: the true centre. A typical match of this flight, drawn at random.",
            "Simulated flight at 100 m over real satellite photos near Veraval, Gujarat. Contains Satellogic EarthView data, CC BY 4.0."]).save(out)


def shift(out):
    im, _ = india.block_images("porbandar", "POR-1"); x, y, h = 590, 650, 75; import certify_maps as cm
    A, B = im["1220"], im["1227"]; q = [t for t in cm.register(cv2.resize(A, None, fx=1 / 0.6, fy=1 / 0.6)[:1666, :1666], cv2.resize(B, None, fx=1 / 0.6, fy=1 / 0.6)[:1666, :1666]) if t["counted"]]
    off = np.array([np.median([t["east_m"] for t in q]), np.median([t["north_m"] for t in q])]); print("shift of Dec 27 against Dec 20, east / north, m", off.round(1), math.hypot(*off))
    cut = lambda g: g[y - h:y + h, x - h:x + h]
    canvas([big(cut(A), [(h, h, ORANGE, "cross")], res=1.0), big(cut(B), [(h, h, ORANGE, "cross")], res=1.0)], ["December 20, 2022", "December 27, 2022"], f"The same coordinates, one week apart: {math.hypot(*off):.0f} m off",
           ["The cross marks the same coordinates in both photos. The map check", "before the flight finds this shift. Porbandar, Gujarat.", "Contains Satellogic EarthView data, CC BY 4.0."]).save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["match", "shift"]); ap.add_argument("out"); a = ap.parse_args(); globals()[a.what](a.out)
