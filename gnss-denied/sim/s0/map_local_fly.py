"""Flights with straightened maps, everything at once (india_real.py, day level, version in use). Marks: results/india_sets/LOCAL_MARKS.md, part 2.
raw: the photos as they are, also the pairs over 4 m apart that india_real.py leaves out. straight: every photo first put where Sentinel-2 says it belongs (map_local.py; one shift for a block of 1.5 km, it has too few windows for a plane).
Runs in a copy of the repository of its own, because the working folders are shared by block name.
Usage: python map_local_fly.py fly raw|straight BLOCK...      python map_local_fly.py score"""
import json
import sys

import cv2
import numpy as np

import india_real as R
import map_local as M

OUT, MAP = R.india.ROOT / "results" / "map_local", "1023"


def fly(kind, blocks):
    M.I.get = M.no_net; C = [M.I.Cog("cogs/" + d.name) for d in sorted(M.I.KEEP.iterdir())]; plain = R.india.block_images

    def straight(site, block):
        im, sums = plain(site, block); s = R.india.SITES[site]
        for d in im:
            g, c = M.I.green(block, s["dates"][d]); f = M.Surface(M.local(g, c, C)); e = f(0, 0); print(f"{block} {d}: moved by {-e[0]:+.2f} / {-e[1]:+.2f} m", flush=True); im[d] = M.straight(im[d].astype(np.float32), f)
        return im, sums
    if kind == "straight":
        R.india.block_images = straight
    R.OUT, R.LIMIT_M = OUT / kind, 99.0; build = R.H.build; R.H.build = lambda *a: (lambda q: ([j for j in q[0] if j[0].split("_")[1] == MAP], q[1]))(build(*a)); R.fly_all("dev", "day", blocks, None, 4)


def score():
    print("| Map | Pair | Flights | Trusted | under 10 m | Hazardous | Misleading | Trusted while lost | Matches over 10 m off | Match distance, median | Error while trusted, median / 95 % / largest |\n|" + "---|" * 11); tot = {}
    for kind, folder in (("raw", OUT / "raw" / "day"), ("raw", R.india.ROOT / "results" / "india_real" / "day"), ("straight", OUT / "straight" / "day")):
        for b in ("VER-3", "VER-7"):
            if not (folder / f"{b}.npz").exists():
                continue
            z = np.load(folder / f"{b}.npz"); P = {}
            for x in z.files:
                if x.endswith("/rows") and x.split("_")[1] == MAP:
                    P.setdefault(x.split("_")[2], []).append(z[x])
            for cam, rows in P.items():
                m = [R.measure(r) for r in rows]; S = lambda k: sum(q[k] for q in m); c = lambda r, n: r[:, R.COLS.index(n)]; d = np.concatenate([np.hypot(c(r, "v2_est_x") - c(r, "shot_x"), c(r, "v2_est_y") - c(r, "shot_y"))[c(r, "accepted") > 0] for r in rows]); e = np.array([x for q in m for x in q["err"]] or [np.nan])
                print(f"| {kind} | {b} {MAP}-{cam} | {len(m)} | {100 * S('trusted') / S('frames'):.1f} % | {100 * S('under10') / S('frames'):.1f} % | {S('hazardous')} | {S('misleading')} | {S('trusted_lost')} | {S('wrong')} of {S('accepted')} | {np.median(d):.2f} m | {np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m |"); t = tot.setdefault(kind, [0, 0]); t[0] += S("trusted"); t[1] += S("frames")
    print("\nTrusted over all pairs:", ", ".join(f"{k} {100 * a / b:.1f} %" for k, (a, b) in tot.items()))


if __name__ == "__main__":
    fly(sys.argv[2], sys.argv[3:]) if sys.argv[1] == "fly" else score()
