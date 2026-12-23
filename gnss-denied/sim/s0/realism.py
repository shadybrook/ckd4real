"""Realism stress factors, drawn per flight from (REALISM_SEED, factor, k). A stress report on new flights, never the exam.

Ranges are the owner's brief of 2026-12-23, frozen here with results/swarm/wave2/PASS_MARKS.md before any flight was scored. Every draw is in the spec, so a
flight can be replayed. Paired re-flights keep their wave-1 loop seeds (1000-20903); new sites or loops use NEW_LOOP_SEED0 and up.
Implemented: R2 (camera-to-IMU timing, as geometry on stored flights). Drawn but NOT implemented yet: R1, R2b, R3, R4.
"""
import math

import numpy as np

import gauntlet
from attitude import FIELDS
from trajectory import Loop, LoopParams

REALISM_SEED, NEW_LOOP_SEED0 = 20261223, 100000
RANGES = dict(
    R1=dict(exposure_ms=(1.0, 20.0, "log"), vibration_deg=(0.1, 0.5), vibration_hz=(80.0, 200.0), read_noise_gain=(1.0, 4.0), haze_transmission=(0.6, 1.0), gamma=(0.8, 1.25),
            exposure_ev=(-0.5, 0.5), jpeg_quality=(60.0, 95.0), sun_azimuth_deg=(-60.0, 60.0), sun_elevation_deg=(20.0, 70.0), cloud_cover=(0.0, 0.4), rolling_us_per_line=(10.0, 30.0), k1=(-0.01, 0.01)),
    R2=dict(offset_ms=(0.0, 60.0), jitter_ms=(2.0, 5.0), drift_ms_per_min=(-1.0, 1.0)),
    R2b=dict(wind_20ft_mps=(3.0, 12.0), turn_sharpness=(1.0, 3.0)),
    R3=dict(buildings=(0, 6, "int"), building_m=(10.0, 40.0), roads=(0, 2, "int"), flooded_share=(0.0, 0.15), fields=(1, 3, "int")),
    R4=dict(fog_transmission=(0.05, 0.2), fog_s=(20.0, 60.0)))


def draw(factor, k, seed=REALISM_SEED):
    rng = np.random.default_rng([seed, sorted(RANGES).index(factor), k]); out = {}
    for name, r in RANGES[factor].items():
        kind = r[2] if len(r) > 2 else ""
        out[name] = int(rng.integers(r[0], r[1] + 1)) if kind == "int" else math.exp(rng.uniform(math.log(r[0]), math.log(r[1]))) if kind == "log" else float(rng.uniform(r[0], r[1]))
    return out


def loop_of(k):
    """Horizontal path and attitude of gauntlet loop k (altitude does not matter here)."""
    return Loop(LoopParams(altitude_m=0.0)) if k == 0 else Loop(gauntlet.random_loop_params(np.random.default_rng([gauntlet.BASE_SEED, k]), 0.0))


def _rotvec(m):
    a = math.acos(max(-1.0, min(1.0, (np.trace(m) - 1) / 2)))
    v = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]]) / 2
    return v if a < 1e-9 else v * a / math.sin(a)


def apply_timing(rows, k, spec, seed=REALISM_SEED):
    """R2: the system pairs an image taken at t with attitude and odometry of t + d. d = offset + drift + jitter.

    The stored fix is moved by the attitude the vehicle changed in d (onboard sensitivities, linear), odometry and truth advance to t + d. Adds
    imu_rate (rad/s, body rate the gyro reports). With d = 0 the rows come back unchanged."""
    loop, rng, out = loop_of(k), np.random.default_rng([seed, 77, k]), []
    P = np.array([loop.state(r["t"])[0][:2] for r in rows]); assert np.abs(P - [[r["true_x"], r["true_y"]] for r in rows]).max() < 0.02, "wrong loop for these rows"
    odo = np.array([[r["odo_x"], r["odo_y"]] for r in rows])
    for i, f in enumerate(rows):
        t = f["t"]; d = max(0.0, spec["offset_ms"] + spec["drift_ms_per_min"] * t / 60 + rng.normal(0, 1) * spec["jitter_ms"]) / 1000
        r0, r1 = loop.state(t)[2], loop.state(t + 0.01)[2]
        f = dict(f, imu_rate=float(np.linalg.norm(_rotvec(r0.T @ r1)) / 0.01), camera_lag_s=d)
        if d > 0:
            p, _, rd = loop.state(t + d); v = _rotvec(r0.T @ rd)
            yaw = v[2] / r0[2, 2]; e = np.array([v[0] - r0[2, 0] * yaw, v[1] - r0[2, 1] * yaw, yaw])
            j = min(i, len(rows) - 2); w = d / (rows[j + 1]["t"] - rows[j]["t"]); o = odo[i] + w * (odo[j + 1] - odo[j])
            f.update(true_x=float(p[0]), true_y=float(p[1]), odo_x=float(o[0]), odo_y=float(o[1]))
            if f["v2_est_x"] is not None:
                s = np.array([float(f[c]) for c in FIELDS]).reshape(2, 4)[:, :3] @ e
                f.update(v2_est_x=f["v2_est_x"] + float(s[0]), v2_est_y=f["v2_est_y"] + float(s[1]))
        out.append(f)
    return out
