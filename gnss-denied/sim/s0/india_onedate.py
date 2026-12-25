"""Part 5: six Indian areas of which only one photo date exists. The second photo is made from the first. Marks: results/india_sets/PASS_MARKS.md, part 5.
What comes out says how the system REFUSES or IS FOOLED on that ground. It says nothing about how often it would work there.

The made photo: every field (connected area of like tone) gets its own brightness and contrast, contrast may turn over; the light comes from another side; noise of all sizes; a little blur.
One number, the strength, scales all of it. It is set so that the first matcher accepts as large a share of patches as on the real pairs of dates at Veraval.
Usage: python india_onedate.py strength | away --strength S | fly --strength S | score"""
import argparse
import contextlib
import importlib
import io
import json
import math
from multiprocessing import Pool

import india_height as H                                                         # first: thread and path set-up
import cv2
import numpy as np

import evaluate_gauntlet as eg
import india
import india_places as I

sets, OUT = H.sets, H.OUT.parent / "onedate"
AREAS = [b for b, v in sets.BLOCKS.items() if v[0] == "dev" and len(v[4]) == 1]
BLOCKS = [("veraval", b) for b in H.OLD["blocks"]] + [("ver2", b) for b in H.SETS["dev"]["ver2"]["blocks"]]
_real = india.block_images


def noise(shape, rng, beta):
    f = np.hypot(np.fft.fftfreq(shape[0])[:, None], np.fft.rfftfreq(shape[1])[None]); f[0, 0] = 1; z = np.fft.irfft2(np.fft.rfft2(rng.normal(0, 1, shape)) * f ** (-beta / 2), shape); return (z / z.std()).astype(np.float32)


def made(M, s, seed):
    """Another day's photo made from M (grey, 1 m a pixel, 0..255)."""
    rng = np.random.default_rng([20261225, 5, *seed]); g = cv2.bilateralFilter(cv2.GaussianBlur(M.astype(np.float32), (0, 0), 1.5), 13, 20, 6); gx, gy = cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 1.5), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 1.5), cv2.CV_32F, 0, 1); e = np.hypot(gx, gy)
    calm = cv2.morphologyEx((e < np.percentile(e, 55)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)); n, lab = cv2.connectedComponents(calm, connectivity=4)                                                                    # insides of the fields; their borders by watershed
    lab = cv2.watershed(np.dstack([np.clip(255 * np.minimum(e / np.percentile(e, 98), 1), 0, 255).astype(np.uint8)] * 3), lab.astype(np.int32)); lab = np.maximum(lab, 0); n -= 1
    c = np.bincount(lab.ravel(), minlength=n + 1).astype(float); mean = np.bincount(lab.ravel(), g.ravel(), n + 1) / np.maximum(c, 1); big = c >= 150; big[0] = False       # smaller patches (trees, houses) and the borders keep their tone
    off, gain = np.where(big, rng.normal(0, 28 * s, n + 1), 0), np.where(big, rng.normal(1, 0.5 * s, n + 1), 1); off = np.where(big, np.clip(mean + off, 25, 230) - mean, 0); m = mean[lab].astype(np.float32); z = m + off[lab].astype(np.float32) + gain[lab].astype(np.float32) * (M - m)
    b = cv2.GaussianBlur(M.astype(np.float32), (0, 0), 1.2); gx, gy = cv2.Sobel(b, cv2.CV_32F, 1, 0, scale=1 / 8), cv2.Sobel(b, cv2.CV_32F, 0, 1, scale=1 / 8); a0, a1 = rng.uniform(0, 2 * math.pi), rng.uniform(math.radians(30), math.radians(90))
    z = z + 1.5 * s * (gx * (math.cos(a0 + a1) - math.cos(a0)) + gy * (math.sin(a0 + a1) - math.sin(a0))) + 14 * s * noise(M.shape, rng, 1.6) + 5 * s * rng.normal(0, 1, M.shape).astype(np.float32)
    return np.clip(cv2.GaussianBlur(z, (0, 0), 0.6), 0, 255)


def fine(g):
    return cv2.resize(g.astype(np.float32), None, fx=1 / I.R, fy=1 / I.R, interpolation=cv2.INTER_LINEAR)


def shares(p):
    q = np.array(p); ok = (q[:, 4] >= I.V2.ncc_best_min) & (q[:, 5] >= I.V2.ncc_margin_min) & (q[:, 6] >= I.GREY); ag = ~ok & (q[:, 6] >= I.GREY) & (np.hypot(q[:, 2] - q[:, 7], q[:, 3] - q[:, 8]) <= I.AGREE_M) & (q[:, 5] + q[:, 9] > I.MARGIN_SUM); return ok, ag, q


