"""The Sentinel-2 map check and the straightening on a second place: Phalodi, Thar desert, three satellites within an hour of 2022-07-20, their photos up to 12.7 m apart. Marks: results/india_sets/PHALODI_MARKS.md.
Numbers only; no picture of this area is shown. Straightening moves a square of 1.5 km by one shift. It never fetches (data/fetch_sentinel_phalodi.py does).
With "standing" at the end: the second try's rule for an answer (map_local.standing).
Usage: python map_local_phalodi.py check | fly raw | fly straight | score"""
import json
import math
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

import india_wide as W                                                          # first: thread limits, work folders
import cv2
import numpy as np

import map_local as M
from map_local_judge import ncc

R, H, I, OUT, T = W.R, W.H, M.I, W.india.ROOT / "results" / "map_phalodi", W.T
BLOCKS = [tuple(b) for b in W.C["phalodi"]["blocks"]]; DATES = W.C["phalodi"]["dates"]
PAIRS = [r for r in json.loads((W.OUT / "pairs.json").read_text()) if r["area"] == "phalodi" and r["side"] == 4]


def cogs():
    I.get = M.no_net; I.KEEP = Path("/home/user/india/sentinel_phalodi"); return [I.Cog("cogs/" + d.name) for d in sorted(I.KEEP.iterdir())]


def green(corner, date):
    """Green band of a square, 1 m, north up, and its upper left corner; None if a tile is missing. Tile names give the upper left corner."""
    out = np.zeros((4 * T, 4 * T), np.float32)
    for i in range(4):
        for j in range(4):
            f = W.NAMES["phalodi"].get((corner[0] + T * i, corner[1] - T * j, date))
            if f is None:
                return None
            im = cv2.imread(str(W.STORE / "tiles" / f), cv2.IMREAD_UNCHANGED); hole = (im[..., :3] == 0).any(-1); g = im[..., 1]; out[j * T:(j + 1) * T, i * T:(i + 1) * T] = cv2.inpaint(g.copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) if hole.any() else g
    return out, (corner[0], corner[1])


def surfaces(C):
    """{(square, date): (photo, corner, Sentinel's answers, surface or None)}"""
    out = {}
    for b in BLOCKS:
        for d in DATES:
            g = green(b, d)
            if g:
                r = M.local(*g, C); out[b, d] = (*g, r, M.Surface(r) if len(r) else None)
    return out


