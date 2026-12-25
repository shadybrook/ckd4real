"""How much old maps and Indian ground take from the front end: patches of one photo looked for in another photo of the same place. Marks: results/india_sets/PASS_MARKS.md, part 2.

Photos: Functional Map of the World, NON-COMMERCIAL, share-alike. Results are for learning what breaks; they stay out of the iDEX entry, and nothing for sale is tuned on them.
Patch test as in the document of 2026-12-25 (own code around our own matchers): grey, 0.6 m a pixel, patch 80 m, search 60 m to each side, the shift of the whole scene (up to 40 m) taken out first.
"agree" is the second way into our front end (both matchers within AGREE_M, margins together above MARGIN_SUM), here WITHOUT its third condition, stable ground in archive photos: there are none here. So its error rate below is an upper limit.
Since 2026-12-25 also with the rule of results/second_door/PASS_MARKS.md: "agree" only where the map does not look like itself elsewhere (repeats.py).
Usage: python india_places.py practice|final --save FILE [--workers 4]      python india_places.py practice --load FILE --rule [--save FILE]"""
import argparse
import gzip
import json
import math
from multiprocessing import Pool

import cv2
import numpy as np

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path[:0] = [str(ROOT / "data")]
import fetch_india_sets as sets                                                  # noqa: E402
from frontend import AGREE_M, MARGIN_SUM, V2                                     # noqa: E402
from matcher_struct import edge_channels, match_struct                           # noqa: E402
from matcher_v2 import match_v2                                                  # noqa: E402

R, N, SEARCH, STEP, GREY = 0.6, 134, 334, 67, 4.0


def photo(path):
    """Grey picture, size of its ground box in metres, date."""
    im = cv2.imread(str(path), cv2.IMREAD_COLOR); assert im is not None, path; j = json.loads(path.with_suffix(".json").read_text()); g = float(j["gsd"]); return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (im.shape[1] * g, im.shape[0] * g), g, j["timestamp"][:10]


def pair(p):
    f = [q for _, q in sets.fmow(p) if q.suffix == ".jpg"]; (a, sa, ga, da), (b, sb, gb, db) = photo(f[0]), photo(f[1]); w, h = (round((sa[i] + sb[i]) / 2 / R) for i in (0, 1)); out = []
    for im, g in ((a, ga), (b, gb)):
        im = cv2.GaussianBlur(im, (0, 0), 0.45 * R / g) if g < 0.55 else im; out.append(cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA if g < R else cv2.INTER_LINEAR))
    return out[0], out[1], da, db


def whole_shift(a, b, most=40.0, r=2.4):
    """b's content against a's, metres right and down, from the pictures as wholes."""
    k = r / R; f = lambda g: (lambda s: s - cv2.GaussianBlur(s, (0, 0), 8))(cv2.resize(g, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)); a, b = f(a), f(b); m = round(most / r); h, w = a.shape
    if min(h, w) <= 2 * m + 20:
        return 0.0, 0.0
    q = cv2.matchTemplate(b, a[m:h - m, m:w - m], cv2.TM_CCOEFF_NORMED); y, x = np.unravel_index(int(np.argmax(q)), q.shape); return (x - m) * r, (y - m) * r


def look(A, E, B, x, y, x0, y0):
    """Patch of B at (x, y), looked for in the window of A that starts at (x0, y0): shift found by each matcher (metres, right and down) and what the gates need."""
    q, S = B[y:y + N, x:x + N], A[y0:y0 + SEARCH, x0:x0 + SEARCH]; at = lambda m: ((m["center_x"] - N / 2 + x0 - x) * R, (m["center_y"] - N / 2 + y0 - y) * R)
    v = match_v2(q, S, R); s = match_struct(np.clip(np.round(q), 0, 255).astype(np.uint8), E[y0:y0 + SEARCH, x0:x0 + SEARCH], R); return [x, y, *at(v), v["ncc_best"], v["ncc_margin"], v["raw_std"], *at(s), s["margin"]]


def patches(A, B, step, rng):
    H, W = A.shape; E = edge_channels(A, R); out = []
    for y in range(0, H - N + 1, step):
        for x in range(0, W - N + 1, step):
            ox, oy = rng.integers(20, 181, 2); out.append(look(A, E, B, x, y, min(max(x - ox, 0), W - SEARCH), min(max(y - oy, 0), H - SEARCH)))
    return np.round(np.array(out, float), 4).tolist()


