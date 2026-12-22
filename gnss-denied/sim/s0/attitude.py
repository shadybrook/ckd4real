"""Attitude error: how it moves a map fix, and flights re-derived with a realistic (persistent) error.

run_s0.py draws a fresh attitude error every frame (0.5 deg roll/pitch, 2 deg heading, independent). A
real one persists: camera mounting angle, accelerometer bias, a slowly wandering attitude filter. White
error averages out over a few fixes; a persistent one does not, it moves every fix the same way.

persistent_flights(): keeps a flight's logged MATCHING error, removes the geometric effect of the white
attitude error and puts in that of a persistent one of the SAME size, half constant over the loop
(mounting) and half wandering with a 60 s time constant (filter), in variance. No re-rendering: the effect
of attitude on a fix is pure geometry (perfect_match), checked against the logged flights.

sensitivity(): what an onboard system can compute itself: metres of fix error, east and north, per rad
of body roll, pitch and heading error and per metre of height error, from its own attitude and height.
"""

import json
import math

import numpy as np

import evaluate_gauntlet as eg
from frames import Camera, rot_x, rot_y, rot_z
from run_s0 import ROLL_PITCH_SIGMA_DEG, YAW_SIGMA_DEG
from sites import GauntletSite
from trajectory import Loop, LoopParams

TAU_S = 60.0
CAM = Camera()
AXIS = np.array([[CAM.cx]], np.float32), np.array([[CAM.cy]], np.float32)
FIELDS = [f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw", "height")]


def boresight(r):
    return CAM.rays_world(r, *AXIS)[0, 0].astype(float)


def ground(c, r, dem):
    """Where the camera axis meets the terrain (damped iteration on the height)."""
    d, h = boresight(r), float(dem.sample(np.array([c[0]]), np.array([c[1]]))[0])
    for _ in range(40):
        q = c + d * (c[2] - h) / -d[2]
        h = 0.5 * h + 0.5 * float(dem.sample(np.array([q[0]]), np.array([q[1]]))[0])
    return q[:2], c[2] - h


def sensitivity(r_est, height):
    """2 x 4: d(fix)/d(roll, pitch, yaw error in rad, height error in m). Error = estimate minus truth."""
    def off(r, h):
        d = boresight(r)
        return d[:2] * h / -d[2]
    base, e, cols = off(r_est, height), 1e-4, []
    for undo in (lambda a: r_est @ rot_x(-a), lambda a: r_est @ rot_y(-a), lambda a: rot_z(-a) @ r_est):
        cols.append((off(undo(e), height) - base) / e)            # fix error = true axis point - estimated one
    cols.append(-(off(r_est, height + 1.0) - base))
    return np.stack(cols, 1)


def persistent_errors(times, rng, const_share=0.5, tau_s=TAU_S, scale=1.0, tilt_deg=None, yaw_deg=None):
    """(N, 3) roll, pitch, yaw error in rad: constant part + first-order Gauss-Markov part.

    const_share: share of the variance that is constant over the loop. scale: 1 = the S0 error size.
    tilt_deg, yaw_deg: roll/pitch and heading sigma instead of the S0 ones (same random draws, resized)."""
    tilt, yaw = tilt_deg or ROLL_PITCH_SIGMA_DEG, yaw_deg or YAW_SIGMA_DEG
    s = scale * np.radians([tilt, tilt, yaw])
    sc, sw = s * math.sqrt(const_share), s * math.sqrt(1 - const_share)
    const, w, out = rng.normal(0, 1, 3) * sc, rng.normal(0, 1, 3) * sw, []
    a = math.exp(-(times[1] - times[0]) / tau_s)
    for _ in times:
        out.append(const + w)
        w = a * w + math.sqrt(1 - a * a) * rng.normal(0, 1, 3) * sw
    return np.array(out)


def rederive(site, loop_dir, rows, z, persistent, seed=0, relevel=False, **error):
    """Rows with the fix re-derived (persistent=True) or as logged, plus the onboard sensitivity fields.

    relevel (what-if, not used by the exam): the matcher fixes a point on the MAP; take the terrain height
    there instead of near the drifting prior: p = ground point - axis direction x height above it."""
    s, k = GauntletSite(site), int(loop_dir.name[4:])
    loop = Loop(LoopParams(**json.loads((loop_dir / "metrics.json").read_text())["loop"]["params"]))
    rng = np.random.default_rng([2718, k, len(site), seed])
    err = persistent_errors([r["t"] for r in rows], rng, **error) if persistent else None
    out = []
    for i, f in enumerate(rows):
        c, _, r = loop.state(f["t"])
        c_est, r_est = z["c_est"][i], z["r_est"][i]
        f = dict(f)
        g_est, height = ground(c_est, r_est, s.map_dem)
        if persistent:
            r_new = rot_z(err[i][2]) @ r @ rot_x(err[i][0]) @ rot_y(err[i][1])
            g_new, height = ground(c_est, r_new, s.map_dem)
            if f["v2_est_x"] is not None:
                f["v2_est_x"] += float(g_est[0] - g_new[0]); f["v2_est_y"] += float(g_est[1] - g_new[1])
                f["v2_err_m"] = math.hypot(f["v2_est_x"] - f["true_x"], f["v2_est_y"] - f["true_y"])
            r_est, g_est = r_new, g_new
        if relevel and f["v2_est_x"] is not None:
            g = g_est + np.array([f["v2_est_x"], f["v2_est_y"]]) - c_est[:2]          # matched point on the map
            d, height = boresight(r_est), c_est[2] - float(s.map_dem.sample(g[:1], g[1:])[0])
            p = g + d[:2] * height / d[2]
            f["v2_est_x"], f["v2_est_y"] = float(p[0]), float(p[1])
            f["v2_err_m"] = math.hypot(p[0] - f["true_x"], p[1] - f["true_y"])
        f.update(zip(FIELDS, sensitivity(r_est, height).ravel().tolist()))
        out.append(f)
    return out
