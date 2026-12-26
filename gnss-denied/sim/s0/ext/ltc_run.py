"""Real pictures of the Leaving the City development flight against the official aerial photo of 2021 (Rhineland-Palatinate). Set-up and limits: MARKS.md, "First run on real pictures".
Usage: python ltc_run.py build | run a|b|c|d|e|f [--frames N] [--wide]       (f = the real odometry of c with the flight's own attitude of b; --wide = recover.py)
Map photo: © GeoBasis-DE / LVermGeoRP, dl-de/by-2-0. Flight: Schleiss et al., ECCV 2026, CC BY 4.0. Terrain: Copernicus GLO-30."""
import argparse
import math
import sys
import time
from dataclasses import replace
from pathlib import Path

import replay_flight as rf                                                       # first: sets the paths
import cv2
import numpy as np

import ltc
import online
import recover
import way_back
import score_replay as sr
from geo import utm
from world import Layer

DATA, REPO = Path("/home/user/ltc"), rf.HERE.parents[2]
CAMPAIGN, TILES, WORK = DATA / "2022-06-10-10-42-22", DATA / "rlp" / "2021", DATA / "replay_203000"
FIRST_S, SECONDS, PX = 1840.0, 359.0, 0.5


def terrain(x0, y0, w, h, res=10.0):
    """Copernicus GLO-30, tile N50 E007 (2400 columns north of 50 deg) on the local grid. lon, lat from a fit to the forward projection."""
    d = cv2.imread(str(DATA / "dem" / "Copernicus_DSM_COG_10_N50_00_E007_00_DEM.tif"), cv2.IMREAD_UNCHANGED); assert d.shape == (3600, 2400), d.shape
    G = np.array([(la, lo) for la in np.linspace(50.3, 50.5, 15) for lo in np.linspace(6.95, 7.25, 15)]); F = (np.array([utm(a, o, 32) for a, o in G]) - [x0, y0]) / 1e4
    poly = lambda x, y: np.stack([x ** i * y ** j for i in range(5) for j in range(5 - i)], -1)
    C, *_ = np.linalg.lstsq(poly(*F.T), G - [50.4, 7.1], rcond=None); assert np.abs(poly(*F.T) @ C - (G - [50.4, 7.1])).max() < 1e-6                   # 0.1 m
    X, Y = np.meshgrid(np.arange(0, w + res, res), np.arange(0, h + res, res)); q = poly(X.ravel() / 1e4, Y.ravel() / 1e4) @ C + [50.4, 7.1]; la, lo = q[:, 0].reshape(X.shape), q[:, 1].reshape(X.shape)
    assert la.max() < 51 and la.min() > 50
    return Layer(cv2.remap(d, ((np.maximum(lo, 7.0) - 7) * 2400).astype(np.float32), ((51 - la) * 3600).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), res)


def build():
    T = {tuple(map(int, p.stem.split("_"))): p for p in TILES.glob("*.png")}; e0, n0 = min(e for e, _ in T), min(n for _, n in T); W, H = (max(q[i] for q in T) - (e0, n0)[i] + 1 for i in (0, 1))
    side = round(1000 / PX); grey = np.zeros((H * side, W * side), np.uint8)
    for (e, n), p in T.items():
        im = cv2.imread(str(p), cv2.IMREAD_COLOR); assert im.shape == (side, side, 3)
        grey[(n - n0) * side:(n - n0 + 1) * side, (e - e0) * side:(e - e0 + 1) * side] = cv2.flip(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 0)
    x0, y0 = e0 * 1000 + PX / 2, n0 * 1000 + PX / 2; m = rf.ReplayMap(None, terrain(x0, y0, W * 1000, H * 1000), {})
    cal0 = int(np.genfromtxt(CAMPAIGN / "camera.csv", delimiter=",", names=True, max_rows=2, dtype=None)["timestamp"][0])
    fl, lens = ltc.load(CAMPAIGN, dict(altitude="terrain", names="index"), m, (x0, y0), START_US, START_US + int(SECONDS * 1e6))
    print("first and last picture", fl.meta["files"][0], fl.meta["files"][-1], len(fl), "camera", lens.cam, "median height above ground", round(fl.meta["agl_median_m"]), "first time stamp in the file", cal0)
    k = rf.scale_for(fl.meta["agl_median_m"], lens.cam); res = rf.MAP_RES_M * k; f = res / PX; print("k", round(k, 3), "map", round(res, 2), "m, patch", round(80 * k), "m")
    w, h = int((grey.shape[1] - 1) / f), int((grey.shape[0] - 1) / f); mx, my = np.meshgrid(np.arange(w, dtype=np.float32) * np.float32(f), np.arange(h, dtype=np.float32) * np.float32(f))
    tex = cv2.remap(cv2.GaussianBlur(grey, (0, 0), 0.5 * f), mx, my, cv2.INTER_LINEAR).astype(np.float32) / 255      # as replay_flight.coarser
    m = replace(m, map_tex=Layer(tex, res), info=dict(name="rlp_dop_2021", source="LVermGeoRP aerial photo, WMS, 0.5 m", year=2021, licence="dl-de/by-2-0", origin=[x0, y0], map_info=dict(map_bias_bound_m=4.0, status="measured"), stable=None, scale_k=k))
    fl.convert(CAMPAIGN / "images", lens, WORK / "flight"); m.save(WORK / "map")