def level(A, B):
    """B with the shift of the whole scene taken out."""
    sx, sy = whole_shift(A, B); return cv2.warpAffine(B, np.float32([[1, 0, -sx / R], [0, 1, -sy / R]]), (B.shape[1], B.shape[0]), borderMode=cv2.BORDER_REPLICATE), (sx, sy)


def work(a):
    p, seed = a; A, B, da, db = pair(p); B, shift = level(A, B); rng = np.random.default_rng([20261225, seed]); H, W = A.shape
    return dict(p, dates=(da, db), size=(W, H), shift=shift, patches=patches(A, B, STEP, rng) if min(H, W) >= SEARCH else [])


def judge(r):
    """accepted by the first matcher, by "agree" only, truth, distances from it."""
    q = np.array(r["patches"]).reshape(-1, 10); ok = (q[:, 4] >= V2.ncc_best_min) & (q[:, 5] >= V2.ncc_margin_min) & (q[:, 6] >= GREY); ag = ~ok & (q[:, 6] >= GREY) & (np.hypot(q[:, 2] - q[:, 7], q[:, 3] - q[:, 8]) <= AGREE_M) & (q[:, 5] + q[:, 9] > MARGIN_SUM)
    t = np.median(q[ok, 2:4], 0) if ok.sum() >= 5 else np.median(q[np.argsort(-q[:, 5])[:8], 2:4], 0); d = np.hypot(*(q[:, 2:4] - t).T); share = ok.mean(); return dict(ok=ok, ag=ag, d=d, share=share, grade="easy" if share >= 0.6 else "medium" if share >= 0.25 else "difficult")


def likeness(r):
    """For every patch that comes in only through "agree": how much its place in the older photo looks like another place of the same photo."""
    import repeats
    q = np.array(r["patches"]).reshape(-1, 10); i = np.flatnonzero(judge(r)["ag"]) if len(q) else []; out = {}
    if len(i):
        A = pair(r)[0]; m = repeats.Map(A, R); H, W = A.shape
        for k in i:
            x, y = int(round(q[k, 0] + q[k, 2] / R)), int(round(q[k, 1] + q[k, 3] / R)); out[int(k)] = round(m.likeness(x, y, N)[0], 4) if 0 <= x <= W - N and 0 <= y <= H - N else 1.0
    return dict(r, like=out)


def rule_report(R_):
    """Second way alone, without and with the rule, by the photos' age; and all accepted matches together where the two photos lean alike."""
    import datetime as dt
    import repeats
    U = [r for r in R_ if r["patches"]]; X = []
    for r in U:
        j = judge(r); open_ = np.zeros(len(j["ag"]), bool)
        for k, v in r["like"].items():
            open_[int(k)] = v < repeats.LIMIT
        J = [json.loads(q.read_text()) for _, q in sets.fmow(r) if q.suffix == ".json"]; v = [math.tan(math.radians(a["off_nadir_angle_dbl"])) * np.array([math.sin(math.radians(a["target_azimuth_dbl"])), math.cos(math.radians(a["target_azimuth_dbl"]))]) for a in J]
        X.append((abs((dt.date.fromisoformat(r["dates"][1]) - dt.date.fromisoformat(r["dates"][0])).days), float(np.hypot(*(v[0] - v[1]))), j, open_, r))
    f = lambda q, w: (int(sum(w(x).sum() for x in q)), int(sum((w(x) & (x[2]["d"] >= 10)).sum() for x in q))); t = lambda a: f"{a[1]} of {a[0]:,} ({100 * a[1] / max(a[0], 1):.2f} %)"
    print("\n## With the rule: \"agree\" only where the map does not repeat (likeness under " + f"{repeats.LIMIT:.2f})\n\n| Photos | Places | Accepted, first matcher | with \"agree\" and the rule | 10 m or more off: \"agree\" alone | the same with the rule | all accepted with the rule |\n|" + "---|" * 7)
    for name, q in (("**all**", X), ("**at most 12 months apart (K7)**", [x for x in X if x[0] <= 365]), ("over 12 months", [x for x in X if x[0] > 365]), ("**lean under 0.5, any age**", [x for x in X if x[1] < 0.5]), ("lean 0.5 and more", [x for x in X if x[1] >= 0.5]),
                    *((g, [x for x in X if x[4].get("grade") == g]) for g in ("easy", "medium", "difficult"))):
        if q:
            n = sum(len(x[3]) for x in q); print(f"| {name} | {len(q)} | {100 * f(q, lambda x: x[2]['ok'])[0] / n:.0f} % | {100 * f(q, lambda x: x[2]['ok'] | x[3])[0] / n:.0f} % | {t(f(q, lambda x: x[2]['ag']))} | {t(f(q, lambda x: x[3]))} | {t(f(q, lambda x: x[2]['ok'] | x[3]))} |")
    a = f([x for x in X if x[1] < 0.5], lambda x: x[2]["ok"] | x[2]["ag"]); print(f"\nLean under 0.5, first matcher and \"agree\" without the rule: {t(a)}.")


