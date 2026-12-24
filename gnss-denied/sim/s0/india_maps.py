"""The US map certificate on Indian photos (mark I6 of results/india/PASS_MARKS.md), and a look at the map photos for labelling.

  python india_maps.py certify --site porbandar --map 1227     the procedure and constants of data/certify_maps.py: the map photo against the site's other dates, four windows per block
  python india_maps.py look --site porbandar --out PNG         the oldest date (always a map) of every block in one picture; nothing else is shown

Final sites are refused until the freeze (india.may_open)."""
import argparse
import json
import math

import cv2
import numpy as np

import india                                                                     # first: sets the paths
import certify_maps as cm


def window(g, ox, oy, n=1666, res=0.6):
    c = ((np.arange(n) + 0.5) * res - 0.5).astype(np.float32); U, V = np.meshgrid(c + ox, c + oy)
    return np.clip(np.round(cv2.remap(g, U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)), 0, 255).astype(np.uint8)


def certify(site, date):
    print(f"# {site}, {date} as the map, against the other dates\n\n| Window | " + " | ".join(f"Offset to {d}, m (tiles of 16)" for d in india.SITES[site]["dates"] if d != date) + " | Certificate | Bound, m |\n|" + "---|" * (len(india.SITES[site]["dates"]) + 2))
    n = ok_n = over = 0
    for block in india.SITES[site]["blocks"]:
        im, _ = india.block_images(site, block)
        for w, (ox, oy) in zip("abcd", india.windows(100)):
            cells, offs = [], []
            for d in [q for q in india.SITES[site]["dates"] if q != date]:
                if d not in im or date not in im:
                    cells.append("no photo"); continue
                t = [q for q in cm.register(window(im[date], ox, oy), window(im[d], ox, oy)) if q["counted"]]; off = math.hypot(np.median([q["east_m"] for q in t]), np.median([q["north_m"] for q in t])) if t else math.nan
                cells.append(f"{off:.1f} ({len(t)})" + ("" if len(t) >= cm.MIN_TILES else ", not counted")); offs += [off] if len(t) >= cm.MIN_TILES else []
            b = max(cm.FLOOR_M, cm.FACTOR * max(offs) + cm.MARGIN_M) if offs else cm.SPEC_M; n += 1; ok_n += bool(offs); over += bool(offs) and b > 4
            print(f"| {block}{w} | " + " | ".join(cells) + f" | {'certified' if offs else 'refused'} | {b:.1f} |")
    print(f"\n{n} windows: {n - ok_n} refused, {over} certified with a bound over 4 m, {ok_n - over} with 4 m or less.")


def look(site, out):
    date = next(iter(india.SITES[site]["dates"])); T = []
    for block in india.SITES[site]["blocks"]:
        g = cv2.resize(india.block_images(site, block)[0][date], (600, 600), interpolation=cv2.INTER_AREA).astype(np.uint8); cv2.putText(g, block, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, 255, 5); cv2.putText(g, block, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2); T.append(cv2.copyMakeBorder(g, 6, 6, 6, 6, cv2.BORDER_CONSTANT, value=255))
    k = 2 if len(T) <= 4 else 3
    cv2.imwrite(out, np.vstack([np.hstack(T[i:i + k]) for i in range(0, len(T), k)]).astype(np.uint8)); print(date, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["certify", "look"]); ap.add_argument("--site", choices=list(india.SITES), required=True); ap.add_argument("--map"); ap.add_argument("--out"); a = ap.parse_args()
    if india.SITES[a.site]["split"] == "final":
        india.may_open(a.site, json.loads((india.OUT / "FREEZE.json").read_text())["height_m"] if (india.OUT / "FREEZE.json").exists() else 0)
    certify(a.site, a.map) if a.what == "certify" else look(a.site, a.out)
