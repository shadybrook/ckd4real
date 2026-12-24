"""Trusted time predicted before a flight against flown (results/coverage/PASS_MARKS.md). Usage: python coverage_check.py us | veraval [--workers 1]"""
import argparse
import json
import math
from multiprocessing import Pool

import cv2
import numpy as np

import evaluate_gauntlet as eg
import nav_system_memory1 as r17
from matcher_struct import edge_channels
from matcher_v2 import lcn
from seq_ground import EXCL_M, MOVE_M, PATCH_M, REACH_M, SCORE_MIN, STEP_M, archive_gray
from seq_match import rank_evidence
from seq_surfaces import LCN_M, dev_sites, ncc_surface


def predict(S, B, H):
    return 100 / (1 + math.exp(-(-7.263 + 11.419 * S - 0.169 * B - 0.704 * math.log(1 + H))))


def held(m, A, off, res=0.6):
    """As seq_ground.job for one archive photo A (grey 0..255, same grid as the map m): where on the 40 m grid the ground held still. off: its own offset to the map (m), in seq_ground's sense."""
    map_v2, map_st = lcn(m, LCN_M / res)[..., None], edge_channels(m, res); n, step, reach = 2 * int(round(PATCH_M / res / 2)), int(round(STEP_M / res)), int(math.ceil(REACH_M / res)); pos = np.arange(0, m.shape[0] - n + 1, step); N = len(pos)
    ev = np.empty((N, N, 2 * reach + 1, 2 * reach + 1), np.float32); e = int(math.ceil(EXCL_M / res)); good = np.zeros((N, N), bool)
    for i, r in enumerate(pos):
        for j, c in enumerate(pos):
            q = A[r:r + n, c:c + n]; ev[i, j] = (rank_evidence(ncc_surface(lcn(q, LCN_M / res), map_v2, None, r, c, reach, "v2")) + rank_evidence(ncc_surface(edge_channels(q, res), map_st, None, r, c, reach, "struct"))) / 2 - 1
    for i in range(N):
        for j in range(N):
            nb = ev[max(0, i - 1):i + 2, max(0, j - 1):j + 2].reshape(-1, 2 * reach + 1, 2 * reach + 1); M = cv2.GaussianBlur(nb.sum(0) / 4.0, (0, 0), 1.0); y, x = np.unravel_index(int(M.argmax()), M.shape); v = M[y, x]
            M[max(0, y - e):y + e + 1, max(0, x - e):x + e + 1] = -np.inf; good[i, j] = math.hypot((x - reach) * res - off[0], (y - reach) * res - off[1]) <= MOVE_M and (v - M.max()) / math.sqrt(len(nb) / 4.0) >= SCORE_MIN
    return good


def flown(rows, info):
    vis = eg.hide_truth(rows); o = r17.navigate(vis, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=info); return sum(q["pl"] < eg.ALERT_M for q in o), len(o)


def us_job(site):
    from evaluate_v2 import load
    from sites import SITES_DIR, GauntletSite
    c = json.loads((SITES_DIR / site / "certificate.json").read_text())
    if c["status"] != "certified":
        return site, None
    m = GauntletSite(site).map_tex; assert abs(m.res - 0.6) < 1e-9; g = m.data * np.float32(255.0); K = [held(g, archive_gray(SITES_DIR / site / p["file"]), (-p.get("offset_east_m", 0.0), -p.get("offset_north_m", 0.0))) for p in c["pairs"]]
    dem = np.load(SITES_DIR / site / "dem_m.npy"); H = float(np.nanmax(dem) - np.nanmin(dem)); B = float(c["map_bias_bound_m"]); S = float(np.logical_and.reduce(K).mean()) if len(K) >= 2 else 0.0
    import start_score as s
    F = np.sum([flown(s.dev_rows(site, l.name), eg.map_info(site)) for l in sorted((eg.GAUNTLET / site).glob("loop*"))], 0); return site, (S, [float(k.mean()) for k in K], B, H, 100 * F[0] / F[1])


