"""Flights at changing heights (height.py), in short runs that save as they go. Marks: results/height/PASS_MARKS.md.

  render   camera pictures of every flight, once, into the work folder (about 3 GB, not kept)
  match    both matchers, fusion, terrain height at the matched patch, for each variant of the patch rule on the same pictures
  score    the filter nav_system_r12 on the matches -> results/height/<set>/

A flight is (site, loop, height above ground); height 0 = the exam's flight, constant altitude, unchanged.
Usage: python height_flights.py render|match|score --loops 0 [--variants today plan] [--fault none|step|drift] [--budget 60]
Exit code 3: more to do, run again. No pool: start one process per site with --sites.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
import frontend
import height
import navfix
import run_s0
from batch_s0 import BASE_SEED, ORIGINAL_PRIOR, make_prior, random_loop_params
from frames import Camera, perturb_attitude
from gates import stage1
from matcher_struct import edge_channels, match_struct
from relevel import relevel
from render import render_frame
from sites import GauntletSite
from trajectory import Loop, LoopParams

SITES = ("amboy", "garden_city", "kelso_mixed")          # dev sites only
HEIGHTS = (50, 75, 100, 150, 250, 400)
SHRINK, PART, RATE = 0.7, 32, 2.0
CAM = Camera()
OUT = eg.ROOT / "results" / "height"
FAULTS = dict(none=lambda t, T: 0.0, step=lambda t, T: 3.0 * (t >= T / 3), drift=lambda t, T: 0.05 * t)       # metres added to the baro height
TEXT = ("v2_reason", "fix_source")
_site = {}


def site(name):
    if name not in _site:
        assert name in SITES, "dev sites named in the pass marks only"
        _site.clear()
        s = GauntletSite(name)
        s.levels = height.map_levels(s.map_tex)
        s.mirror, s.ground, s.edges = height.Mirror(s.world_tex.data, s.res), height.Ground(name), {}
        _site[name] = s
    return _site[name]


def flight(name, k, agl):
    """Loop, prior and seed as in gauntlet.task; agl > 0: smaller and following the terrain."""
    s = site(name)
    alt = float(s.world_dem.data.max()) + run_s0.AGL_OVER_HIGHEST_M
    if k == 0:
        p, prior, seed = LoopParams(altitude_m=alt), ORIGINAL_PRIOR, BASE_SEED
    else:
        rng = np.random.default_rng([BASE_SEED, k])
        p, seed = random_loop_params(rng, alt), BASE_SEED + 7919 * k
        prior = make_prior(rng.uniform(0, 2 * math.pi, 4).tolist())
    if agl:
        p = height.follow_terrain(height.shrink(p, SHRINK), s.world_dem, agl)
    loop = Loop(p)
    return loop, prior, seed, np.arange(0.0, loop.period_s, 1.0 / RATE)


def render_part(name, k, agl, work, limit=None):
    """The next PART frames of a flight. Draws from the random stream in the order of run_s0.run. Returns True when the flight is complete."""
    d = work / "frames" / name / f"loop{k:03d}" / f"h{agl:03d}"
    loop, prior, seed, times = flight(name, k, agl)
    s, n = site(name), len(times[:limit])
    done = len(list(d.glob("part*.npz")))
    if done * PART >= n:
        return True
    d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    if done:
        rng.bit_generator.state = json.loads((d / f"state{done - 1:03d}.json").read_text())
    rec = {q: [] for q in ("img", "t", "c", "r", "c_est", "r_white", "residual")}
    for t in times[done * PART:min((done + 1) * PART, n)]:
        c, _, r = loop.state(float(t))
        img, info = render_frame(s.mirror if agl else s.world_tex, s.world_dem, CAM, c, r, rng=rng, step_m=run_s0.REAL_RAY_STEP_M)
        off = prior("drift", float(t), rng)
        c_est = np.array([c[0] + off[0], c[1] + off[1], c[2] + run_s0.BARO_BIAS_M + rng.normal(0, run_s0.BARO_SIGMA_M)])
        r_white = perturb_attitude(r, run_s0.ROLL_PITCH_SIGMA_DEG, run_s0.YAW_SIGMA_DEG, rng)
        for q, v in zip(rec, (img, t, c, r, c_est, r_white, info["max_abs_residual_m"])):
            rec[q].append(v)
    assert max(rec["residual"]) <= 0.01, "render residual over 1 cm"
    (d / f"state{done:03d}.json").write_text(json.dumps(rng.bit_generator.state))
    tmp = d / "tmp.npz"
    np.savez(tmp, **{q: np.array(v) for q, v in rec.items()})
    tmp.rename(d / f"part{done:03d}.npz")
    return (done + 1) * PART >= n


def struct_match(s, prep, c_est):
    res = prep["res"]
    if res not in s.edges:
        s.edges[res] = edge_channels(s.levels[res].data * np.float32(255.0), res)
    h, w = prep["search"].shape
    q = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8)
    f = match_struct(q, s.edges[res][prep["r0"]:prep["r0"] + h, prep["c0"]:prep["c0"] + w], res)
    x, y = navfix._to_world(prep, c_est, f["center_x"], f["center_y"])
    return dict(est_x=x, est_y=y, best=f["best"], second=f["second"], margin=f["margin"])


def match_frame(s, img, c, r, c_est, r_est, opts, relevelled=True):
    """One picture through the front end, for each patch rule. The same patch is matched once."""
    seen, out = {}, {}
    fit = height.largest_patch_m(CAM, c_est, r_est, navfix.center_ground_point(CAM, c_est, r_est, s.map_dem))
    for name, opt in opts.items():
        prep = height.prepare(img, CAM, c_est, r_est, s.levels, s.map_dem, opt)
        key = prep if isinstance(prep, str) else (prep["n"], prep["res"])
        if key not in seen:
            seen[key] = finish(s, prep, c, r, c_est, r_est, relevelled)
        out[name] = dict(seen[key], fit_m=fit)
    return out


def finish(s, prep, c, r, c_est, r_est, relevelled):
    v2 = navfix._v2(prep, c_est)
    est = v2["est_xy"] or (None, None)
    f = dict(v2_reason=v2["reason"] or "", v2_est_x=est[0], v2_est_y=est[1], fix_source="", match_err_m=None, patch_m=None, level_m=None, cut=False,
             **{f"v2_{q}": v2.get(q) for q in ("raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m", "phase_response")})
    g_est, high = attitude.ground(c_est, r_est, s.map_dem)
    if not isinstance(prep, str):
        half = prep["n"] * prep["res"] / 2
        f.update(patch_m=2 * half, level_m=prep["res"], cut=prep.get("cut", False))
        alone = stage1(f, frontend.V2)[0]
        st = None if alone or f["v2_raw_std"] < frontend.V2.noise_floor_dn else struct_match(s, prep, c_est)
        f, source = frontend.fuse(f, st, s.ground, prep["cc"] * prep["res"] + est[0] - c_est[0], prep["rc"] * prep["res"] + est[1] - c_est[1], half)
        ideal = c_est[:2] + attitude.ground(c, r, s.world_dem)[0] - g_est
        f = dict(f, fix_source=source, match_err_m=math.hypot(est[0] - ideal[0], est[1] - ideal[1]))
        if relevelled:
            f["v2_est_x"], f["v2_est_y"], high = relevel(est, c_est, g_est, half, s.map_dem)
    f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, high).ravel().tolist()))
    return f


def pack(rows):
    return {q: np.array([r[q] for r in rows]) if q in TEXT else np.array([math.nan if r[q] is None else float(r[q]) for r in rows]) for q in rows[0]}


def match_part(name, k, agl, i, variants, fault, work):
    s, (loop, _, _, times) = site(name), flight(name, k, agl)
    z = np.load(work / "frames" / name / f"loop{k:03d}" / f"h{agl:03d}" / f"part{i:03d}.npz")
    err = attitude.persistent_errors(times, np.random.default_rng([2718, k, SITES.index(name), 0]))
    rows = {v: [] for v in variants}
    for j, t in enumerate(z["t"]):
        e, c, r = err[i * PART + j], z["c"][j], z["r"][j]
        r_est = attitude.rot_z(e[2]) @ r @ attitude.rot_x(e[0]) @ attitude.rot_y(e[1])
        c_est = z["c_est"][j] + np.array([0, 0, FAULTS[fault](t, loop.period_s)])
        ground = float(s.world_dem.sample(c[:1], c[1:2])[0])
        for v, f in match_frame(s, z["img"][j], c, r, c_est, r_est, {v: height.VARIANTS[v] for v in variants}).items():
            rows[v].append(dict(f, t=float(t), true_x=c[0], true_y=c[1], prior_x=c_est[0], prior_y=c_est[1], agl_m=c[2] - ground))
    for v in variants:
        p = part_path(work, fault, v, name, k, agl, i)
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(p.with_suffix(".tmp.npz"), **pack(rows[v]))
        p.with_suffix(".tmp.npz").rename(p)


def part_path(work, fault, v, name, k, agl, i):
    return work / "matches" / fault / v / name / f"loop{k:03d}" / f"h{agl:03d}" / f"part{i:03d}.npz"


def odometry(loop, times, seed):
    """run_s0.run's simulated VIO."""
    rng, out, prev = np.random.default_rng(seed + 1000), [], None
    for t in times:
        p = loop.state(float(t))[0]
        if prev is None:
            odo = p[:2].copy()
        else:
            a, d = run_s0.ODO_YAW_DRIFT_RAD_PER_S * float(t), (p[:2] - prev[:2]) * (1.0 + run_s0.ODO_SCALE_ERR)
            odo = odo + np.array([math.cos(a) * d[0] - math.sin(a) * d[1], math.sin(a) * d[0] + math.cos(a) * d[1]]) + rng.normal(0.0, run_s0.ODO_STEP_SIGMA_M, 2)
        prev = p
        out.append(odo)
    return np.array(out)


