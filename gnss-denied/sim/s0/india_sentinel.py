"""Is the map photo in the right place? A second check against Sentinel-2 (10 m, free), without a second photo by the same maker. Marks: results/india_sets/PASS_MARKS.md, part 1.

The recipe (green band averaged to 10 m, slow brightness taken off, normalised correlation, median over the scenes of the months around) comes from the document of 2026-12-25; the code is our own.
Offsets are "where the photo says a thing is, minus where Sentinel-2 says it is", metres east and north.
"Contains modified Copernicus Sentinel data 2022." Pictures: Satellogic EarthView, CC BY 4.0.
Usage: python india_sentinel.py scenes 42QXJ 2022-10 2022-11      python india_sentinel.py test > ../../results/india_sets/sentinel.md"""
import argparse
import concurrent.futures as cf
import json
import math
import re
import struct
import sys
import urllib.request
import zlib
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "data")]
import fetch_india_sets as sets                                                  # noqa: E402

BUCKET, KEEP = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/", Path("/home/user/india/sentinel")
T, SIDE, PX, SPARE, BLUR, PEAK = 384, 1536, 10, 10, 4.0, 0.45                    # tile and block in metres (1 m pixels); Sentinel pixel; 100 m to spare; both in Sentinel pixels
REFUSE_M, WARN_M = 8.0, 5.0
OLD = {"VER-1": (642370, 2319135), "VER-2": (645442, 2322207), "VER-3": (645442, 2331423), "VER-4": (643906, 2322207)}
fetched = [0]


def get(url, a=None, b=None):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={} if a is None else {"Range": f"bytes={a}-{b}"}), timeout=120) as r:
                x = r.read(); fetched[0] += len(x); return x
        except OSError as e:
            err = e
    raise err


