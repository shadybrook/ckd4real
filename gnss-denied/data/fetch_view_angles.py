"""Viewing angle of every EarthView photo we hold (one tile per block and date): degrees off the vertical and the direction, from the dataset's own metadata. A few kB each; finals are left out.
Usage: python data/fetch_view_angles.py    -> results/india_sets/view_angles.json"""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/json/zone={z}/region={e}_{n}/date={d}/{s}_{z}_{e}_{n}_metadata.json"


def one(a):
    block, z, e, n, s = a
    with urllib.request.urlopen(B.format(z=z, e=e, n=n, s=s, d=f"{s[:4]}-{s[4:6]}-{s[6:8]}"), timeout=60) as r:
        p = json.loads(r.read())["properties"]
    return dict(block=block, scene=s, off_nadir=p["view:off_nadir"], azimuth=p["view:azimuth"], sun_elevation=p["view:sun_elevation"], sun_azimuth=p["view:sun_azimuth"], level=p["satl:product_name"])


if __name__ == "__main__":
    import sys
    sys.path[:0] = [str(ROOT / "sim/s0"), str(ROOT / "data")]
    import fetch_india_sets as sets
    import india
    J = [(b, s["zone"], e, n, d) for s in india.SITES.values() for b, (e, n) in s["blocks"].items() for d in s["dates"].values()] + [(b, z, e, n, d) for b, (split, z, e, n, D, _) in sets.BLOCKS.items() if split == "dev" for d in D]
    with ThreadPoolExecutor(8) as ex:
        R = list(ex.map(one, J))
    (ROOT / "results/india_sets/view_angles.json").write_text(json.dumps(R, indent=1)); print(len(R), "photos")
