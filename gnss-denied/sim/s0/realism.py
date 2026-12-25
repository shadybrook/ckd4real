"""Realism stress factors, drawn per flight from (REALISM_SEED, factor, k). A stress report on new flights, never the exam.

Ranges are the owner's brief of 2026-12-23, frozen here with results/swarm/wave2/PASS_MARKS.md before any flight was scored. Every draw is in the spec, so a
flight can be replayed. Paired re-flights keep their wave-1 loop seeds (1000-20903); new sites or loops use NEW_LOOP_SEED0 and up.
Implemented: water on the ground and drops on the lens (see SPEC), R2 (camera-to-IMU timing, as geometry on stored flights); R1 (camera and light) and the wind part of R2b as a switch around the
simulator's own flight: `with realism.flying(spec, k): gauntlet.task(...)`. spec None, or no `with`, changes nothing. Keys of a spec, all optional: SPEC.
Drawn but NOT implemented yet: turn_sharpness (R2b), R3, R4.
"""
import contextlib
import math
import sys

import cv2
import numpy as np

import gauntlet
import render
import run_s0
from attitude import FIELDS
from frames import R_BC, attitude_from_thrust, tilt_deg
from trajectory import G, Loop, LoopParams
from world import Layer, spectral_noise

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


def apply_timing(rows, k, spec, seed=REALISM_SEED, loop=None):
    """R2: the system pairs an image taken at t with attitude and odometry of t + d. d = offset + drift + jitter.

    The stored fix is moved by the attitude the vehicle changed in d (onboard sensitivities, linear), odometry and truth advance to t + d. Adds
    imu_rate (rad/s, body rate the gyro reports). With d = 0 the rows come back unchanged. loop: the flown loop where it is not gauntlet loop k as is (wind)."""
    loop, rng, out = loop or loop_of(k), np.random.default_rng([seed, 77, k]), []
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


# ---------------------------------------------------------------- R1 and R2b in the simulator, behind a switch

SPEC = dict(wind_mps=0.0, exposure_ms=0.0, vibration_deg=0.0, vibration_hz=140.0, rolling_us_per_line=0.0, k1=0.0,            # motion and camera
            visibility_km=math.inf, sky_glow=3.0,                                                                        # air: glow = its brightness / mean ground
            sun_azimuth_deg=None, sun_elevation_deg=None, cloud_cover=0.0, cloud_dark=0.6, read_noise_gain=1.0, exposure_ev=0.0, gamma=1.0, jpeg_quality=None,
            flooded_share=0.0, lens_drops=0.0)                                                                            # water on the ground, drops on the lens (share covered)
MAX_TILT_DEG, MIN_SPEED_MPS, DT = 30.0, 2.0, 0.01
# Guesses, no flight log behind them: position loop 1 rad/s and damping 0.7, attitude loop 5 rad/s, vehicle 0.5 m across, sun of the ground photo
HOLD_W, HOLD_Z, ATT_W, SPAN_M, PHOTO_SUN = 1.0, 0.7, 5.0, 0.5, (150.0, 50.0)
# Water: a quarter as bright as the mean ground (taken as reflectance 0.2), 2 % mirror, wave slopes after Cox and Munk (1954) for 0-5 m/s of wind, sun 40-70 deg high
WATER_DARK, GROUND_REFLECTANCE, FRESNEL, WATER_WIND, WATER_SUN = 0.25, 0.2, 0.02, (0.0, 5.0), (40.0, 70.0)
DROP_PX, DROP_BLUR_PX, DROP_GAIN, DROP_OPAQUE = (8.0, 40.0), 12.0, (0.7, 1.3), 0.9
_now, _loops = {}, {}


def dryden(wind_20ft, height_m, airspeed, n, rng, dt=DT):
    """Low-altitude Dryden turbulence (MIL-F-8785C): along, across, vertical gust (m/s) and roll, pitch gust rate (rad/s), n x 5."""
    h = min(max(height_m, 3.05), 304.8) / 0.3048; q = 0.177 + 0.000823 * h; sw = 0.1 * wind_20ft; su = sw / q ** 0.4; Lu, Lw = h / q ** 1.2 * 0.3048, h * 0.3048
    out, W = np.zeros((n, 5)), rng.standard_normal((n + 1, 5)); wide = math.sqrt(Lw * SPAN_M)
    for c, (sig, L) in enumerate([(su, Lu), (su, Lu), (sw, Lw), (1.9 * sw / wide, wide / 2.6), (1.9 * sw / wide, wide / 2.6)]):
        a = math.exp(-airspeed / L * dt); b, w = math.sqrt(1 - a * a), W[1:, c].tolist(); x, y = float(W[0, c]), 0.0; r = []
        for v in w:
            y = a * y + (1 - a) * x; x = a * x + b * v; r.append(x if c in (0, 3, 4) else (math.sqrt(3) * x + (1 - math.sqrt(3)) * y) / math.sqrt(2))
        out[:, c] = np.array(r) * sig
    return out


