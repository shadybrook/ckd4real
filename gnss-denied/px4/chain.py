"""Simulated sensors and our navigation chain for the closed loop, one frame at a time.

Truth enters here, and only here: Camera (renderer), Sensors (attitude, barometer) and Vio. FrontEnd and online.OnlineFilter see
images, the filter's own prediction, and those sensors with their errors.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
import cv2                                                                       # noqa: E402
import attitude                                                                  # noqa: E402
import frontend                                                                  # noqa: E402
import navfix                                                                    # noqa: E402
import repeats                                                                   # noqa: E402
import valley                                                                    # noqa: E402
from frames import Camera as Pinhole, rot_x, rot_y, rot_z                        # noqa: E402
from frontend import StableGround, fuse                                          # noqa: E402
from matcher_struct import edge_channels, match_struct                           # noqa: E402
from navfix import _prepare, _to_world, _v2                                      # noqa: E402
from relevel import relevel                                                      # noqa: E402
from render import render_frame                                                  # noqa: E402
from run_s0 import BARO_BIAS_M, BARO_SIGMA_M, ODO_STEP_SIGMA_M, REAL_RAY_STEP_M  # noqa: E402
from sites import GauntletSite                                                   # noqa: E402

PATCH_SIZES, RADIUS_M = (80.0, 70.0, 60.0, 50.0), 60.0                           # as the exam flights
cv2.setNumThreads(1)
navfix.raycast = valley.wrap(navfix.raycast)                                     # flying below a summit nearby


class Camera:
    def __init__(self, site: GauntletSite, rng):
        self.site, self.cam, self.rng = site, Pinhole(), rng

    def shoot(self, p, r):
        img, info = render_frame(self.site.world_tex, self.site.world_dem, self.cam, np.asarray(p, float), r, rng=self.rng, step_m=REAL_RAY_STEP_M)
        if info["max_abs_residual_m"] > 0.01:
            raise RuntimeError("render residual over 1 cm")
        return img


class Sensors:
    """Camera attitude (persistent 0.5 deg roll/pitch, 2 deg heading: attitude.persistent_errors) and barometric height."""

    def __init__(self, rng, frames=4000, dt=0.5):
        self.err, self.rng = attitude.persistent_errors(np.arange(frames) * dt, rng), rng

    def read(self, i, p, r):
        e = self.err[i]
        return p[2] + BARO_BIAS_M + self.rng.normal(0, BARO_SIGMA_M), rot_z(e[2]) @ r @ rot_x(e[0]) @ rot_y(e[1])


class Vio:
    """Velocity in PX4's NED frame and position increments in our grid, both with the SAME scale and heading error.

    Each error is half constant and half slowly wandering in variance (as attitude.persistent_errors), sigma 1.5 % and 1.5 deg,
    time constant 120 s. White noise on top: 0.1 m/s on every velocity sample, 0.05 m per axis on every frame's increment (the
    exam's). bias_mps: optional constant velocity error, which scale and heading errors cannot produce in a hover."""

    def __init__(self, frame, rng, scale=0.015, yaw_deg=1.5, tau_s=120.0, noise_mps=0.1, bias_mps=0.0):
        self.f, self.rng, self.tau, self.noise = frame, rng, tau_s, noise_mps
        self.sig = np.array([scale, math.radians(yaw_deg)]) * math.sqrt(0.5)
        self.const, self.w = rng.normal(0, 1, 2) * self.sig, rng.normal(0, 1, 2) * self.sig
        a = rng.uniform(0, 2 * math.pi)
        self.bias = bias_mps * np.array([math.cos(a), math.sin(a), 0.0])
        self.p = self.prev = None
        self.odo = np.zeros(2)

    def step(self, dt, p_grid, v_ned):
        """p_grid: true position (1 cm steps). v_ned: true velocity, truncated to cm/s by the message; the slow correction towards
        the position keeps that truncation from acting as an extra drift. Returns the velocity VIO reports (NED)."""
        if self.p is None:
            self.p = np.array(p_grid, float)
            self.prev = self.p.copy()
            dt = 0.0
        a = math.exp(-dt / self.tau)
        self.w = a * self.w + math.sqrt(1 - a * a) * self.rng.normal(0, 1, 2) * self.sig
        k, th = self.const + self.w
        v = self.f.vec_from_ned(v_ned) + (np.asarray(p_grid) - self.p)          # 1 s time constant
        self.p = self.p + v * dt
        err = (1 + k) * rot_z(th)
        bias = self.f.vec_from_ned(self.bias)
        self.odo = self.odo + (err @ (np.asarray(p_grid) - self.prev) + bias * dt)[:2]
        self.prev = np.array(p_grid, float)
        return self.f.vec_to_ned(err @ v + bias) + self.rng.normal(0, self.noise, 3)

    def frame_odo(self):
        self.odo = self.odo + self.rng.normal(0, ODO_STEP_SIGMA_M, 2)
        return float(self.odo[0]), float(self.odo[1])


