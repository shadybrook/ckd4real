"""Sentinel-2 green band (10 m, free) over Phayeng, to put the drone map in its place. The owner said yes on 2026-12-28 to one small download for this place only: this program stops before 25 MB, whatever happens.
Rule for the scenes, set before looking: results/india_sets/PHAYENG_STRAIGHT_MARKS.md. Kept in /home/user/india/sentinel_phayeng (refined scenes) and /home/user/india/sentinel_phayeng_2017 (oldest processing, only to measure).
"Contains modified Copernicus Sentinel data 2017, 2018, 2019."
Usage: python fetch_sentinel_phayeng.py list | get"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "sim" / "s0")]
import india_sentinel as I                                                       # noqa: E402

NEW = "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/"; CAP, DAY, MOST, CLOUD = 25e6, dt.date(2017, 2, 19), 6, 20.0
KEEP, OLD_KEEP = Path("/home/user/india/sentinel_phayeng"), Path("/home/user/india/sentinel_phayeng_2017"); TILE, MONTHS = "46/R/EN", [(y, m) for y in (2016, 2017, 2018, 2019) for m in (1, 2, 3, 11, 12)]
E0, N1, SIDE = 581100.0, 2749750.0, 3450.0                                       # the ground of all three drone photos (their outline: masks.npz) and 150 m around it, metres UTM 46N


def listed():
    """(days away, name, cloud, baseline, url of the green band), all scenes of the dry months, text files only."""
    out = []
    for y, m in MONTHS:
        x = I.get(f"{NEW}?list-type=2&delimiter=/&prefix=sentinel-2-c1-l2a/{TILE}/{y}/{m}/").decode()
        for p in re.findall(r"<Prefix>([^<]+T46REN_[^<]+/)</Prefix>", x):
            n = p.split("/")[-2]; j = json.loads(I.get(f"{NEW}{p}{n}.json")); q = j["properties"]; out.append((abs((dt.datetime.strptime(n.split("_")[2][:8], "%Y%m%d").date() - DAY).days), n, float(q["eo:cloud_cover"]), str(q["s2:processing_baseline"]), NEW + p + "B03.tif"))
    return sorted(out)


def need(c):
    a, b = int((E0 - c.x0) / I.PX), int((c.y0 - N1) / I.PX); k = int(SIDE / I.PX); return sorted({(y, x) for y in range(b // c.th, (b + k) // c.th + 1) for x in range(a // c.tw, (a + k) // c.tw + 1)})


def fetch(keep, name, url):
    I.KEEP = keep; c = I.Cog(url); t = need(c); size = sum(c.tag[325][y * -(-c.w // c.tw) + x] for y, x in t)
    if I.fetched[0] + size > CAP:
        print(f"{name}: left out, {size / 1e6:.1f} MB more would pass {CAP / 1e6:.0f} MB"); return False
    for y, x in t:
        c.tile(y, x)
    print(f"{name}: tiles {t} of {c.tw} pixels, {size / 1e6:.1f} MB, together {I.fetched[0] / 1e6:.1f} MB", flush=True); return True


def main(what):
    S = listed(); take = [s for s in S if s[2] < CLOUD and s[3] >= "05.00"][:MOST]
    for s in S:
        print(f"{s[1]}  cloud {s[2]:.1f} %  baseline {s[3]}  {s[0]} days away{'  <- taken' if s in take else ''}")
    old = [u for u in I.scenes("46REN", ["2017-02"]) if re.search(r"_201702(08|18)_", u)]; print("only to measure:", [u.split("/")[-2] for u in old]); print(f"{I.fetched[0] / 1e6:.2f} MB read")
    if what == "list":
        return
    used = [s[1] for s in take if fetch(KEEP, s[1], s[4])]; old = [u.split("/")[-2] for u in old if fetch(OLD_KEEP, u.split("/")[-2], u)]
    (ROOT / "results" / "india_sets" / "sentinel_phayeng.json").write_text(json.dumps(dict(source=NEW, licence="Contains modified Copernicus Sentinel data 2017, 2018, 2019", scenes=used, only_measured=old, old_source=I.BUCKET, bytes=I.fetched[0], sha256={str(p.relative_to(k.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for k in (KEEP, OLD_KEEP) for p in sorted(k.rglob("*")) if p.is_file()}), indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