class WeatherLoop(Loop):
    """The flight's loop in wind_mps of wind with gusts, flown slower where the commanded tilt (wind, path, gusts) would pass MAX_TILT_DEG. Without wind: the loop itself.
    The short knocks of the angular gusts come on top (sigma 2.7 deg at 12 m/s): at that wind no speed keeps every instant under 30 deg.

    The steady wind keeps the loop's own direction. Gusts push the vehicle off the path; a position loop brings it back, and that effort, with the
    angular gusts, is what shakes the attitude. self.p stays the undisturbed loop, so the flight can be rebuilt from its stored parameters."""

    def __init__(self, p, spec, k):
        super().__init__(p); self.spec, self.k, self.t_last, self.speed, self.tilt_max = spec, k, 0.0, p.mean_speed_mps, None
        W = spec["wind_mps"]
        if W <= 0:
            return
        a = math.atan2(p.wind_mps[1], p.wind_mps[0]); self.wind = np.array([W * math.cos(a), W * math.sin(a), 0.0]); v = p.mean_speed_mps
        while True:
            self.speed = v; self.period_s = self.length_m / v; self.w = 2 * math.pi / self.period_s; self._shake(a)
            if self.tilt_max <= MAX_TILT_DEG or v <= MIN_SPEED_MPS:
                break
            v = max(MIN_SPEED_MPS, v - 0.5)

    def _path(self, t, order):
        t = np.atleast_1d(np.asarray(t, float)); p = self.p
        return np.stack([sum(A * (k * self.w) ** order * np.sin(k * self.w * t + f + order * math.pi / 2) for A, k, f in q) for q in (p.terms_x, p.terms_y, p.terms_z)], -1)

    def _shake(self, a):
        n = int(self.period_s / DT) + 200; self.tt = (np.arange(n) - 50) * DT; W = self.spec["wind_mps"]; d = self.p.drag_per_s
        g = dryden(W, run_s0.AGL_OVER_HIGHEST_M, math.hypot(self.speed, W), n, np.random.default_rng([REALISM_SEED, 88, self.k]))
        gust = np.stack([g[:, 0] * math.cos(a) - g[:, 1] * math.sin(a), g[:, 0] * math.sin(a) + g[:, 1] * math.cos(a), g[:, 2]], 1); X = np.zeros((n, 3)); V = np.zeros((n, 3))
        for c in range(3):
            x = v = 0.0; xs, vs = [], []
            for u in gust[:, c].tolist():
                v += DT * (d * u - 2 * HOLD_Z * HOLD_W * v - HOLD_W ** 2 * x); x += DT * v; xs.append(x); vs.append(v)
            X[:, c], V[:, c] = xs, vs
        push = -(2 * HOLD_Z * HOLD_W - d) * V - HOLD_W ** 2 * X                                          # thrust beyond the undisturbed one: feedback only
        e, tilt = np.zeros((n, 2)), []
        for c in range(2):
            x = 0.0; xs = []
            for u in g[:, 3 + c].tolist():
                x += DT * (u - ATT_W * x); xs.append(x)
            e[:, c] = xs
        self.dev, self.dvel, self.push, self.lean = X, V, push, e
        f = self._path(self.tt, 2) + [0.0, 0.0, G] + d * (self._path(self.tt, 1) - self.wind) + push; self.tilt_max = float(np.degrees(np.arccos(f[:, 2] / np.linalg.norm(f, axis=1))).max())

    def _state(self, t):
        if self.spec["wind_mps"] <= 0:
            return Loop.state(self, t)
        f = lambda A: np.array([np.interp(t, self.tt, A[:, c]) for c in range(A.shape[1])]); p = self.p; v = self._path(t, 1)[0]
        pos = self._path(t, 0)[0] + [p.center[0], p.center[1], p.altitude_m] + f(self.dev)
        force = self._path(t, 2)[0] + [0.0, 0.0, G] + p.drag_per_s * (v - self.wind) + f(self.push); lean = f(self.lean)
        return pos, v + f(self.dvel), attitude_from_thrust(force, math.atan2(v[1], v[0])) @ _rot(np.array([lean[0], lean[1], 0.0]))

    def state(self, t):
        self.t_last = float(t); return self._state(t)