def one(a):
    site, block, mp, cam, s, step = a; im, _ = _real(site, block)
    if mp not in im or (cam and cam not in im):
        return None
    A = fine(im[mp]); B = fine(im[cam]) if cam else fine(made(im[mp], s, (ord(block[-1]), int(mp)))); B, _ = I.level(A, B); ok, ag, q = shares(I.patches(A, B, step, np.random.default_rng([20261225, ord(block[-1]), int(mp)]))); return block, mp, cam, s, float(ok.mean()), float((ok | ag).mean()), float(np.median(q[:, 4])), float(np.median(q[:, 5]))


def strength(workers, step=300):
    H.india.SITES.update(H.SETS["dev"]); H.link("ver2"); jobs = [(site, b, mp, cam, 0, step) for site, b in BLOCKS for mp, cam in H.OLD["pairs"]] + [(site, b, mp, None, s, step) for s in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5) for site, b in BLOCKS for mp in ("1023", "1101")]
    with Pool(workers) as pool:
        R = [r for r in pool.map(one, jobs, chunksize=1) if r]
    mean = lambda q, i: float(np.mean([r[i] for r in q])); real = [r for r in R if r[2]]; print("| | pairs | accepted, first matcher | with \"agree\" | median best | median margin |\n|---|---|---|---|---|---|")
    row = lambda n, q: print(f"| {n} | {len(q)} | {100 * mean(q, 4):.1f} % | {100 * mean(q, 5):.1f} % | {mean(q, 6):.2f} | {mean(q, 7):.3f} |"); row("**real dates**", real); S = sorted({r[3] for r in R if not r[2]}); y = []
    for s in S:
        q = [r for r in R if not r[2] and r[3] == s]; row(f"made, strength {s:g}", q); y.append(mean(q, 4))
    t = mean(real, 4); print("\nstrength with the same share accepted:", round(float(np.interp(-t, -np.array(y), S)), 2)); print("\n| Block | real pairs | made, each strength |\n|---|---|---|")
    for _, b in BLOCKS:
        print(f"| {b} | " + ", ".join(f"{100 * r[4]:.0f}" for r in real if r[0] == b) + " | " + " / ".join(f"{100 * mean([r for r in R if not r[2] and r[3] == s and r[0] == b], 4):.0f}" for s in S if any(r[0] == b and r[3] == s for r in R)) + " |")


def register():
    H.SETS["onedate"] = {a.lower(): dict(zone=sets.BLOCKS[a][1], split="dev", blocks={a: sets.BLOCKS[a][2:4]}, dates={q: sets.BLOCKS[a][4][0] for q in ("map", "cam1", "cam2", "cam3")}, pairs=[("map", f"cam{i}") for i in (1, 2, 3)]) for a in AREAS}; india.SITES.update(H.SETS["onedate"])


def photo(a):
    H.link(a.lower()); im, sums = _real(a.lower(), a); assert "map" in im, a; return im["map"], sums


def away_one(a):
    """The window never holds the true place: every match taken is wrong. Lines of patches 20 m apart, as in flight."""
    area, s, k, d, phi = a; M = photo(area)[0]; A = fine(M); B = fine(made(M, s, (AREAS.index(area), k))); E = I.edge_channels(A, I.R); n, half = A.shape[0], (I.SEARCH - I.N) // 2; dx, dy = round(d * math.cos(phi) / I.R), round(d * math.sin(phi) / I.R); out = []
    for y in range(40, n - I.N - 40, 250):
        for x in range(40, n - I.N - 40, round(20 / I.R)):
            x0, y0 = x - half + dx, y - half + dy
            if 0 <= x0 <= n - I.SEARCH and 0 <= y0 <= n - I.SEARCH:
                out.append(I.look(A, E, B, x, y, x0, y0))
    ok, ag, q = shares(out); take = ok | ag; story = 0
    for y in set(q[:, 1]):
        r = np.flatnonzero((q[:, 1] == y) & take)
        story += sum(q[r[i + 2], 0] - q[r[i], 0] <= 100 / I.R and max(np.hypot(*(q[r[i], 2:4] - q[r[j], 2:4])) for j in (i + 1, i + 2)) <= 6 for i in range(len(r) - 2))
    return dict(area=area, s=s, d=d, n=len(q), first=int(ok.sum()), agree=int(ag.sum()), stories=int(story), where=np.round(q[take][:, :4], 1).tolist())


