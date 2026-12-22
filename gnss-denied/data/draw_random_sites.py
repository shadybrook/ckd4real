"""Draw random sites over the contiguous US, so results do not depend on which terrain somebody picked.

Uniform by area in a box around the lower 48 states, moved to the nearest NAIP tile centre, kept if the fetcher's own
rules find a world image, an older map, elevation and at least one archive year. Nobody looks at the imagery.
The first 200 kept are "wave" (may be flown and used for development), the next 100 are "sealed": never fetched or
flown until the owner opens them for a release. Usage: python draw_random_sites.py   (writes random_sites.json)
"""
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import fetch_sites as fs

SEED, N_WAVE, N_SEALED = 20261222, 200, 100
BOX = (-124.8, -66.9, 24.5, 49.4)


def usable(p):
    lon, lat = p
    for attempt in range(3):
        try:
            items = [i for i in fs.search("naip", lon, lat) if fs.contains(i, lon, lat, 0.012)]
            dem = [i for i in fs.search("3dep-seamless", lon, lat) if i["properties"].get("gsd") == 10 and fs.contains(i, lon, lat, 0.012)]
            break
        except Exception:
            if attempt == 2:
                return None
    g = lambda i: i["properties"].get("gsd") or 9
    y = lambda i: int(i["properties"]["datetime"][:4])
    items.sort(key=lambda i: i["properties"]["datetime"], reverse=True)
    world = next((i for i in items if g(i) <= 0.6), None)
    mp = world and next((i for i in items if y(i) <= y(world) - 2 and g(i) <= 1.0), None)
    rest = mp and [i for i in items if y(i) not in (y(world), y(mp)) and y(i) < y(world) and g(i) <= 1.0]
    return bool(dem and rest)


def main():
    rng, kept, seen, drawn, failed = np.random.default_rng(SEED), [], set(), 0, 0
    a, b = math.sin(math.radians(BOX[2])), math.sin(math.radians(BOX[3]))
    while len(kept) < N_WAVE + N_SEALED:
        pts = [fs.snap_to_quarter_quad(rng.uniform(*BOX[:2]), math.degrees(math.asin(rng.uniform(a, b)))) for _ in range(64)]
        with ThreadPoolExecutor(12) as ex:
            ok = list(ex.map(usable, pts))
        for p, o in zip(pts, ok):
            drawn += 1; failed += o is None
            if o and p not in seen and len(kept) < N_WAVE + N_SEALED:
                seen.add(p); kept.append(p)
        print(f"drawn {drawn}, usable {len(kept)}, search errors {failed}", flush=True)
    out = [dict(name=f"r{i:03d}", lon=p[0], lat=p[1], set="wave" if i < N_WAVE else "sealed") for i, p in enumerate(kept)]
    (Path(__file__).parent / "random_sites.json").write_text(json.dumps(dict(seed=SEED, box=BOX, drawn=drawn, search_errors=failed, sites=out), indent=1))


if __name__ == "__main__":
    main()