def check():
    C = cogs(); F = surfaces(C); print(f"# The map check at Phalodi\n\n{len(C)} Sentinel-2 scenes: {', '.join(d.name.split('_42RYR_')[1][:8] for d in sorted(I.KEEP.iterdir()))}. {len(F)} photos of {4 * T} m, windows of {M.WIN} m every {M.STEP} m.\n\n| Square | Photo | Windows answered | Offset, east / north (length), m | Windows differ by at most | First and second half of the scenes differ by | Verdict |\n|" + "---|" * 7)
    for (b, d), (g, c, r, f) in F.items():
        if f is None:
            print(f"| {BLOCKS.index(b)} | {d[9:]} | 0 of 4 | - | - | - | **no answer: not to be used** |"); continue
        e, n = (float(v) for v in f(0, 0)); h = [M.local(g, c, C[k::2]) for k in (0, 1)]; h = [M.Surface(q)(0, 0) for q in h if len(q)]; far = math.hypot(e, n)
        print(f"| {BLOCKS.index(b)} | {d[9:]} | {len(r)} of 4 | {e:+.1f} / {n:+.1f} ({far:.1f}) | {f.rest.max():.1f} m | " + (f"{math.hypot(h[0][0] - h[1][0], h[0][1] - h[1][1]):.1f} m" if len(h) == 2 else "-") + f" | {'refused' if far > I.REFUSE_M else 'warned' if far > I.WARN_M else 'good'} |")
    n1, before, after, rows = [], [], [], []
    for p in PAIRS:
        b = tuple(p["corner"]); (ga, _, ra, fa), (gb, _, rb, fb) = (F[b, d] for d in p["dates"]); ga, gb = M.grey(ga), M.grey(gb); la, lb = ({(q[0], q[1]): q for q in r} for r in (ra, rb)); sa, sb = (M.straight(g, f) if f else None for g, f in ((ga, fa), (gb, fb)))
        for x, y in M.spots(ga.shape):
            m = (x + M.WIN / 2, y + M.WIN / 2); d = ncc(ga, gb, x, y); t = ncc(sa, sb, x, y) if sa is not None and sb is not None else None
            if d is None:
                rows.append((p, m, None, None, math.nan)); continue
            before.append(math.hypot(*d[:2])); after.append(math.hypot(*t[:2]) if t else math.inf); e = math.hypot(la[m][2] - lb[m][2] - d[0], la[m][3] - lb[m][3] - d[1]) if m in la and m in lb else math.inf; n1.append(e); rows.append((p, m, d, t, e))
    n1, before, after = map(np.array, (n1, before, after)); q = lambda v: f"median {np.median(v):.2f}, 95 % {np.percentile(v, 95, method='higher'):.2f}, largest {v.max():.2f} m"
    print(f"\n| # | Measure | Mark | Result |\n|---|---|---|---|\n| N1 | {len(n1)} windows of {len(PAIRS)} pairs: two Sentinel answers against the direct comparison (no answer counts as missed) | 95 % within 3 m | {100 * (n1 <= 3).mean():.1f} %; {q(n1)} |")
    print(f"| N2 | the same windows, photo against photo after straightening | 95 % within 3 m, none over 4 m | {100 * (after <= 3).mean():.1f} %, {(after > 4).sum()} over 4 m; {q(after)}. Before: {100 * (before <= 3).mean():.1f} %, {(before > 4).sum()} over 4 m; {q(before)} |")
    rng = np.random.default_rng(20261227); keys, off = [k for k, v in F.items() if v[3]], []
    for i in range(108):
        g, c, r, f = F[keys[i % len(keys)]]; z, u = rng.uniform(0, 2 * math.pi), rng.uniform(12, 20); e, n = u * math.sin(z), u * math.cos(z); s = cv2.warpAffine(g, np.float32([[1, 0, e], [0, 1, -n]]), g.shape[::-1], borderMode=cv2.BORDER_REPLICATE); q2 = M.local(s, c, C); w = M.Surface(q2)(0, 0) if len(q2) else (math.inf, math.inf); o = f(0, 0); off.append(math.hypot(w[0] - o[0] - e, w[1] - o[1] - n))
    off = np.array(off); print(f"| N3 | {len(off)} photos moved by 12 to 20 m: the move is found again within 3 m | at least 95 % | {100 * (off <= 3).mean():.1f} %; {q(off)} |")
    if M.RULE == "standing":
        yes, n = 0, 0
        while n < 400:                                                          # the photo's window claims to be 300 to 1500 m away from its place, so any answer is false
            (b, d), (g, c, _, _) = list(F.items())[n % len(F)]; x, y = M.spots(g.shape)[n // len(F) % 4]; a, far = rng.uniform(0, 2 * math.pi), rng.uniform(300, 1500)
            try:
                yes += M.answer(g[y:y + M.WIN, x:x + M.WIN], (c[0] + x + far * math.sin(a), c[1] - y + far * math.cos(a)), C) is not None; n += 1
            except RuntimeError:                                                # outside the pictures that are here: another place
                continue
        print(f"| N4 | {n} windows placed 300 to 1500 m beside their place: answers given, all of them false | at most 0.5 % | {yes} ({100 * yes / n:.2f} %) |")
    print("\n| Square | Photos | Window's middle, m | Direct, east / north | After straightening | Two Sentinel answers off by |\n|" + "---|" * 6)
    for p, m, d, t, e in rows:
        print(f"| {BLOCKS.index(tuple(p['corner']))} | {p['dates'][0][9:15]}, {p['dates'][1][9:15]} | {m[0]:.0f}, {m[1]:.0f} | " + (f"{d[0]:+.1f} / {d[1]:+.1f}" if d else "-") + " | " + (f"{t[0]:+.1f} / {t[1]:+.1f}" if t else "-") + f" | {e:.1f} |")


def fly(kind):
    F = surfaces(cogs()) if kind == "straight" else {}; out = OUT / kind; out.mkdir(parents=True, exist_ok=True)
    for p in PAIRS:
        b = tuple(p["corner"]); i = BLOCKS.index(b); d = p["dates"]; block = f"phalodi{i}r{d[0][9:15]}x{d[1][9:15]}"; f = out / f"{block}.npz"      # the names of india_wide.py, so the same draws as its flights
        if f.exists():
            continue
        im = [W.grey("phalodi", b, x, 3)[0] for x in d]
        if kind == "straight":
            assert all(F[b, x][3] for x in d), "Sentinel gives no answer here"; im = [M.straight(g.astype(np.float32), F[b, x][3]) for g, x in zip(im, d)]
        pic = {"map": im[0], "cam1": im[1]}; W.india.SITES["wide"] = dict(zone=W.C["phalodi"]["zone"], split="dev", blocks={block: (b[0], b[1] - 2 * T)}, dates=dict(map=d[0], cam1=d[1]), pairs=[("map", "cam1")]); W.india.block_images = lambda *_: (pic, {}); J = H.build("wide", block, 100)[0]
        try:
            with Pool(4) as pool:
                Q = pool.map(W.one, [(x, k, "day", bi, None) for x, k, _, bi in J], chunksize=1)
        finally:
            for x in J:
                shutil.rmtree(H.WORK / "sites" / x[0], ignore_errors=True)
        ok = [q for q in Q if isinstance(q[0], dict)]; np.savez_compressed(f, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z in ok for x, v in (("rows", r), ("reason", z))}); f.with_suffix(".json").write_text(json.dumps(dict(dates=d, flown=[w for w, _, _ in ok], not_flown=[q for q in Q if not isinstance(q[0], dict)]), indent=0)); print(f"{kind} {block}: {len(ok)} of {len(J)}", flush=True)


