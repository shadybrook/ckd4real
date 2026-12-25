"""Indian ground for development, wide: 13 areas from Satellogic EarthView (1 m, 2022, CC BY 4.0), 4 squares of 1,536 m each, drawn by a fixed seed. Most have ONE date only: see results/india_wide/.
Areas are boxes in latitude and longitude well inside India, away from its disputed borders. Never Phayeng, Porbandar, Visakhapatnam. Heights: Copernicus GLO-30.
Usage: python fetch_india_wide.py list          names, dates and sizes only, no picture
       python fetch_india_wide.py fetch         downloads what list wrote (needs the owner's yes), checks sizes, writes checksums"""
import concurrent.futures as cf
import hashlib
import json
import math
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "px4"))
from geo import lonlat, utm                                                      # noqa: E402

OUT, STORE, SEED, SIDE, T = ROOT / "results" / "india_wide", Path("/home/user/india/wide"), 20261224, 4, 384
S3, DEM = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/", "https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
# name: zone, latitude, longitude, expected difficulty (set 2026-12-24 from general geography, before any picture was seen), what we expect there
AREAS = {
    "rayalaseema": ("44N", (13.90, 14.25), (78.38, 78.50), "easy", "Deccan plateau, scrub, rock, dry fields (Andhra Pradesh)"),
    "bundelkhand": ("44N", (24.90, 25.35), (79.98, 80.05), "easy", "plateau with irregular fields, end of the monsoon"),
    "delhi": ("43N", (28.44, 28.78), (77.04, 77.17), "easy", "dense city"),
    "ludhiana": ("43N", (30.53, 30.94), (75.72, 75.79), "medium", "irrigated plots of one size (Punjab)"),
    "muktsar": ("43N", (30.28, 30.80), (74.48, 74.60), "medium", "irrigated plots of one size (south-west Punjab)"),
    "pilibhit": ("44N", (28.25, 28.70), (79.92, 80.03), "medium", "Terai: rice, sugar cane, forest (Ganga plain)"),
    "kashmir": ("43N", (33.60, 34.05), (74.66, 74.78), "medium", "Kashmir valley: orchards, rice terraces, villages"),
    "phalodi": ("42N", (27.35, 27.70), (71.84, 71.98), "difficult", "Thar desert, rows of solar panels"),
    "mundra": ("42N", (22.57, 22.91), (69.64, 69.77), "difficult", "coast of Kutch: salt pans, mangroves, tidal flats"),
    "rajouri": ("43N", (33.05, 33.45), (74.63, 74.76), "difficult", "outer Himalaya: steep forest and terraces"),
    "kumaon": ("44N", (29.35, 29.75), (79.95, 80.20), "difficult", "terraced hillsides (Uttarakhand)"),
    "kedarnath": ("44N", (30.45, 30.90), (79.00, 79.36), "difficult", "high Himalaya: snow, ice, very steep"),
    "hanle": ("44N", (32.55, 33.00), (78.76, 78.95), "difficult", "Ladakh: cold desert above 4,000 m, winter"),
}


def web(url, method="GET"):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method), timeout=120) as r:
                return r.read() if method == "GET" else int(r.headers["Content-Length"])
        except OSError as e:
            err = e; time.sleep(2 ** k)
    raise err


