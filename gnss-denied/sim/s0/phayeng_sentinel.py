"""The Phayeng map put in its place by Sentinel-2. Marks: results/india_sets/PHAYENG_STRAIGHT_MARKS.md, written before the download. No new proof: the place is used up. It never fetches.
  check   B1 to B6: each drone photo measured against the refined scenes, moved, and compared with the others
  make    the site phayeng_sentinel: everything as in site phayeng, only the map picture moved and its bound taken from the unchanged map check
Usage: python phayeng_sentinel.py check > ../../results/india_sets/phayeng_sentinel.md | make"""
import json
import math
import shutil
import sys

import cv2
import numpy as np

import phayeng as Y
import india_sentinel as I
import map_local as M
import map_strip as S

FILES = dict(feb07="feb07.tif", mar05="mar05.tif", mar26="mar26.tif"); LIST = json.loads((Y.ROOT / "results" / "india_sets" / "sentinel_phayeng.json").read_text()); RES = 1.0


def cogs():
    I.get = M.no_net; d = [p for n in LIST["scenes"] for p in I.Path("/home/user/india/sentinel_phayeng").iterdir() if n in p.name]; assert len(d) == len(LIST["scenes"]); I.KEEP = d[0].parent; return [I.Cog("cogs/" + p.name) for p in d]


def photo(k):
    """(grey at 1 m, mask, upper left corner, the opened file) of one drone photo, north up."""
    P = Y.Photo(Y.HOME / "files" / FILES[k], 46, 0.5); w, s, e, n = P.box(); w, n = math.floor(w / 10) * 10.0, math.ceil(n / 10) * 10.0; m = int(math.ceil(max(e - w, n - s) / 10) * 10); g, ok = P.on(w, n, RES, m); return g, ok, (w, n), P


def moved(P, east, north):
    """The same photo, every place put where Sentinel-2 says it belongs: what it shows at x lies at x - offset."""
    old = P.on; P.on = lambda e0, n1, res, n: old(e0 + east, n1 + north, res, n); box = P.box(); P.box = lambda: np.array(box) - [east, north, east, north]; return P


def shifts(C, F):
    return {k: {q: S.answer(*S.coarse(g, z, RES), c, C) for q, z in S.parts(ok, RES).items()} for k, (g, ok, c, _) in F.items()}


def check():
    C = cogs(); F = {k: photo(k) for k in FILES}; A = shifts(C, F); say = lambda e, n: f"{e:+.2f} / {n:+.2f} ({math.hypot(e, n):.2f})"
    print(f"# Phayeng against Sentinel-2\n\n{len(C)} refined scenes: {', '.join(LIST['scenes'])}. Four instead of six: the ground lies on the corner of four file tiles, and the limit of 25 MB set before was reached ({LIST['bytes'] / 1e6:.1f} MB). The two scenes of 2017 were not loaded, so their comparison is missing.\nOffsets in metres, east / north (length): where the photo says a thing is, minus where Sentinel-2 says it is.\n")
    print("| Photo | Covered km2 | Offset, whole | Stands out (limit 7) | Second peak (limit 0.6) | Each scene from the median, m | North half | South half | Halves apart | Second way | Ways apart |\n|" + "---|" * 11); b1 = b5 = True
    for k, (g, ok, c, _) in F.items():
        a = A[k]["whole"]
        if a is None:
            t = S.answer(*S.coarse(g, ok, RES), c, C, False); print(f"| {k} | {ok.sum() * 1e-6:.2f} | **no answer** | {t and round(t['out'], 1)} | {t and round(t['second'], 2)} | - | - | - | - | - | - |"); b1 = b5 = False; continue
        e = np.array([q for q in a["each"] if q]); m = np.median(e, 0); d = np.hypot(*(e - m).T); h = [A[k][q] for q in ("north", "south")]; f = S.phase(*S.coarse(g, ok, RES), c, C); far = math.hypot(f[0] - a["east"], f[1] - a["north"]) if f else math.inf; b1 &= len(e) >= 4 and np.median(d) <= 2.5 and d.max() <= 6; b5 &= far <= 5
        print(f"| {k} | {ok.sum() * 1e-6:.2f} | {say(a['east'], a['north'])} | {a['out']:.1f} | {a['second']:.2f} | {', '.join(f'{x:.1f}' for x in d)} | " + " | ".join(say(q["east"], q["north"]) if q else "no answer" for q in h) + f" | {math.hypot(h[0]['east'] - h[1]['east'], h[0]['north'] - h[1]['north']):.1f} | " .replace("nan", "-") + f"{say(*f)} | {far:.1f} |" if all(h) else f"| {k} | half without an answer |")
    if any(v["whole"] is None for v in A.values()):
        print("\nB1 MISSED"); return
    res = {}
    for a, b in (("feb07", "mar05"), ("feb07", "mar26"), ("mar05", "mar26")):
        for word in ("before", "after"):
            P, Q = (photo(k)[3] for k in (a, b)); P, Q = (moved(p, A[k]["whole"]["east"], A[k]["whole"]["north"]) if word == "after" else p for p, k in ((P, a), (Q, b))); u, v = P.box(), Q.box(); w, s, e, n = min(u[0], v[0]), min(u[1], v[1]), max(u[2], v[2]), max(u[3], v[3]); m = int(max(e - w, n - s) / 2) + 1
            res[a, b, word] = Y.map_check(P, Q, P.on(w, n, 2.0, m)[1] & Q.on(w, n, 2.0, m)[1], w, n)
    print("\n| Pair | Before | After moving both | Bound after |\n|---|---|---|---|")
    for a, b in (("feb07", "mar05"), ("feb07", "mar26"), ("mar05", "mar26")):
        t = [f"{say(q['offset_east_m'], q['offset_north_m'])}, {q['counted']} of {q['full_tiles']} tiles" if "offset_m" in q else f"no verdict, {q['counted']} tiles" for q in (res[a, b, "before"], res[a, b, "after"])]; print(f"| {a} - {b} | {t[0]} | {t[1]} | {res[a, b, 'after'].get('bound_m', math.nan):.2f} m |")
    rng = np.random.default_rng(20261228); keys, off = list(F), []
    for i in range(108):
        k = keys[i % 3]; g, ok, c, _ = F[k]; z, u = rng.uniform(0, 2 * math.pi), rng.uniform(12, 20); e, n = u * math.sin(z), u * math.cos(z); T = np.float32([[1, 0, e], [0, 1, -n]]); q = S.answer(*S.coarse(cv2.warpAffine(g, T, g.shape[::-1]), cv2.warpAffine(ok.astype(np.uint8), T, g.shape[::-1], flags=cv2.INTER_NEAREST) > 0, RES), c, C); o = A[k]["whole"]; off.append(math.hypot(q["east"] - o["east"] - e, q["north"] - o["north"] - n) if q else math.inf)
    off = np.array(off); yes = n = skip = 0; out = []
    while n < 400:
        k = keys[(n + skip) % 3]; g, ok, c, _ = F[k]; a, far = rng.uniform(0, 2 * math.pi), rng.uniform(300, 1500)
        try:
            q = S.answer(*S.coarse(g, ok, RES), (c[0] + far * math.sin(a), c[1] + far * math.cos(a)), C, False); yes += bool(q and q["out"] >= S.OUT_SD and q["second"] <= S.SECOND and q["scenes"] >= S.AGREE); out.append(q["out"] if q else 0.0); n += 1
        except RuntimeError:                                                     # outside the pictures that are here: another place
            skip += 1
    b2 = [res["feb07", q, "after"].get("offset_m", math.inf) for q in ("mar05", "mar26")]
    print("\n| # | Mark | Result | |\n|---|---|---|---|"); met = lambda x: "met" if x else "**MISSED**"
    print(f"| B1 | at least 4 scenes, median at most 2.5 m, none over 6 m | table above | {met(b1)} |\n| B2 | both at most 2 m | {b2[0]:.2f} and {b2[1]:.2f} m | {met(max(b2) <= 2)} |\n| B3 | 95 % within 3 m | {100 * (off <= 3).mean():.1f} % of {len(off)}; median {np.median(off):.2f}, largest {off.max():.2f} m | {met((off <= 3).mean() >= .95)} |\n| B4 | at most 0.5 % | {yes} of {n}; stands out by {max(out):.1f} at most | {met(yes <= 2)} |\n| B5 | within 5 m for each photo | table above | {met(b5)} |")
    (Y.HOME / "sentinel_shift.json").write_text(json.dumps(dict({k: [A[k]["whole"]["east"], A[k]["whole"]["north"]] for k in A}, bound=res["feb07", "mar26", "after"].get("bound_m"), check=dict(third_date=res["feb07", "mar26", "after"], true_shift=res["feb07", "mar05", "after"]))))