def veraval_job(block):
    import india                                                                 # first: sets the paths
    import certify_maps as cm
    import india_mapcheck as mc
    from india_maps import window
    im, _ = india.block_images("veraval", block); s = india.SITES["veraval"]; e0, n0 = s["blocks"][block]; n1 = n0 + 3 * india.N; R = []; F = {(*n.split("_")[:3], n[-1]): r for n, _, r in india.flights("veraval", 100) if n.startswith(block)}
    for w, (ox, oy) in zip("abcd", india.windows(100)):
        dem = india.ground_height(s["zone"], e0 + ox, n1 - oy, 0.6, 1666); H = float(dem.max() - dem.min())
        for mp, cam in s["pairs"]:
            m = window(im[mp], ox, oy); o = [window(im[d], ox, oy) for d in im if d not in (mp, cam)]; assert len(o) == 1; info = mc.check(m, o); t = [q for q in cm.register(m, o[0]) if q["counted"]]
            off = (-float(np.median([q["east_m"] for q in t])), -float(np.median([q["north_m"] for q in t]))) if t else (0.0, 0.0); up = lambda x: np.flipud(np.asarray(x, np.float32)).copy()
            S = float(held(up(m), up(o[0]), off).mean()) if info["status"] == "certified" else 0.0; a, b = flown(F[block, mp, cam, w], info); R.append((block, mp, cam, w, S, info["map_bias_bound_m"], H, 100 * a / b))
    return R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["us", "veraval"]); ap.add_argument("--workers", type=int, default=1); a = ap.parse_args()
    with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as p:
        if a.what == "us":
            print("| Dev site | S, both years | S, single years | B, m | H, m | Predicted | Predicted with the better single year | Flown |\n|---|---|---|---|---|---|---|---|"); E = []
            for s, r in p.imap(us_job, dev_sites()):
                if r is None:
                    print(f"| {s} | map refused | | | | | | |"); continue
                S, one, B, H, f = r; q, q1 = predict(S, B, H), predict(max(one), B, H); E.append((q - f, q1 - f)); print(f"| {s} | {S:.2f} | {', '.join(f'{x:.2f}' for x in one)} | {B:.1f} | {H:.0f} | {q:.0f} % | {q1:.0f} % | {f:.0f} % |", flush=True)
            E = np.array(E); print(f"\n{len(E)} certified sites. Average miss {np.abs(E[:, 0]).mean():.1f} points, average predicted minus flown {E[:, 0].mean():+.1f}, worst {np.abs(E[:, 0]).max():.0f}; with a single year: {np.abs(E[:, 1]).mean():.1f}, {E[:, 1].mean():+.1f}"); return
        R = [r for q in p.imap(veraval_job, ["VER-1", "VER-2", "VER-3", "VER-4"]) for r in q]
    E = np.array([predict(*r[4:7]) - r[7] for r in R]); f = np.array([r[7] for r in R])
    print("| Block | Map, camera | S (one other date) | B, m | H, m | Predicted | Flown |\n|---|---|---|---|---|---|---|")
    for b in ("VER-1", "VER-2", "VER-3", "VER-4"):
        for mp, cam in sorted({(r[1], r[2]) for r in R}):
            Q = [r for r in R if r[:3] == (b, mp, cam)]; g = lambda i: np.mean([r[i] for r in Q]); print(f"| {b} | {mp}, {cam} | {g(4):.2f} | {g(5):.1f} | {g(6):.0f} | {np.mean([predict(*r[4:7]) for r in Q]):.0f} % | {g(7):.0f} % |")
    print(f"\n{len(R)} flights (each line: 4 windows). Average miss {np.abs(E).mean():.1f} points, average predicted minus flown {E.mean():+.1f}; saying the average ({f.mean():.0f} %) everywhere would miss by {np.abs(f - f.mean()).mean():.1f}")


if __name__ == "__main__":
    main()