class Cog:
    """Just enough of a tiled TIFF: one band, 16 bit, deflate with differencing. Reads the tiles a window needs and keeps them."""

    def __init__(self, url):
        self.url, self.dir = url, KEEP / re.sub(r"\W+", "_", url.split("cogs/")[-1]); h = self.dir / "head"
        if not h.exists():
            self.dir.mkdir(parents=True, exist_ok=True); h.write_bytes(get(url, 0, 65535))
        b = h.read_bytes(); assert b[:4] == b"II*\0", b[:4]; at = struct.unpack("<I", b[4:8])[0]; self.tag = {}
        for i in range(struct.unpack("<H", b[at:at + 2])[0]):
            t, ty, n, v = struct.unpack("<HHI4s", b[at + 2 + 12 * i:at + 14 + 12 * i]); f, s = {3: ("H", 2), 4: ("I", 4), 12: ("d", 8), 2: ("s", 1)}.get(ty, ("", 0))
            if f and f != "s":
                o = struct.unpack("<I", v)[0]; q = v[:n * s] if n * s <= 4 else b[o:o + n * s]; assert len(q) == n * s, "header longer than read"; self.tag[t] = struct.unpack(f"<{n}{f}", q)
        g = self.tag; self.w, self.h, self.tw, self.th = (g[k][0] for k in (256, 257, 322, 323)); assert g[258] == (16,) and g[259] == (8,) and g.get(317, (1,)) == (2,), (g[258], g[259], g.get(317))
        assert g[33550][0] == PX; self.x0, self.y0 = g[33922][3], g[33922][4]

    def tile(self, r, c):
        k = r * math.ceil(self.w / self.tw) + c; p = self.dir / f"t{k}"
        if not p.exists():
            n = self.tag[325][k]; p.write_bytes(get(self.url, self.tag[324][k], self.tag[324][k] + n - 1) if n else b"")
        z = p.read_bytes(); return np.cumsum(np.frombuffer(zlib.decompress(z), "<u2").reshape(self.th, self.tw), 1, dtype=np.uint16) if z else np.zeros((self.th, self.tw), np.uint16)

    def window(self, col, row, n):
        out = np.zeros((n, n), np.uint16)
        for r in range(row // self.th, (row + n - 1) // self.th + 1):
            for c in range(col // self.tw, (col + n - 1) // self.tw + 1):
                a, b = max(row, r * self.th), min(row + n, (r + 1) * self.th); d, e = max(col, c * self.tw), min(col + n, (c + 1) * self.tw); out[a - row:b - row, d - col:e - col] = self.tile(r, c)[a - r * self.th:b - r * self.th, d - c * self.tw:e - c * self.tw]
        return out


def scenes(tile, months):
    z, band, sq = tile[:2], tile[2], tile[3:]; out = []
    for m in months:
        y, mo = m.split("-"); x = get(f"{BUCKET}?list-type=2&delimiter=/&prefix=sentinel-s2-l2a-cogs/{int(z)}/{band}/{sq}/{y}/{int(mo)}/").decode(); out += [BUCKET + p + "B03.tif" for p in re.findall(r"<Prefix>([^<]+/S2[^<]+/)</Prefix>", x)]
    return out


def green(name, scene, corner=None, zone="42N"):
    """Green band of a block, 1 m, north up, and its upper left corner (east, north)."""
    e, n = corner or (OLD[name] if name in OLD else sets.BLOCKS[name][2:4]); out = np.zeros((SIDE, SIDE), np.float32)
    for j in range(4):
        for i in range(4):
            q = Path(f"/home/user/india/tiles/veraval/{scene[4:8]}_{e + T * j}_{n + T * i}.tif"); q = q if name in OLD else sets.ev(zone, e + T * j, n + T * i, scene)[1]
            im = cv2.imread(str(q), cv2.IMREAD_UNCHANGED); assert im is not None, q; out[(3 - i) * T:(4 - i) * T, j * T:(j + 1) * T] = im[..., 1]
    return out, (e, n + 3 * T)


def flat(a):
    a = a.astype(np.float32); return a - cv2.GaussianBlur(a, (0, 0), BLUR)


def against(photo, corner, cog):
    """One scene: (east, north, peak). photo: 1 m pixels, its upper left corner at corner by its own account."""
    n = min(photo.shape) // PX; p = cv2.resize(photo[:n * PX, :n * PX], (n, n), interpolation=cv2.INTER_AREA); u, v = (corner[0] - cog.x0) / PX, (cog.y0 - corner[1]) / PX; c, r = math.floor(u) - SPARE, math.floor(v) - SPARE; w = cog.window(c, r, n + 2 * SPARE + 1)
    if (w == 0).mean() > 0.01:
        return 0.0, 0.0, 0.0
    m = cv2.matchTemplate(flat(w), flat(p), cv2.TM_CCOEFF_NORMED); y, x = np.unravel_index(int(np.argmax(m)), m.shape)
    if not (0 < y < m.shape[0] - 1 and 0 < x < m.shape[1] - 1):
        return 0.0, 0.0, 0.0
    sub = lambda a, b, d: 0.5 * (a - d) / (a - 2 * b + d); x2, y2 = x + sub(m[y, x - 1], m[y, x], m[y, x + 1]), y + sub(m[y - 1, x], m[y, x], m[y + 1, x])
    return (u - c - x2) * PX, -(v - r - y2) * PX, float(m[y, x])


def offset(photo, corner, cogs):
    """Median over the scenes with a clear peak, at least 2: dict(east, north, scenes, spread) or None."""
    q = [a for a in (against(photo, corner, c) for c in cogs) if a[2] >= PEAK]
    if len(q) < 2:
        return None
    e, n = (np.array([a[i] for a in q]) for i in (0, 1)); return dict(east=float(np.median(e)), north=float(np.median(n)), scenes=len(q), spread=float(np.median(np.hypot(e - np.median(e), n - np.median(n)))), peak=float(np.median([a[2] for a in q])))


def cogs_for(tile, months):
    with cf.ThreadPoolExecutor(6) as ex:
        return list(ex.map(Cog, scenes(tile, months)))


def direct(a, b):
    """Photo a against photo b by the US procedure (certify_maps.register at 0.6 m, four windows): offset of a's places minus b's, metres east and north, or None."""
    import certify_maps as cm
    from india_maps import window
    p = [np.clip(g / np.percentile(g, 99.5) * 255, 0, 255) for g in (a, b)]; k = [q for ox in (0, 536) for oy in (0, 536) for q in cm.register(window(p[0], ox, oy), window(p[1], ox, oy)) if q["counted"]]
    return (SIGN * float(np.median([q["east_m"] for q in k])), SIGN * float(np.median([q["north_m"] for q in k])), len(k)) if len(k) >= 2 * cm.MIN_TILES else None


SIGN = 1                                                                         # checked by sign_check()


def sign_check():
    """A photo whose content is moved 6 m east and 3 m north on purpose must come out as (+6, +3) in both ways of measuring."""
    g, c = green("VER-1", sets.VER[0]); m = cv2.warpAffine(g, np.float32([[1, 0, 6], [0, 1, -3]]), (SIDE, SIDE), borderMode=cv2.BORDER_REPLICATE); C = cogs_for("42QXJ", ["2022-10"]); a, b = offset(g, c, C), offset(m, c, C)
    return direct(m, g), (b["east"] - a["east"], b["north"] - a["north"])


def test():
    """S1 to S4 on Veraval, blocks VER-1 to VER-8."""
    C = cogs_for("42QXJ", ["2022-10", "2022-11"]); rng = np.random.default_rng(20261225); names = list(OLD) + ["VER-5", "VER-6", "VER-7", "VER-8"]; A, G, one, caught, rows, n = {}, {}, [], [], [], 1490
    for b in names:
        for s in sets.VER:
            g, c = green(b, s); G[b, s] = g; A[b, s] = offset(g, c, C)
        s = sets.VER[0]; g = G[b, s]; cut = lambda x, y: offset(g[23 + y:23 + y + n, 23 + x:23 + x + n], (c[0] + 23, c[1] - 23), C); base = cut(0, 0)
        for _ in range(40):                                                      # what lies at (x, y) is said to lie at (0, 0): the photo is off by (-x, +y)
            t = rng.uniform(0, 2 * math.pi); d = rng.uniform(0, 20); x, y = round(d * math.cos(t)), round(d * math.sin(t)); q = cut(x, y); one.append((b, x, y, math.hypot(q["east"] - base["east"] + x, q["north"] - base["north"] - y) if q and base else math.inf))
            d = rng.uniform(12, 20); x, y = round(d * math.cos(t)), round(d * math.sin(t)); q = cut(x, y); caught.append((b, x, y, q is None or math.hypot(q["east"], q["north"]) > REFUSE_M))
        for i, s in enumerate(sets.VER):
            for t in sets.VER[i + 1:]:
                k, p, q = direct(G[b, s], G[b, t]), A[b, s], A[b, t]; rows.append((b, s, t, k, math.hypot(p["east"] - q["east"] - k[0], p["north"] - q["north"] - k[1]) if k and p and q else math.inf))
    e1, e2, r = np.array([o[3] for o in one]), np.array([q[4] for q in rows]), np.array([o[3] for o in caught]); f = lambda q: "no answer" if q is None else f"{q['east']:+.1f} / {q['north']:+.1f} ({math.hypot(q['east'], q['north']):.1f})"
    print(f"# Sentinel-2 as a map check, Veraval\n\n{len(C)} scenes, October and November 2022. Offsets in metres: where the photo says a thing is, minus where Sentinel-2 says it is, east / north (length).\n")
    print(f"| # | Measure | Mark | Result |\n|---|---|---|---|\n| S1 | {len(e1)} shifts put in, difference | 95 % within 2 m | {100 * (e1 <= 2).mean():.1f} % within 2 m; median {np.median(e1):.2f} m, 95 % {np.percentile(e1, 95):.2f} m, largest {e1.max():.2f} m |")
    print(f"| S2 | {len(e2)} pairs of dates, two Sentinel answers against the direct comparison | 95 % within 3 m | {100 * (e2 <= 3).mean():.1f} % within 3 m; median {np.median(e2):.2f} m, largest {e2.max():.2f} m |\n| S3 | {len(r)} maps moved by 12 to 20 m on top of their own error, refused over {REFUSE_M:g} m | at least 95 % | {100 * r.mean():.1f} % |")
    L = [math.hypot(q["east"], q["north"]) if q else math.inf for q in A.values()]; print(f"| S4 | The {len(L)} photos as they are | reported | {sum(x > REFUSE_M for x in L)} refused, {sum(WARN_M < x <= REFUSE_M for x in L)} more warned (over {WARN_M:g} m) |\n\n| Block | " + " | ".join(s[:8] for s in sets.VER) + " | Scenes used |\n|---|---|---|---|---|")
    for b in names:
        print(f"| {b} | " + " | ".join(f(A[b, s]) for s in sets.VER) + f" | {', '.join(str(A[b, s]['scenes']) if A[b, s] else '0' for s in sets.VER)} |")
    print("\n| Block | Dates | Direct comparison | Two Sentinel answers differ from it by |\n|---|---|---|---|\n" + "\n".join(f"| {b} | {s[4:8]} - {t[4:8]} | " + (f"{k[0]:+.1f} / {k[1]:+.1f} ({k[2]} tiles)" if k else "too few tiles") + f" | {e:.1f} m |" for b, s, t, k, e in rows)); bad = sorted({o[0] for o in caught if not o[3]}); print(f"\nNot refused in S3: {sum(not o[3] for o in caught)}, at blocks {bad}. Fetched from Sentinel-2 in this run: {fetched[0] / 1e6:.0f} MB.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("scenes", "test")); ap.add_argument("rest", nargs="*"); a = ap.parse_args()
    if a.what == "scenes":
        for u in scenes(a.rest[0], a.rest[1:]):
            print(u)
    elif a.what == "test":
        import india                                                             # noqa: F401  sets the paths
        d, q = sign_check(); assert abs(d[0] - 6) < 0.5 and abs(d[1] - 3) < 0.5 and math.hypot(q[0] - 6, q[1] - 3) < 1, (d, q); test()
