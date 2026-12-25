"""The Indian test set chosen on 2026-12-25 (list and reasons: results/india_sets/). Download approved by the owner on 2026-12-25 for this set only, 1.18 GB.
Two parts with different licences, kept apart on disk and in the results:
  earthview  Satellogic EarthView, 1 m, CC BY 4.0 ("Contains Satellogic EarthView data, CC BY 4.0."): may be quoted.
  fmow       Functional Map of the World, NON-COMMERCIAL, share-alike: only to learn what breaks. Neither pictures nor results go into the iDEX entry, and no version for sale is tuned on it.
The finals (5 blocks, 65 places) are refused until results/india_sets/FREEZE.json is committed. No picture ever goes into the repository.
Usage: python fetch_india_sets.py list|dev|final     list: sizes only"""
import concurrent.futures as cf
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT, STORE, T = ROOT / "results" / "india_sets", Path("/home/user/india"), 384
EV = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/tif/zone={z}/region={e}_{n}/date={d}/{s}_{z}_{e}_{n}_TOA.tif"
FMOW = "https://spacenet-dataset.s3.amazonaws.com/Hosted-Datasets/fmow/fmow-rgb/"
VER, POR, VIS = ("20221023_084508_SN30", "20221101_100318_SN22", "20221124_054933_SN18"), ("20221011_100259_SN22", "20221112_055042_SN18", "20221220_100408_SN22"), ("20221116_052352_SN27", "20221205_085842_SN22", "20221220_044251_SN16")
BLOCKS = {                                                                       # name: split, zone, west, north of the first tile (tiles go east and NORTH from it, as in sim/s0/india.py), scenes, ground
    "VER-5": ("dev", "42N", 641986, 2312607, VER, "town, 85 % built"), "VER-6": ("dev", "42N", 640450, 2316063, VER, "trees and coast"), "VER-7": ("dev", "42N", 644674, 2328351, VER, "rolling fields and scrub"),
    "VER-8": ("dev", "42N", 646594, 2326815, VER, "fields"), "POR-7": ("final", "42N", 560504, 2400921, POR, "fields"), "POR-8": ("final", "42N", 562424, 2392857, POR, "town"),
    "VIS-7": ("final", "44N", 741444, 1975056, VIS, "hills, half trees"), "VIS-8": ("final", "44N", 741828, 1976976, VIS, "lower hills"), "VIS-9": ("final", "44N", 742596, 1971984, VIS, "forest hills"),
    "THAR": ("dev", "42N", 789392, 3058844, ("20220720_053416_SN13",), "shrub desert"), "LUDHIANA": ("dev", "43N", 572838, 3385763, ("20221226_094820_SN22",), "plots of one size"),
    "BUNDELKHAND": ("dev", "44N", 400899, 2788291, ("20220904_050259_SN18",), "fields and scrub"), "TERAI": ("dev", "44N", 398156, 3172727, ("20221129_080903_SN31",), "closed forest"),
    "KUMAON": ("dev", "44N", 409292, 3253751, ("20221129_080903_SN31",), "steep slopes"), "HIMALAYA": ("dev", "44N", 379868, 3399271, ("20221217_055441_SN24",), "snow and rock")}
CORRIDOR = ("42N", 643522, 2312223, 4, 55, VER[:2])                              # zone, west, first tile north, tiles across, tiles north, scenes (map, camera)


def web(url, method="GET"):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method), timeout=120) as r:
                return r.read() if method == "GET" else int(r.headers["Content-Length"])
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                raise
            err = e
        except OSError as e:
            err = e
        time.sleep(2 ** k)
    raise err


def ev(z, e, n, s):
    u = EV.format(z=z, e=e, n=n, s=s, d=f"{s[:4]}-{s[4:6]}-{s[6:8]}"); return u, STORE / "tiles" / "sets" / u.split("/")[-1]


def fmow(p):
    n = p["name"]
    if "/" in n:
        part, num = n.split("/"); d = f"{part}/{num}/{num}"
    else:
        part, num = ("val", n[2:]) if n.startswith("v:") else ("train", n); d = f"{part}/{re.sub(r'_[0-9]+$', '', num)}/{num}/{num}"
    return [(FMOW + f"{d}_{k}_rgb.{x}", STORE / "fmow" / f"{d}_{k}_rgb.{x}".replace("/", "__")) for k in (p["older"], p["newer"]) for x in ("jpg", "json")]


def jobs(split):
    P = json.loads((OUT / "places.json").read_text()); J = {}
    for z, e, n, S in [(z, e + T * i, n + T * j, S) for s, z, e, n, S, _ in BLOCKS.values() if s == split for i in range(4) for j in range(4)] + ([(CORRIDOR[0], CORRIDOR[1] + T * i, CORRIDOR[2] + T * j, CORRIDOR[5]) for i in range(CORRIDOR[3]) for j in range(CORRIDOR[4])] if split == "dev" else []):
        J.update(dict(ev(z, e, n, s) for s in S))
    for p in P["practice" if split == "dev" else "final"]:
        J.update(dict(fmow(p)))
    return J


def sizes(J):
    def one(u):
        try:
            return u, web(u, "HEAD")
        except urllib.error.HTTPError as e:
            return u, -e.code
    with cf.ThreadPoolExecutor(16) as ex:
        return dict(ex.map(one, J))


def fetch(split):
    if split == "final":
        f = "results/india_sets/FREEZE.json"; assert (ROOT / f).exists() and not subprocess.run(["git", "status", "--porcelain", "--", f], cwd=ROOT, capture_output=True, text=True).stdout, "finals stay closed until the version to score is frozen and committed"
    J = jobs(split); S = sizes(J); bad = [u for u, s in S.items() if s <= 0]; print(len(J), "files,", round(sum(s for s in S.values() if s > 0) / 1e6), "MB, missing:", bad)

    def one(q):
        u, p = q
        if S[u] > 0 and not (p.exists() and p.stat().st_size == S[u]):
            p.parent.mkdir(parents=True, exist_ok=True); b = web(u); assert len(b) == S[u], (u, len(b), S[u]); p.write_bytes(b)
        return p.name, hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
    with cf.ThreadPoolExecutor(8) as ex:
        C = dict(ex.map(one, J.items()))
    (OUT / f"checksums_{split}.json").write_text(json.dumps(C, indent=0, sort_keys=True) + "\n"); print(sum(v is not None for v in C.values()), "files stored")


if __name__ == "__main__":
    if sys.argv[1] == "list":
        for split in ("dev", "final"):
            J = jobs(split); S = sizes(J); part = lambda k: [s for u, s in S.items() if (k in u) and s > 0]
            print(split, len(J), "files; EarthView", len(part("satellogic")), f"{sum(part('satellogic')) / 1e6:.1f} MB; fMoW", len(part("fmow")), f"{sum(part('fmow')) / 1e6:.1f} MB; not there:", [(u, s) for u, s in S.items() if s <= 0][:6])
    else:
        fetch(sys.argv[1])