def away(s, workers):
    register(); [photo(a) for a in AREAS]; rng = np.random.default_rng(25122027); jobs = [(a, f * s, k, d, float(rng.uniform(0, 2 * math.pi))) for a in AREAS for f in (0.5, 1.0) for k, d in enumerate((90, 90, 130, 130, 180, 180, 250, 250))]
    with Pool(workers) as pool:
        R = pool.map(away_one, jobs, chunksize=1)
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "away.json").write_text(json.dumps(R)); print("| Area | Strength | Windows | Accepted, first matcher | by \"agree\" | share | Stories that repeat |\n|" + "---|" * 7)
    for a in AREAS + ["all"]:
        for f in (0.5, 1.0):
            q = [r for r in R if a in (r["area"], "all") and abs(r["s"] - f * s) < 1e-9]; n, u, v = (sum(r[k] for r in q) for k in ("n", "first", "agree")); print(f"| {a} | {f * s:.2f} | {n:,} | {u} | {v} | {100 * (u + v) / n:.3f} % | {sum(r['stories'] for r in q)} in {sum(r['stories'] > 0 for r in q)} of {len(q)} series |")


def fly(s, workers):
    register(); H.OUT = OUT

    def both(site, block):
        M, sums = photo(block); return dict(map=M, **{f"cam{i}": made(M, s, (AREAS.index(block), 100 + i)) for i in (1, 2, 3)}), sums
    india.block_images = both; H.fly_all("onedate", [100], None, workers)


def score_one(path):
    z = np.load(path); out = []; info = dict(map_bias_bound_m=4.0, status="certified"); eg.map_info = lambda site: info
    for key in sorted({q.rsplit("/", 1)[0] for q in z.files if "/0.5/" in q}):
        c = {q: z[f"{key}/{q}"] for q in H.KEEP + ["v2_reason"]}; name, k, _ = key.split("/"); rows = [{q: (str(v[i]) if q == "v2_reason" else None if np.isnan(v[i]) else float(v[i])) for q, v in c.items()} for i in range(len(c["t"]))]; take = np.array([H.stage1(r, H.frontend.V2)[0] for r in rows]); bad = np.nan_to_num(c["match_err_m"], nan=0) > 10
        for who in ("nav_system", "nav_system_memory1"):
            m = importlib.import_module(who); rng = np.random.default_rng([eg.INJ_SEED, int(k)]); r = eg.score_loop(m, rows, name); att = {q: eg.score_loop(m, eg.inject(rows, span, rng), name)["hmi"] for q, span in eg.INJECT.items()}
            O = m.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info); e = np.array([math.hypot(o["est_x"] - q["true_x"], o["est_y"] - q["true_y"]) for o, q in zip(O, rows)]); pl = np.array([o["pl"] for o in O])
            out.append(dict(area=name.split("_")[0], who=who, n=len(rows), take=int(take.sum()), wrong=int((take & bad).sum()), a15=int((pl < 15).sum()), a10=int((pl < 10).sum()), hmi=int(((pl < 15) & (e > 15)).sum()), mi=int((e > pl).sum()), err=e[pl < 15].round(2).tolist(), att=att))
    return out


def score(workers):
    register(); F = sorted(str(p) for p in (OUT / "flights").glob("*.npz"))
    with Pool(workers) as pool:
        R = [r for q in pool.map(score_one, F, chunksize=1) for r in q]
    print("| Area | System | Flights | Matches accepted | At a wrong place | Trusted | under 10 m | Hazardous | Misleading | Error, median / 95 % / largest | Hazardous under the seven attacks |\n|" + "---|" * 11)
    for a in AREAS + ["all"]:
        for who, w in (("nav_system", "round 12"), ("nav_system_memory1", "round 17")):
            q = [r for r in R if a in (r["area"], "all") and r["who"] == who]
            if q:
                S = lambda k: sum(r[k] for r in q); e = np.concatenate([r["err"] for r in q] + [[]]); n = S("n"); print(f"| {a} | {w} | {len(q)} | {100 * S('take') / n:.0f} % | {S('wrong')} of {S('take'):,} | {100 * S('a15') / n:.1f} % | {100 * S('a10') / n:.1f} % | {S('hmi')} | {S('mi')} | " + (f"{np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m" if len(e) else "-") + f" | {sum(sum(r['att'].values()) for r in q):,} (" + ", ".join(str(sum(r["att"][k] for r in q)) for k in eg.INJECT) + ") |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("strength", "away", "fly", "score")); ap.add_argument("--strength", type=float); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    strength(a.workers) if a.what == "strength" else score(a.workers) if a.what == "score" else (away if a.what == "away" else fly)(a.strength, a.workers)
