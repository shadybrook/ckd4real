"""Checks for realism.py. Run: python test_realism.py"""
import json
import numpy as np
import evaluate_gauntlet as eg
import realism
from evaluate_v2 import load


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def weather():
    """The switch: gusts, smear, haze and light on a made-up site. That a stored flight comes back byte-identical is checked by weather_fly.py twin."""
    import math
    import gauntlet, render, run_s0
    from frames import Camera
    from trajectory import Loop
    from world import Layer, spectral_noise
    g = realism.dryden(12.0, 100.0, 15.0, 400000, np.random.default_rng(1)); w = 1.2; q = 0.177 + 0.000823 * 100 / 0.3048
    check(abs(g[:, 2].std() / w - 1) < 0.1 and abs(g[:, 0].std() / (w / q ** 0.4) - 1) < 0.15, f"gust strength {g[:, 0].std():.2f} m/s along, {g[:, 2].std():.2f} vertical at 12 m/s, as in the Dryden table")
    p = gauntlet.random_loop_params(np.random.default_rng([11, 1000]), 120.0); cam, n = Camera(), 1666; tex = Layer(0.3 + 0.1 * spectral_noise((n, n), 1.0, np.random.default_rng(2)).astype(np.float32), 0.6); dem = Layer(np.zeros((n, n), np.float32) + np.linspace(0, 5, n, dtype=np.float32), 0.6)

    def shot(spec, effects=False, t=30.0):
        with realism.flying(spec, 1000) as log:
            lp = gauntlet.Loop(p); c, _, r = lp.state(t); return *run_s0.render_frame(tex, dem, cam, c, r, rng=np.random.default_rng(3), effects=effects, step_m=1.0), log[0] if log else None, lp
    a, b = shot(None, True), shot({}, True); check(np.array_equal(a[0], b[0]) and gauntlet.Loop is Loop and run_s0.render_frame is render.render_frame, "everything zero: the same image bit for bit, and the switch closes behind itself")
    tiny = shot(dict(exposure_ms=1e-4)); check(np.abs(tiny[0] - a_clean(shot)).max() < 2e-3, "a vanishing exposure gives the sharp image")
    m = shot(dict(exposure_ms=20.0)); v = np.linalg.norm(m[3]._state(30.0)[1][:2]) * 0.02 * cam.fx / 120
    check(abs(m[2][2] / v - 1) < 0.25, f"smear at 20 ms without vibration {m[2][2]:.2f} px, speed alone gives {v:.2f}"); s = shot(dict(exposure_ms=20.0, vibration_deg=0.5))
    check(8 < s[2][2] < 14, f"0.5 deg of vibration smears {s[2][2]:.1f} px (diagonal of 8 x 8 px at most, plus speed)"); lap = lambda im: float(np.abs(np.diff(im, axis=1)).mean()); check(lap(s[0]) < lap(m[0]) < lap(a_clean(shot)), "more smear, less detail")
    f = shot(dict(visibility_km=0.5)); far = 117.5 / math.cos(math.radians(f[2][0])); k = np.s_[230:250, 310:330]; left = np.ptp(f[0][k]) / np.ptp(a_clean(shot)[k])
    check(abs(left / math.exp(-0.3912 / 0.5 * far / 100) - 1) < 0.08, f"fog of 0.5 km leaves {100 * left:.0f} % of the contrast over {far:.0f} m")
    W = realism.WeatherLoop(p, dict(realism.SPEC, wind_mps=12.0), 1000); check(W.tilt_max <= 30 and W.speed < p.mean_speed_mps, f"12 m/s of wind: flown at {W.speed:.1f} instead of {p.mean_speed_mps:.1f} m/s, commanded tilt at most {W.tilt_max:.1f} deg")
    e = max(np.abs((W._state(t + 0.02)[0] - W._state(t - 0.02)[0]) / 0.04 - W._state(t)[1]).max() for t in np.arange(1, 100, 1.7)); check(e < 0.02, f"velocity is the derivative of position within {e:.3f} m/s")
    check(np.abs(realism._rot(np.array([0.1, -0.2, 0.3])) @ realism._rot(-np.array([0.1, -0.2, 0.3])) - np.eye(3)).max() < 1e-12, "rotations are rotations")
    L = realism.light(tex, dem, dict(realism.SPEC, cloud_cover=0.3), 5); dark = (L.data / tex.data < 0.7).mean(); check(0.2 < dark < 0.4, f"30 % of cloud darkens {100 * dark:.0f} % of the ground")
    hill = Layer((5 * spectral_noise((n, n), 4.0, np.random.default_rng(4))).astype(np.float32), 0.6); w = [realism.flood(tex, hill, dict(realism.SPEC, flooded_share=q), 1000) for q in (0.05, 0.3)]
    check(all(abs(a[1].data.mean() - q) < 0.002 and np.array_equal(a[0].data[a[1].data == 0], tex.data[a[1].data == 0]) for a, q in zip(w, (0.05, 0.3))) and (w[0][1].data <= w[1][1].data).all(), "water covers the named share, dry ground is untouched, more water only adds")
    d = w[1][2]; up = np.array([-math.cos(d["el"]) * math.sin(d["az"]), -math.cos(d["el"]) * math.cos(d["az"]), math.sin(d["el"])]); seen = lambda v: float(realism.glint(d, np.tile(v, (2000, 1)), np.random.default_rng(1)).mean())
    check(seen(up) > 10 * seen(np.array([0.0, 0.0, 1.0])), f"glint is brightest at the mirror angle: {seen(up) / d['mean']:.1f} times the ground")
    m, t1, t2 = realism.drops(dict(lens_drops=0.3), 1000, 480, 640), shot(dict(lens_drops=0.3)), shot(dict(lens_drops=0.3), t=60.0); dry = m[0] == 0
    check(0.3 <= (m[0] > 0).mean() < 0.33 and np.array_equal(t1[0][dry], a_clean(shot)[dry]) and t1[2][4] == t2[2][4], f"drops cover {100 * (m[0] > 0).mean():.0f} % of the picture, stay in place and leave the rest untouched")
    r = shot(dict(rolling_us_per_line=30.0, k1=0.01, read_noise_gain=2.0, gamma=0.8, exposure_ev=0.5, jpeg_quality=60, sun_azimuth_deg=60.0, sun_elevation_deg=20.0), True); check(r[0].dtype == np.uint8 and r[0].std() > 5, "rolling shutter, lens, gain, gamma, JPEG and sun run together")