def rows_of(cols):
    """Columns back to rows as the scorer and the filter read them."""
    keys = [q for q in cols if q not in TEXT]
    return [dict({q: None if math.isnan(cols[q][i]) else float(cols[q][i]) for q in keys}, **{q: str(cols[q][i]) for q in TEXT}) for i in range(len(cols["t"]))]


def collect(name, k, agl, v, fault, work):
    loop, _, seed, times = flight(name, k, agl)
    parts = [np.load(part_path(work, fault, v, name, k, agl, i)) for i in range(math.ceil(len(times) / PART))]
    cols = {q: np.concatenate([p[q] for p in parts]) for q in parts[0].files}
    cols["odo_x"], cols["odo_y"] = odometry(loop, times, seed).T
    return cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("render", "match", "score"))
    ap.add_argument("--sites", nargs="+", default=SITES, choices=SITES); ap.add_argument("--loops", type=int, nargs="+", default=[0]); ap.add_argument("--heights", type=int, nargs="+", default=HEIGHTS)
    ap.add_argument("--variants", nargs="+", default=["today", "plan", "low30", "wide30"]); ap.add_argument("--fault", default="none", choices=FAULTS)
    ap.add_argument("--budget", type=float, default=60.0)
    ap.add_argument("--work", required=True, help="work folder for pictures and matches, outside the repository")
    a = ap.parse_args()
    work, t0 = Path(a.work), time.time()
    cv2.setNumThreads(1)
    for name in a.sites:
        for k in a.loops:
            cols = {}
            for agl in a.heights:
                if a.step == "render":
                    while not render_part(name, k, agl, work):
                        if time.time() - t0 > a.budget:
                            sys.exit(3)
                elif a.step == "match":
                    for i in range(math.ceil(len(flight(name, k, agl)[3]) / PART)):
                        todo = [v for v in a.variants if not part_path(work, a.fault, v, name, k, agl, i).exists()]
                        if todo:
                            match_part(name, k, agl, i, todo, a.fault, work)
                            print(f"{name} loop{k:03d} {agl} m part {i} {' '.join(todo)} {time.time() - t0:.0f} s", flush=True)
                            if time.time() - t0 > a.budget:
                                sys.exit(3)
                else:
                    for v in a.variants:
                        cols.setdefault(v, {}).update({f"{agl}/{q}": x for q, x in collect(name, k, agl, v, a.fault, work).items()})
            for v, x in cols.items():
                p = OUT / ("h1" if a.fault == "none" else f"h4_{a.fault}") / v / f"{name}_loop{k:03d}.npz"
                p.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(p, **x)


if __name__ == "__main__":
    main()