def listing(prefix, folders):
    out, tok = [], None
    while True:
        x = web(S3 + "?list-type=2&prefix=" + urllib.parse.quote(prefix) + ("&delimiter=/" if folders else "") + ("&continuation-token=" + urllib.parse.quote(tok, safe="") if tok else "")).decode()
        out += re.findall(r"<CommonPrefixes><Prefix>([^<]+)</Prefix>", x) if folders else [(k, int(s)) for k, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", x)]
        m = re.search(r"<NextContinuationToken>([^<]+)<", x)
        if not m:
            return out
        tok = m.group(1).replace("&amp;", "&")


def choose():
    zones = {z: {tuple(map(int, p.split("region=")[1].strip("/").split("_"))) for p in listing(f"data/tif/zone={z}/", True) if "region=" in p} for z in sorted({a[0] for a in AREAS.values()})}
    rng, out, dem = random.Random(SEED), {}, set()
    for name, (z, la, lo, level, text) in AREAS.items():
        zone = int(z[:2]); ins = lambda e, n: (lambda q: la[0] <= q[0] <= la[1] and lo[0] <= q[1] <= lo[1])(lonlat(e, n, zone)); n0, n1 = (utm(q, lo[0], zone)[1] for q in la)
        S = {t for t in zones[z] if n0 - 3000 < t[1] < n1 + 3000}; full = sorted(t for t in S if all((t[0] + T * i, t[1] - T * j) in S for i in range(SIDE) for j in range(SIDE)) and ins(*t) and ins(t[0] + SIDE * T, t[1] - SIDE * T)); found, pick = len(full), []
        while len(pick) < 4 and full:
            t = full.pop(rng.randrange(len(full)))
            if all(max(abs(t[0] - q[0]), abs(t[1] - q[1])) >= SIDE * T for q in pick):
                pick.append(t)
        tiles = [(b, (b[0] + T * i, b[1] - T * j)) for b in pick for i in range(SIDE) for j in range(SIDE)]
        with cf.ThreadPoolExecutor(12) as ex:
            F = [f for x in ex.map(lambda q: listing(f"data/tif/zone={z}/region={q[1][0]}_{q[1][1]}/", False), tiles) for f in x if f[0].endswith("_TOA.tif")]
        for b in pick:
            for dx in (0, SIDE * T):
                for dy in (0, SIDE * T):
                    q = lonlat(b[0] + dx, b[1] - dy, zone); dem.add((math.floor(q[0]), math.floor(q[1])))
        dates = sorted({f[0].split("date=")[1].split("/")[1][:20] for f in F}); out[name] = dict(zone=z, difficulty=level, expected=text, possible_squares=found, blocks=pick, dates=dates, files=F, bytes=sum(f[1] for f in F))
        print(f"{name:12s} {level:9s} {len(pick)} of {found} squares, {len(F):3d} photos, {out[name]['bytes'] / 1e6:6.1f} MB, {dates}, centres {[tuple(round(v, 2) for v in lonlat(b[0] + 768, b[1] - 768, zone)) for b in pick]}", flush=True)
    names = [f"Copernicus_DSM_COG_10_N{a:02d}_00_E{o:03d}_00_DEM" for a, o in sorted(dem)]; heights = [(DEM.format(q), web(DEM.format(q), "HEAD")) for q in names]
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "choice.json").write_text(json.dumps(dict(seed=SEED, made_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), licence="Contains Satellogic EarthView data, CC BY 4.0. Heights: Copernicus GLO-30.", areas=out, heights=heights), indent=1))
    print(f"photos {sum(a['bytes'] for a in out.values()) / 1e6:.0f} MB in {sum(len(a['files']) for a in out.values())} files, heights {sum(h[1] for h in heights) / 1e6:.0f} MB in {len(heights)} files")


def fetch():
    c = json.loads((OUT / "choice.json").read_text()); jobs = [(S3 + k, STORE / "tiles" / k.split("/")[-1], s) for a in c["areas"].values() for k, s in a["files"]] + [(u, STORE / "dem" / u.split("/")[-1], s) for u, s in c["heights"]]

    def one(j):
        u, p, s = j
        if not (p.exists() and p.stat().st_size == s):
            p.parent.mkdir(parents=True, exist_ok=True); b = web(u); assert len(b) == s, (u, len(b), s); p.write_bytes(b)
        return p.name, hashlib.sha256(p.read_bytes()).hexdigest()
    with cf.ThreadPoolExecutor(8) as ex:
        sums = dict(ex.map(one, jobs))
    (OUT / "checksums.json").write_text(json.dumps(sums, indent=0)); print(len(sums), "files in", STORE)


if __name__ == "__main__":
    {"list": choose, "fetch": fetch}[sys.argv[1]]()