def score():
    print("| Map | Flights | Pictures matched | Matches over 10 m off | Match distance, median | Trusted | under 10 m | Hazardous | Misleading (flights) | Trusted while lost | Error while trusted, median / 95 % / largest |\n|" + "---|" * 11)
    for kind, folder in (("laid on by the direct comparison (this morning)", W.OUT / R.FOLDER("flights")), ("raw", OUT / "raw"), ("straight", OUT / "straight")):
        for one in (False, True):
            for block in ([f"phalodi{BLOCKS.index(tuple(p['corner']))}r{p['dates'][0][9:15]}x{p['dates'][1][9:15]}" for p in PAIRS] if one else [None]):
                Z = [np.load(f) for f in sorted(folder.glob("phalodi?r*.npz")) if block in (None, f.stem)]; rows = [z[k] for z in Z for k in z.files if k.endswith("/rows")]
                if not rows:
                    continue
                m = [R.measure(r) for r in rows]; S = lambda k: sum(q[k] for q in m); c = lambda r, n: r[:, R.COLS.index(n)]; d = np.concatenate([np.hypot(c(r, "v2_est_x") - c(r, "shot_x"), c(r, "v2_est_y") - c(r, "shot_y"))[c(r, "accepted") > 0] for r in rows]); e = np.array([x for q in m for x in q["err"]] or [math.nan])
                print(f"| {kind if not block else '- ' + block[7:]} | {len(m)} | {100 * S('accepted') / S('frames'):.1f} % | {S('wrong')} of {S('accepted'):,} | {np.median(d):.2f} m | {100 * S('trusted') / S('frames'):.1f} % | {100 * S('under10') / S('frames'):.1f} % | {S('hazardous')} | {S('misleading')} ({sum(q['misleading'] > 0 for q in m)}) | {S('trusted_lost')} | {np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m |")


if __name__ == "__main__":
    M.RULE = "standing" if sys.argv[-1] == "standing" else M.RULE
    dict(check=check, fly=lambda: fly(sys.argv[2]), score=score)[sys.argv[1]]()
