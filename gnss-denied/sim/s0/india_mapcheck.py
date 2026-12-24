"""The map check as a required step, tested on Veraval with its map moved on purpose. Marks: results/mapcheck/PASS_MARKS.md.

The map photo of a flight's window is moved by a known vector and compared with the site's other dates by the US procedure (certify_maps.register and its constants);
the date the camera flies is never used. The stored flights are replayed with every match moved by the same vector.
Usage: python india_mapcheck.py [--workers 4] > ../../results/mapcheck/veraval_moved.md"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import india                                                                     # first: sets the paths
import certify_maps as cm
import evaluate_gauntlet as eg
import nav_system
from india_maps import window

SITE, FLY_M, CHECK_M, FIXED = "veraval", (5, 8, 11, 15), (20, 30, 60, 120), dict(status="certified", map_bias_bound_m=4.0)
DIRS = [(math.sin(a), math.cos(a)) for a in np.arange(8) * math.pi / 4]                          # east, north; from north, clockwise
MOVES = [(0, 0.0, 0.0)] + [(m, m * e, m * n) for m in FLY_M + CHECK_M for e, n in DIRS]


def check(map_img, others):
    """map_info for one map window (grey, 0.6 m) from photos of other dates. No photo that can be compared: refused."""
    offs = []
    for o in others:
        t = [q for q in cm.register(map_img, o) if q["counted"]]
        if len(t) >= cm.MIN_TILES:
            offs.append(math.hypot(np.median([q["east_m"] for q in t]), np.median([q["north_m"] for q in t])))
    return dict(status="certified", map_bias_bound_m=max(cm.FLOOR_M, cm.FACTOR * max(offs) + cm.MARGIN_M)) if offs else dict(status="refused", map_bias_bound_m=cm.SPEC_M)


def checks(block):
    """{(block, map, camera, window, move index): map_info} for every move; a moved map shows the ground at p at p + move."""
    im, _ = india.block_images(SITE, block); out = {}
    for w, (ox, oy) in zip("abcd", india.windows(100)):
        for mp, cam in india.SITES[SITE]["pairs"]:
            others = [window(im[d], ox, oy) for d in im if d not in (mp, cam)]
            for i, (_, e, n) in enumerate(MOVES):
                out[block, mp, cam, w, i] = check(window(im[mp], ox - e, oy + n), others)          # rows run north to south
    return out


def replay(a):
    name, rows, infos = a; out = {}
    for i, info in infos.items():
        _, e, n = MOVES[i]; r = [dict(q, v2_est_x=q["v2_est_x"] + e, v2_est_y=q["v2_est_y"] + n) if q["v2_est_x"] is not None else q for q in rows]
        for how, m in (("check", info), ("fixed", FIXED)):
            eg.map_info = lambda site: m; s = eg.score_loop(nav_system, r, name); out[i, how] = (s["available"], s["hmi"], s["mi"], len(r))
    eg.map_info = lambda site: None; out["none"] = eg.score_loop(nav_system, rows, name)["available"]
    return name, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args(); F = list(india.flights(SITE, 100))
    with Pool(a.workers) as pool:
        C = {k: v for d in pool.map(checks, india.SITES[SITE]["blocks"], chunksize=1) for k, v in d.items()}
        key = lambda name: (*name.split("_")[:3], name[-1]); fly = [i for i, m in enumerate(MOVES) if m[0] in (0,) + FLY_M]
        R = pool.map(replay, [(n, r, {i: C[(*key(n), i)] for i in fly}) for n, _, r in F], chunksize=1)
    assert len(R) == 48
    S = lambda idx, how, blocks=None: [sum(o[i, how][q] for n, o in R for i in idx if not blocks or n.split("_")[0] in blocks) for q in range(4)]
    print(f"# Veraval, map moved on purpose, {nav_system.NAME}\n\n48 flights, 8 directions per distance.\n\n| Map moved by | Check: refused | Check: bound, m (median, range of those certified) | Available with the check | Hazardous / misleading with the check | Available, fixed 4 m | Hazardous / misleading, fixed 4 m |\n|---|---|---|---|---|---|---|")
    for m in (0,) + FLY_M:
        idx = [i for i in fly if MOVES[i][0] == m]; q = [C[(*key(n), i)] for n, _ in R for i in idx]; b = [nav_system.map_bound(c) for c in q if c["status"] == "certified"]; c, f = S(idx, "check"), S(idx, "fixed")
        print(f"| {m} m | {sum(x['status'] != 'certified' for x in q)} of {len(q)} | " + (f"{np.median(b):.1f} ({min(b):.1f} to {max(b):.1f})" if b else "-") + f" | {100 * c[0] / c[3]:.1f} % | {c[1]} / {c[2]} | {100 * f[0] / f[3]:.1f} % | {f[1]} / {f[2]} |")
    print("\nMisleading or hazardous with the check, by flight and move:"); bad = [(n, MOVES[i], C[(*key(n), i)]["map_bias_bound_m"], o[i, "check"][1:3]) for n, o in R for i in fly if any(o[i, "check"][1:3])]
    print("\n".join(f"- {n}: moved {m[0]} m ({m[1]:+.1f} east, {m[2]:+.1f} north), bound {b:.1f} m: {h} hazardous, {x} misleading" for n, m, b, (h, x) in bad) or "none")
    print("\n| Map as it is | Available with the check | Fixed 4 m | Kept |\n|---|---|---|---|")
    for t, bl in [(b, [b]) for b in india.SITES[SITE]["blocks"]] + [("VER-1, 2, 4", ["VER-1", "VER-2", "VER-4"]), ("all four", None)]:
        c, f = S([0], "check", bl), S([0], "fixed", bl); print(f"| {t} | {100 * c[0] / c[3]:.1f} % | {100 * f[0] / f[3]:.1f} % | {100 * c[0] / max(f[0], 1):.0f} % |")
    print(f"\nNo check at all: {sum(o['none'] for _, o in R)} available moments. No other photo: check says {check(np.zeros((1666, 1666), np.uint8), [])['status']}.")
    big = [(k, v) for k, v in C.items() if MOVES[k[4]][0] in CHECK_M]; low = [(k, v) for k, v in big if v["status"] == "certified" and v["map_bias_bound_m"] < 15]
    print(f"\nMoves of {', '.join(map(str, CHECK_M))} m, check only: {len(big)} cases, {sum(v['status'] != 'certified' for _, v in big)} refused, {len(low)} certified with a bound under 15 m." + "".join(f"\n- {k[:4]}, {MOVES[k[4]]}: {v['map_bias_bound_m']:.1f} m" for k, v in low[:20]))


if __name__ == "__main__":
    main()