def _rot(v):
    """Rotation matrices of rotation vectors (..., 3)."""
    v = np.asarray(v, float); a = np.linalg.norm(v, axis=-1)[..., None, None]; K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 0], K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -v[..., 2], v[..., 1], v[..., 2], -v[..., 0], -v[..., 1], v[..., 0]
    s = np.sinc(a / math.pi); c = 0.5 * np.sinc(a / 2 / math.pi) ** 2
    return np.eye(3) + s * K + c * (K @ K)


def light(tex, dem, spec, k):
    """The ground under another sun (ratio of two hill shades) and cloud shadows."""
    out = tex.data
    if spec["sun_elevation_deg"] is not None:
        gy, gx = np.gradient(cv2.GaussianBlur(dem.data, (0, 0), 5.0 / dem.res), dem.res); nz = 1 / np.sqrt(1 + gx * gx + gy * gy)

        def shade(az, el):
            az, el = math.radians(az), math.radians(el)
            return 0.3 + 0.7 * np.clip((-gx * math.sin(az) * math.cos(el) - gy * math.cos(az) * math.cos(el) + math.sin(el)) * nz, 0, None)
        out = out * np.clip(shade(PHOTO_SUN[0] + (spec["sun_azimuth_deg"] or 0.0), spec["sun_elevation_deg"]) / shade(*PHOTO_SUN), 0.1, 3.0)
    if spec["cloud_cover"] > 0:
        f = spectral_noise(out.shape, 4.0, np.random.default_rng([REALISM_SEED, 89, k])); w = 0.15 * float(f.std())
        out = out * (1 - spec["cloud_dark"] / (1 + np.exp(-np.clip((f - np.quantile(f, 1 - spec["cloud_cover"])) / w, -30, 30))))
    return tex if out is tex.data else Layer(out.astype(np.float32), tex.res)


def flood(tex, dem, spec, k):
    """Standing water on flooded_share of the ground, in low places first, edges drawn with a fixed seed. Returns ground, water mask, water's draws."""
    if spec["flooded_share"] <= 0:
        return tex, None, None
    n = tex.data.shape; rng = np.random.default_rng([REALISM_SEED, 91, k]); g = lambda A, m: cv2.GaussianBlur(A, (0, 0), m / tex.res); f = g(rng.standard_normal(n).astype(np.float32), 25.0)   # patches about 100 m across
    z = cv2.resize(dem.data.astype(np.float32), (n[1], n[0])); low = g(z, 10.0) - g(z, 100.0)
    f = f / f.std() - 0.5 * low / max(float(low.std()), 1e-6); wet = (f > np.quantile(f, 1 - spec["flooded_share"])).astype(np.float32)
    d = dict(wind=rng.uniform(*WATER_WIND), el=math.radians(rng.uniform(*WATER_SUN)), az=rng.uniform(0, 2 * math.pi), mean=float(tex.data.mean()))
    return Layer((tex.data * (1 - wet) + wet * WATER_DARK * d["mean"]).astype(np.float32), tex.res), Layer(wet, tex.res), d


def glint(d, view, rng):
    """Sun mirrored by waves, in units of the ground's picture. view: unit vectors from ground to camera (..., 3). Sparkle: new in every picture."""
    s = np.array([math.cos(d["el"]) * math.sin(d["az"]), math.cos(d["el"]) * math.cos(d["az"]), math.sin(d["el"])]); h = view + s; cb = h[..., 2] / np.linalg.norm(h, axis=-1); var = 0.003 + 0.00512 * d["wind"]
    p = np.exp(-(1 / cb ** 2 - 1) / var) / (math.pi * var); L = math.pi * FRESNEL * p / (4 * np.maximum(view[..., 2], 0.1) * cb ** 4 * math.sin(d["el"]) * GROUND_REFLECTANCE)
    return (L * d["mean"] * rng.exponential(1.0, L.shape)).astype(np.float32)


