"""Sentinel-2 green band (10 m, free) over the four Phalodi squares, for the map check. The owner said yes on 2026-12-25 to about 55 MB: this program stops before that, whatever happens.
Only the COG tiles the squares touch are read, never a whole scene. Kept in /home/user/india/sentinel_phalodi; checksums in results/india_sets/sentinel_phalodi.json.
Rule for the scenes, set before looking: tile 42RYR, 2022-06-01 to 2022-08-31, cloud under 20 % by the maker's own figure, closest to the photos' day (2022-07-20) first, at most 12.
"Contains modified Copernicus Sentinel data 2022."
Usage: python fetch_sentinel_phalodi.py list | get"""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "sim" / "s0")]
import india_sentinel as I                                                       # noqa: E402

I.KEEP = KEEP = Path("/home/user/india/sentinel_phalodi"); CAP, DAY, MOST, CLOUD = 55e6, dt.date(2022, 7, 20), 12, 20.0
SQUARES = json.loads((ROOT / "results" / "india_wide" / "choice.json").read_text())["areas"]["phalodi"]["blocks"]


def spot(cog, e, n):
    """Tiles of the file that a square of 1536 m with its upper left corner at e, n + 384 needs, with what india_sentinel.against reads around it."""
    c, r, k = int((e - cog.x0) / I.PX) - I.SPARE - 1, int((cog.y0 - (n + I.T)) / I.PX) - I.SPARE - 1, I.SIDE // I.PX + 2 * I.SPARE + 3; return {(y, x) for y in (r // cog.th, (r + k) // cog.th) for x in (c // cog.tw, (c + k) // cog.tw)}


def main(what):
    S = []
    for u in I.scenes("42RYR", ["2022-06", "2022-07", "2022-08"]):
        name = u.split("/")[-2]; j = json.loads(I.get(u.rsplit("/", 1)[0] + f"/{name}.json")); S.append((float(j["properties"]["eo:cloud_cover"]), abs((dt.datetime.strptime(name.split("_")[2], "%Y%m%d").date() - DAY).days), name, u))
    for q in sorted(S, key=lambda q: q[1]):
        print(f"{q[2]}  cloud {q[0]:.1f} %  {q[1]} days away")
    take = sorted((q for q in S if q[0] < CLOUD), key=lambda q: (q[1], q[2]))[:MOST]; print(f"{len(S)} scenes, {len(take)} taken: {[q[2] for q in take]}")
    if what == "list":
        print(f"{I.fetched[0] / 1e6:.2f} MB read"); return
    used = []
    for _, _, name, u in take:
        c = I.Cog(u); need = sorted(set().union(*(spot(c, e, n) for e, n in SQUARES))); size = sum(c.tag[325][y * -(-c.w // c.tw) + x] for y, x in need)
        if I.fetched[0] + size > CAP:
            print(f"{name}: left out, {size / 1e6:.1f} MB more would pass {CAP / 1e6:.0f} MB"); break
        for y, x in need:
            c.tile(y, x)
        used.append(name); print(f"{name}: tiles {need}, {size / 1e6:.1f} MB, together {I.fetched[0] / 1e6:.1f} MB", flush=True)
    (ROOT / "results" / "india_sets" / "sentinel_phalodi.json").write_text(json.dumps(dict(source=I.BUCKET, licence="Contains modified Copernicus Sentinel data 2022", scenes=used, bytes=I.fetched[0], sha256={str(p.relative_to(KEEP)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(KEEP.rglob("*")) if p.is_file()}), indent=0)); print(f"{len(used)} scenes, {I.fetched[0] / 1e6:.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1])