def a_clean(shot, _c=[]):
    if not _c:
        _c.append(shot({})[0])
    return _c[0]


def main():
    rows = load(eg.GAUNTLET / "amboy" / "loop003" / "frames.csv"); zero = dict(offset_ms=0.0, jitter_ms=0.0, drift_ms_per_min=0.0)
    z = realism.apply_timing(rows, 3, zero)
    check(all(a[q] == b[q] for a, b in zip(rows, z) for q in a), "zero timing error returns the flight unchanged")
    a = realism.apply_timing(rows, 3, dict(zero, offset_ms=50.0)); v = [np.hypot(p["true_x"] - q["true_x"], p["true_y"] - q["true_y"]) for p, q in zip(a, rows)]
    check(0.35 < np.median(v) < 0.65, f"50 ms at 10 m/s moves truth by {np.median(v):.2f} m")
    loop, S = realism.loop_of(3), []
    import attitude
    for i in range(0, 300, 7):
        r0, rd = loop.state(rows[i]["t"])[2], loop.state(rows[i]["t"] + 0.05)[2]; h = 100.0
        exact = lambda r: attitude.boresight(r)[:2] * h / -attitude.boresight(r)[2]
        w = realism._rotvec(r0.T @ rd); y = w[2] / r0[2, 2]; e = np.array([w[0] - r0[2, 0] * y, w[1] - r0[2, 1] * y, y])
        S.append(np.linalg.norm((exact(r0) - exact(rd)) - attitude.sensitivity(rd, h)[:, :3] @ e))
    check(max(S) < 0.01, f"attitude change as fix shift: linear equals exact geometry within {max(S):.4f} m")
    d = [realism.draw("R2", k) for k in range(2000)]
    check(all(0 <= x["offset_ms"] <= 60 for x in d) and abs(np.mean([x["offset_ms"] for x in d]) - 30) < 1.5 and realism.draw("R2", 5) == realism.draw("R2", 5), "draws are in range and repeatable")
    weather()
    print("REALISM CHECKS PASSED")


if __name__ == "__main__":
    main()