def drops(spec, k, h, w):
    """Drops that stay in place on the lens: how opaque (h x w) and how bright, covering lens_drops of the picture."""
    rng = np.random.default_rng([REALISM_SEED, 92, k]); a, g = np.zeros((h, w), np.float32), np.ones((h, w), np.float32)
    while (a > 0).mean() < spec["lens_drops"]:
        r = math.exp(rng.uniform(*np.log(DROP_PX))); c = (int(rng.uniform(0, w)), int(rng.uniform(0, h))); m = np.zeros((h, w), np.uint8)
        cv2.ellipse(m, c, (int(r), int(r * rng.uniform(0.7, 1.0))), rng.uniform(0, 180), 0, 360, 1, -1); a[m > 0] = DROP_OPAQUE; g[m > 0] = rng.uniform(*DROP_GAIN)
    return a, g


def sensor(img, cam, rng, spec):
    """render.apply_sensor plus exposure error, sensor gain, gamma and JPEG. Same random draws; with the defaults it IS render.apply_sensor."""
    q = spec
    if (q["read_noise_gain"], q["exposure_ev"], q["gamma"], q["jpeg_quality"]) == (1.0, 0.0, 1.0, None):
        return render.apply_sensor(img, cam, rng)
    out = cv2.GaussianBlur(img, (0, 0), 0.6); u, v = render.pixel_grid(cam)
    out = out * (1.0 - 0.25 * ((u - cam.cx) ** 2 + (v - cam.cy) ** 2) / (cam.cx ** 2 + cam.cy ** 2)); out = out * (0.45 / max(float(out.mean()), 1e-6)) * 2.0 ** q["exposure_ev"]
    g = q["read_noise_gain"]; out = out + rng.standard_normal(out.shape).astype(np.float32) * np.sqrt(2e-5 * g * g + 2e-4 * g * np.clip(out, 0.0, None))
    out = np.clip(np.round(np.clip(out, 0, 1) ** q["gamma"] * 255.0), 0, 255).astype(np.uint8)
    return out if q["jpeg_quality"] is None else cv2.imdecode(cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, int(q["jpeg_quality"])])[1], cv2.IMREAD_GRAYSCALE)


def shake(spec, k, t):
    """Vibration of the camera at times t: roll and pitch, amplitude vibration_deg each (rad). The attitude estimate does not see it."""
    t = np.asarray(t, float); f = np.random.default_rng([REALISM_SEED, 90, k]).uniform(0, 2 * math.pi, 2); w = 2 * math.pi * spec["vibration_hz"] * t; A = math.radians(spec["vibration_deg"])
    return np.stack([A * np.sin(w + f[0]), A * np.sin(w + f[1]), 0 * t], -1)