OPEN_WITHOUT_YEARS = True                                                        # open since 2026-12-28, the owner's decision with all numbers known, three missed marks among them (results/second_door/PASS_MARKS.md); it was shut from 2026-12-26 on


def second_way(site):
    """Where may both matchers agreeing stand in for a clear peak of the first (frontend.fuse)? A map with older photos of the same ground: on tiles that held still. A map without any: where it does not look
    like itself within 200 m (repeats.py). The latter only with OPEN_WITHOUT_YEARS; tests: results/second_door/PASS_MARKS.md. The version frozen for iDEX (76eaa82) does not have it."""
    return StableGround(site.name) if not OPEN_WITHOUT_YEARS or json.loads((frontend.SITES_DIR / site.name / "certificate.json").read_text())["pairs"] else repeats.Ground(site.map_tex)


class FrontEnd:
    """Image + assumed pose -> one fused, relevelled fix (or none) in the format the filter reads. Same functions and order as
    gauntlet.py --patch-dir -> run_struct.py -> frontend.py -> rederive_flights.py --relevel; test_chain.py compares them."""

    def __init__(self, site: GauntletSite):
        self.s, self.cam, self.ground = site, Pinhole(), second_way(site)
        self.feat = edge_channels(site.map_tex.data * np.float32(255.0), site.map_tex.res)

    def fix(self, img, c_est, r_est):
        s, res = self.s, self.s.map_tex.res
        try:
            prep = _prepare(img, self.cam, c_est, r_est, s.map_tex, s.map_dem, PATCH_SIZES[0], RADIUS_M, PATCH_SIZES)
        except (ValueError, AssertionError):                                     # the assumed place lies inside a hill of the map, or its line of sight meets no ground: no match, never a stop
            prep = "no_ground_point"
        v2 = _v2(prep, c_est)
        self.last = (prep, c_est, r_est)                                        # for round14.LiveStrips; nothing here reads it
        xy = v2["est_xy"]
        f = dict(v2_reason=v2["reason"] or "", v2_est_x=xy and xy[0], v2_est_y=xy and xy[1],
                 **{f"v2_{k}": v2.get(k) for k in ("raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m")})
        f["fix_source"], half = "", 0.0
        if xy is not None:
            n, half = prep["n"], prep["n"] * res / 2
            q = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8)
            m = match_struct(q, self.feat[prep["r0"]:prep["r0"] + prep["search"].shape[0], prep["c0"]:prep["c0"] + prep["search"].shape[1]], res)
            e = _to_world(prep, c_est, m["center_x"], m["center_y"])
            st = dict(est_x=e[0], est_y=e[1], margin=m["margin"])
            f, f["fix_source"] = fuse(f, st, self.ground, prep["cc"] * res + xy[0] - c_est[0], prep["rc"] * res + xy[1] - c_est[1], half)
        g, height = attitude.ground(np.asarray(c_est, float), r_est, s.map_dem)
        if xy is not None:
            f["v2_est_x"], f["v2_est_y"], height = relevel((f["v2_est_x"], f["v2_est_y"]), c_est, g, half, s.map_dem)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, height).ravel().tolist()))
        return f