def make():
    """Only the map picture and the bound differ from site phayeng. The camera photo stays where it is, so the map moves by the difference of the two offsets: the same as moving both."""
    s = json.loads((Y.HOME / "sentinel_shift.json").read_text()); a, b = Y.HOME / "sites" / "phayeng", Y.HOME / "sites" / "phayeng_sentinel"; assert not b.exists(); shutil.copytree(a, b); m = json.loads((a / "manifest.json").read_text()); e, n = (s["feb07"][i] - s["mar05"][i] for i in (0, 1)); nm, (e0, n1) = m["size_px"], m["top_left_utm"]
    def picture(east, north):                                                    # as in phayeng.strip, role "map"
        P = moved(Y.Photo(Y.HOME / "files" / "feb07.tif", 46, Y.MAP_M / 2), east, north); g, ok = P.on(e0, n1, Y.MAP_M, nm); lo, hi = np.percentile(g[ok][::7], [0.5, 99.5]); g = np.round(np.clip((g - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8); gap = (~ok).astype(np.uint8); _, lab, st, _ = cv2.connectedComponentsWithStats(gap); small = np.isin(lab, 1 + np.flatnonzero(st[1:, 4] * Y.MAP_M ** 2 < 100.0)); g[(gap > 0) & ~small] = int(round(float(g[ok].mean()))); return cv2.inpaint(g, small.astype(np.uint8), 3, cv2.INPAINT_NS) if small.any() else g
    old = cv2.imread(str(a / "map.png"), cv2.IMREAD_UNCHANGED)[..., 0]; assert np.array_equal(picture(0.0, 0.0), old), "the map picture cannot be made again as it was"
    g = picture(e, n); cv2.imwrite(str(b / "map.png"), np.dstack([g] * 3 + [np.full(g.shape, 255, np.uint8)])); m["name"] = "phayeng_sentinel"; (b / "manifest.json").write_text(json.dumps(m)); c = json.loads((a / "certificate.json").read_text()); c["map_bias_bound_m"] = max(4.0, s["bound"]); (b / "certificate.json").write_text(json.dumps(c)); (b / "check.json").write_text(json.dumps(s["check"], indent=1)); print(f"map moved by {-e:+.2f} m east, {-n:+.2f} m north; bound {c['map_bias_bound_m']:.2f} m")


if __name__ == "__main__":
    dict(check=check, make=make)[sys.argv[1]]()