def matcher_metres(k):
    """R2 of results/recovery/PASS_MARKS.md: every filter length that describes the matcher, or the ground between two matches, times k. At k = 1 the champion."""
    c = online.FILTER; return {q: getattr(c, q) * k for q in ("support_consistency_m", "sigma_fix_m", "sigma_fix_max_m", "acquire_sigma_m", "anchor_floor_m")}


INS = dict(tilt_sigma_deg=0.12, tilt_white_deg=0.12, yaw_sigma_deg=0.225, yaw_white_deg=0.225)      # 1.5 x the stated 0.08 / 0.15 deg


def run(kind, frames, wide=False, r2=False, turned=False, found=False, wrong=""):
    fl, m = rf.Flight.load(WORK / "flight"), rf.ReplayMap.load(WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; t0 = time.time()
    if kind in "bdf":
        fl.a["r_wc_meas"] = fl.a["true_r_wc"].copy(); fl.meta["attitude_error"] = "none added, the flight's INS attitude"
    if kind in "cf":                                                              # the VIO's path is in a true north frame at its start; the map grid is turned against it
        z = np.load(REPO / "results" / "ext" / "vio" / "203000.npz"); t = z["t"] - z["t"][0]; at = lambda q: np.stack([np.interp(fl.a["t"] + (FIRST_S - z["t"][0]), t, z[q][:, i]) for i in (0, 1)], 1)
        A, B = at("true") - at("true")[0], fl.a["true_xyz"][:, :2] - fl.a["true_xyz"][0, :2]; a, b = A[:, 0] + 1j * A[:, 1], B[:, 0] + 1j * B[:, 1]; g = (np.conj(a) @ b) / (np.conj(a) @ a)
        assert np.abs(g * a - b).max() < 10.0, np.abs(g * a - b).max(); print("grid turned against true north by", round(math.degrees(np.angle(g)), 2), "deg, scale", round(abs(g), 5))
        v = at("vel"); v = (v[:, 0] - v[0, 0] + 1j * (v[:, 1] - v[0, 1])) * g; fl.a["odo_xy"] = np.stack([v.real, v.imag], 1) + fl.meta["init_xy"]; fl.meta["odometry"] = dict(model="real VIO (OpenVINS on this flight), velocity summed up")
        fl.meta["label"] = "real images, REAL odometry"
    if kind in "de":                                                             # diagnosis: window near the truth, the simulator's own drifting prior
        import batch_s0
        rng = np.random.default_rng(2026); off = batch_s0.make_prior(rng.uniform(0, 2 * math.pi, 4)); fl.a["prior_xy"] = fl.a["true_xyz"][:, :2] + np.array([off("drift", t, rng) for t in fl.a["t"]])
        fl.meta["attitude_error"] += "; DIAGNOSIS: search window within 40 m of the truth"
    if wrong == "about":                                                         # the camera looks the other way round than the drone says: right ground, no picture matches
        pic = fl.image; fl.image = lambda i: np.ascontiguousarray(pic(i)[::-1, ::-1])
    if wrong == "other":                                                         # each picture comes from half the flight further on: ground of the same country, the map there is full
        pic, half = fl.image, len(fl) // 2; fl.image = lambda i: pic((i + half) % len(fl))
    over = dict(dict(way_back=True) if found else dict(strips="S1") if wide else {}, **(matcher_metres(k) if r2 else {}), **(INS if r2 and kind in "bf" else {}))
    if turned:                                                                   # W8: every match is wrong; heights stay, so the scale is plausible
        m.map_tex.data = np.ascontiguousarray(m.map_tex.data[::-1, ::-1])
    rows, _ = rf.replay(fl, m, k, window="prior" if kind in "de" else "prediction", frames=range(frames or len(fl)), say=60, helper=way_back.Recovery if found else recover.Recovery if wide else None, over=over); print(f"{time.time() - t0:.0f} s")
    s = sr.score(rows, fl, m, k); kind += "_wide" * wide + "_found" * found + "_r2" * r2 + "_turned" * turned + (wrong and f"_{wrong}"); out = REPO / "results" / ("recovery/german" if wide or found or r2 or turned or kind[0] == "f" else "ext/ltc_first"); out.mkdir(parents=True, exist_ok=True); sr.write(s, out, f"{kind}{'' if not frames else f'_{frames}'}")
    np.savez_compressed(WORK / f"rows_{kind}.npz", **{q: np.array([r[q] if r[q] is not None else np.nan for r in rows]) for q in ("t", "true_x", "true_y", "est_x", "est_y", "pl", "used", "match_x", "match_y", "prior_x", "prior_y", "v2_ncc_best", "v2_ncc_margin", "fix_source", "v2_reason", "why")}, strip=np.array([str(r.get("reason") or "") for r in rows]))
    print(sr.table(s))


START_US = 1654852777 * 1_000_000 + int(FIRST_S * 1e6)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["build", "run"]); ap.add_argument("kind", nargs="?", choices=list("abcdef")); ap.add_argument("--frames", type=int); ap.add_argument("--second", action="store_true", help="second way open by the rule of repeats.py"); ap.add_argument("--wide", action="store_true"); ap.add_argument("--r2", action="store_true"); ap.add_argument("--found", action="store_true", help="way_back.py"); ap.add_argument("--wrong", choices=["about", "other"], default=""); ap.add_argument("--turned", action="store_true"); a = ap.parse_args()
    rf.SHUT = not a.second; build() if a.what == "build" else run(a.kind, a.frames, a.wide, a.r2, a.turned, a.found, a.wrong)