def report(R_, title):
    import datetime as dt
    U = [r for r in R_ if r["patches"]]; J = [judge(r) for r in U]; age = [(dt.date.fromisoformat(r["dates"][1]) - dt.date.fromisoformat(r["dates"][0])).days / 365.25 for r in U]
    print(f"# {title}\n\n**Non-commercial pictures (Functional Map of the World). Not for the iDEX entry.**\n\n{len(U)} of {len(R_)} places large enough, {sum(len(j['ok']) for j in J):,} patches.\n")

    def line(name, idx):
        n, a, w, g, gw, right = (sum(f(J[i]) for i in idx) for f in (lambda j: len(j["ok"]), lambda j: j["ok"].sum(), lambda j: (j["ok"] & (j["d"] >= 10)).sum(), lambda j: j["ag"].sum(), lambda j: (j["ag"] & (j["d"] >= 10)).sum(), lambda j: (j["d"] < 8).sum()))
        print(f"| {name} | {len(idx)} | {n:,} | {100 * a / max(n, 1):.0f} % | {100 * np.median([J[i]['share'] for i in idx]):.0f} % | {w} of {a:,} ({100 * w / max(a, 1):.2f} %) | {100 * (a + g) / max(n, 1):.0f} % | {gw} of {g:,} ({100 * gw / max(g, 1):.2f} %) | {100 * right / max(n, 1):.0f} % |")
    print("| | Places | Patches | Accepted, first matcher | the same, median place | 10 m or more off | Accepted with \"agree\" | 10 m or more off, \"agree\" only | Best match in the right place |\n|" + "---|" * 9); every = range(len(U)); line("**all**", list(every))
    for k in ("ground", "grade"):
        for v in dict.fromkeys(r.get(k) for r in U):
            if v:
                line(v, [i for i in every if U[i].get(k) == v])
    for name, lo, hi in (("under 3 months between the photos", -99, 0.25), ("3 to 12 months", 0.25, 1), ("1 to 2 years", 1, 2), ("over 2 years", 2, 99)):
        idx = [i for i in every if lo <= abs(age[i]) < hi]
        if idx:
            line(name, idx)
    if "grade" in U[0]:
        same = sum(J[i]["grade"] == U[i]["grade"] for i in every); print(f"\nR1: grade the same as in the document at {same} of {len(U)} places.")
        print("Different: " + ", ".join(f"{U[i]['name']} ({U[i]['grade']} there, {J[i]['grade']} here, {100 * J[i]['share']:.0f} %)" for i in every if J[i]["grade"] != U[i]["grade"]))
    bad = [(U[i]["name"], int((J[i]["ok"] & (J[i]["d"] >= 10)).sum()), int((J[i]["ag"] & (J[i]["d"] >= 10)).sum())) for i in every]; print("\nPlaces with patches 10 m or more off (first matcher, \"agree\" only): " + ", ".join(f"{n} ({a}, {b})" for n, a, b in sorted(bad, key=lambda q: -q[1] - q[2]) if a + b))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("practice", "final")); ap.add_argument("--save"); ap.add_argument("--load"); ap.add_argument("--rule", action="store_true"); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    if a.load:
        D = json.load(gzip.open(a.load) if a.load.endswith(".gz") else open(a.load))
    else:
        assert a.what == "practice" or (sets.OUT / "FREEZE.json").exists(), "finals are locked"
        P = json.loads((sets.OUT / "places.json").read_text())[a.what]
        with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            D = pool.map(work, [(p, i) for i, p in enumerate(P)], chunksize=1)
        json.dump(D, open(a.save, "w"))
    if a.rule and not all("like" in r for r in D):
        with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            D = pool.map(likeness, D, chunksize=1)
        if a.save:
            json.dump(D, open(a.save, "w"))
    report(D, f"The front end on Indian places, {a.what}")
    if a.rule:
        rule_report(D)