def render_frame(tex, dem, cam, c_w, r_wb, rng=None, effects=True, step_m=None):
    """render.render_frame through the current flight's weather. The image is stamped at mid-exposure (centre row)."""
    q, k, loop = _now["spec"], _now["k"], _now["loop"]; t = loop.t_last
    if "tex" not in _now:
        _now["tex"], _now["wet"], _now["water"] = flood(light(tex, dem, q, k), dem, q, k)
    tex = _now["tex"]; u, v = render.pixel_grid(cam); r0 = r_wb @ _rot(shake(q, k, t)) if q["vibration_deg"] else r_wb
    if q["k1"]:                                                                          # the system assumes a lens without distortion
        a, b = (u - cam.cx) / cam.fx, (v - cam.cy) / cam.fy; s = 1 + q["k1"] * (a * a + b * b); u, v = (a * s * cam.fx + cam.cx).astype(np.float32), (b * s * cam.fy + cam.cy).astype(np.float32)
    x, y, z, res = render.raycast(dem, c_w, cam.rays_world(r0, u, v).astype(np.float32), step_m=step_m)
    half, line = q["exposure_ms"] / 2000, q["rolling_us_per_line"] * 1e-6; blur = 0.0
    if half > 0 or line > 0:
        ends = half + line * cam.height / 2; (p0, _, ra), (p1, _, rb) = loop._state(t - ends), loop._state(t + ends); va, vb = _rotvec(r_wb.T @ ra), _rotvec(r_wb.T @ rb)

        def pose(s):                                                                     # s: seconds from mid-exposure
            w = ((np.asarray(s, float) + ends) / (2 * ends))[..., None]; return p0 + w * (p1 - p0), _rot(va + w * (vb - va) + shake(q, k, t + s))

        fine = np.linspace(-half, half, 101); P, R = pose(fine); h = float(c_w[2] - z[cam.height // 2, cam.width // 2]); b = (r_wb @ R @ [0.0, 0.0, -1.0])
        track = (P[:, :2] + b[:, :2] / -b[:, 2:] * h) * cam.fx / h; blur = float(np.hypot(*np.ptp(track, axis=0))); path = float(np.hypot(*np.diff(track, axis=0).T).sum())
        n = int(np.clip(math.ceil(path) + 1, 5, 41)) if half > 0 else 1; img = np.zeros(x.shape, np.float32); rows = (np.arange(cam.height) - cam.cy) * line
        dc = np.stack([(u - cam.cx) / cam.fx, (v - cam.cy) / cam.fy, np.ones_like(u)], -1).astype(np.float32)
        for s in (np.arange(n) + 0.5) / n * 2 * half - half:                              # each ray meets the ground at the height found at mid-exposure
            if line:
                c, r = pose(s + rows); d = np.einsum("hij,hwj->hwi", (r_wb @ r @ R_BC).astype(np.float32), dc); c = c[:, None, :]
            else:
                c, r = pose(s); d = dc @ (r_wb @ r @ R_BC).T.astype(np.float32); c = c[None, None, :]
            g = (c[..., 2] - z) / -d[..., 2]; img += tex.sample((c[..., 0] + g * d[..., 0]).astype(np.float32), (c[..., 1] + g * d[..., 1]).astype(np.float32), border_value=0.0)
        img /= n
    else:
        img = tex.sample(x, y, border_value=0.0)
    through, blocked = 1.0, 0.0
    if _now["wet"] is not None:                                                          # the sun's mirror image moves with the camera, the water does not
        wet = _now["wet"].sample(x, y, border_value=0.0); c = np.stack([c_w[0] - x, c_w[1] - y, c_w[2] - z], -1); img = img + wet * glint(_now["water"], c / np.linalg.norm(c, axis=-1, keepdims=True), np.random.default_rng([REALISM_SEED, 93, k, int(round(t * 1000))])); blocked = float(wet.mean())
    if math.isfinite(q["visibility_km"]):                                                # Koschmieder: 3.912 / visibility along each ray, the rest is sky glow
        T = np.exp(-3.912 / q["visibility_km"] / 1000 * np.sqrt((x - c_w[0]) ** 2 + (y - c_w[1]) ** 2 + (z - c_w[2]) ** 2)).astype(np.float32)
        img = img * T + (1 - T) * np.float32(q["sky_glow"] * float(tex.data.mean())); through = float(T.mean())
    if q["lens_drops"] > 0:                                                              # each drop shows a smeared picture; its edge stays where it is
        if "drops" not in _now:
            _now["drops"] = drops(q, k, cam.height, cam.width)
        a, g = _now["drops"]; img = img * (1 - a) + a * g * cv2.GaussianBlur(img, (0, 0), DROP_BLUR_PX); blocked = float((a > 0).mean())
    ra, rb = loop._state(t - 0.005)[2], loop._state(t + 0.005)[2]
    _now["log"].append((tilt_deg(r_wb), math.degrees(np.linalg.norm(_rotvec(ra.T @ rb)) / 0.01), blur, through, blocked))
    return (sensor(img, cam, rng, q) if effects else img), dict(max_abs_residual_m=float(np.abs(res).max()), frac_residual_over_5cm=float((np.abs(res) > 0.05).mean()), gsd_center_m=math.nan)


@contextlib.contextmanager
def flying(spec, k):
    """Inside, every module of the simulator flies loop k through this weather. Yields a log: per image tilt (deg), body rate (deg/s), smear (pixels), light left, share of the picture under water or drops. None: no change."""
    if spec is None:
        yield None; return
    assert not set(spec) - set(SPEC), set(spec) - set(SPEC)
    spec = dict(SPEC, **spec); users = [m for m in (sys.modules.get(n) for n in ("gauntlet", "swarm", "attitude", "india")) if m and getattr(m, "Loop", None) is Loop]; old = run_s0.render_frame

    def make(p):
        key = (k, repr(p), repr(spec))
        if key not in _loops:
            _loops.clear(); _loops[key] = WeatherLoop(p, spec, k)
        _now["loop"] = _loops[key]; return _loops[key]
    _now.clear(); _now.update(spec=spec, k=k, log=[])
    try:
        for m in users:
            m.Loop = make
        run_s0.render_frame = render_frame; yield _now["log"]
    finally:
        for m in users:
            m.Loop = Loop
        run_s0.render_frame = old; _now.clear()
