"""S0 self-checks. Each one guards a convention that would silently corrupt the score.

Run: python test_s0.py   (exits non-zero on the first failure)
"""

import math
import sys

import numpy as np

from frames import Camera, attitude_from_thrust, rot_x, rot_y, rot_z, R_BC
from match_ported import assert_shift_convention
from navfix import map_fix, ortho_patch, center_ground_point
from render import raycast, render_frame, pixel_grid
from world import Desert, DesertParams, Layer, downsample

CAM = Camera()


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok:", msg)


def test_camera_known_points():
    h = 100.0
    c = np.array([0.0, 0.0, h])
    level_east = attitude_from_thrust([0, 0, 9.81], 0.0)       # nose east
    u, v, z = CAM.project(c, level_east, np.array([10.0, 0.0, 0.0]))
    check(abs(u - CAM.cx) < 1e-9 and abs(v - (CAM.cy - 10 * CAM.fy / h)) < 1e-9 and z > 0,
          "nose east: a point 10 m east appears straight above image centre")
    u, v, _ = CAM.project(c, level_east, np.array([0.0, 10.0, 0.0]))
    check(abs(u - (CAM.cx - 10 * CAM.fx / h)) < 1e-9, "nose east: a point 10 m north appears left of centre")
    level_north = attitude_from_thrust([0, 0, 9.81], math.pi / 2)
    u, v, _ = CAM.project(c, level_north, np.array([0.0, 10.0, 0.0]))
    check(abs(u - CAM.cx) < 1e-9 and v < CAM.cy, "nose north: a point 10 m north appears above centre")
    tilted = attitude_from_thrust([3.0, 0.0, 9.81], 0.0)
    check(tilted[0, 2] > 0, "thrust tilted east (accelerating forward) tips the body z toward east")


def test_raycast_roundtrip(dem: Layer):
    rng = np.random.default_rng(1)
    for k in range(5):
        r = rot_z(rng.uniform(-math.pi, math.pi)) @ rot_x(math.radians(rng.uniform(-22, 22))) \
            @ rot_y(math.radians(rng.uniform(-22, 22)))
        c = np.array([200.0 + rng.uniform(-20, 20), 200.0 + rng.uniform(-20, 20), 125.0])
        u, v = pixel_grid(CAM)
        d = CAM.rays_world(r, u, v).astype(np.float32)
        x, y, z, res = raycast(dem, c, d)
        check(float(np.abs(res).max()) < 0.01, f"pose {k}: every ray lands on the terrain (max residual "
                                              f"{float(np.abs(res).max())*1000:.2f} mm)")
        up, vp, _ = CAM.project(c, r, np.stack([x, y, z], -1).astype(np.float64))
        err = float(np.hypot(up - u, vp - v).max())
        check(err < 0.01, f"pose {k}: hit points project back to their own pixel (max {err:.4f} px)")


def test_ortho_consistency(desert: Desert):
    """Render with the true pose, orthorectify with the same pose: must reproduce the world texture."""
    r = attitude_from_thrust([2.0, -1.0, 9.81], 0.7)
    c = np.array([200.0, 200.0, 125.0])
    img, _ = render_frame(desert.world_tex, desert.world_dem, CAM, c, r, effects=False)
    res = desert.world_tex.res
    g = center_ground_point(CAM, c, r, desert.world_dem)
    rc, cc = int(round(g[1] / res)), int(round(g[0] / res))
    patch, valid = ortho_patch(img, CAM, c, r, desert.world_dem, rc, cc, 200, res)
    truth = desert.world_tex.data[rc - 100:rc + 100, cc - 100:cc + 100]
    a = patch[valid] - patch[valid].mean()
    b = truth[valid] - truth[valid].mean()
    corr = float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b)))
    check(valid.all() and corr > 0.95, f"render -> orthorectify reproduces the world (correlation {corr:.3f})")


def test_matcher_recovers_known_offset(desert: Desert):
    """Same imagery as map, true attitude and altitude, prior wrong by (+15, -10) m."""
    rng = np.random.default_rng(3)
    map_same = downsample(desert.world_tex, 0.5, extra_blur_px=0.6)
    r = attitude_from_thrust([1.5, 1.0, 9.81], -0.4)
    c = np.array([200.0, 210.0, 125.0])
    img, _ = render_frame(desert.world_tex, desert.world_dem, CAM, c, r, rng=rng, effects=True)
    prior = c + np.array([15.0, -10.0, 0.0])
    fix = map_fix(img, CAM, prior, r, map_same, desert.world_dem)
    check(fix["est_xy"] is not None, f"matcher returned a fix (reason {fix['reason']})")
    err = math.hypot(fix["est_xy"][0] - c[0], fix["est_xy"][1] - c[1])
    check(fix["accepted"] and err < 0.5,
          f"a 18 m prior error is corrected to {err:.2f} m (sign and pixel conventions agree)")


def test_anticheat(desert: Desert):
    corr = desert.anticheat_correlation()
    check(corr < 0.95, f"onboard map is not a copy of the world (correlation {corr:.3f} < 0.95)")
    check(corr > 0.2, f"onboard map still shows the same place (correlation {corr:.3f} > 0.2)")


def test_kelso(window="dunes"):
    import cv2, json
    from real import KelsoSite, DATA
    site = KelsoSite(window=window, map_year="2020")
    man = json.loads((DATA / "manifest.json").read_text())["windows"][window]
    x0, y1 = man["top_left_utm"]
    e, n = site.to_utm(0.0, 0.0)
    check(abs(e - (x0 + 0.3)) < 1e-6 and abs(n - (y1 - 0.6 * 1666 + 0.3)) < 1e-6,
          f"{window}: local (0, 0) is the centre of the south-west pixel, UTM ({e:.1f}, {n:.1f})")
    png = cv2.imread(str(DATA / f"{window}_naip_2024.png"), cv2.IMREAD_UNCHANGED)
    g = cv2.cvtColor(np.ascontiguousarray(png[..., :3]), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    check(np.array_equal(site.world_tex.data[-1], g[0]) and np.array_equal(site.world_tex.data[0], g[-1]),
          f"{window}: PNG north row is the sim's last row (south-to-north flip)")
    top = float(site.world_dem.data.max()) + 100.0
    rng = np.random.default_rng(2)
    for k in range(3):
        r = rot_z(rng.uniform(-math.pi, math.pi)) @ rot_x(math.radians(rng.uniform(-25, 25))) \
            @ rot_y(math.radians(rng.uniform(-25, 25)))
        c = np.array([500.0 + rng.uniform(-200, 200), 500.0 + rng.uniform(-200, 200), top])
        u, v = pixel_grid(CAM)
        x, y, z, res = raycast(site.world_dem, c, CAM.rays_world(r, u, v).astype(np.float32), step_m=1.0)
        up, vp, _ = CAM.project(c, r, np.stack([x, y, z], -1).astype(np.float64))
        check(float(np.abs(res).max()) < 0.01 and float(np.hypot(up - u, vp - v).max()) < 0.01,
              f"{window} pose {k}: 1 m ray march lands on real terrain and re-projects (< 1 cm, < 0.01 px)")
    same = Layer(site.world_tex.data, site.res)
    r = attitude_from_thrust([1.0, -1.5, 9.81], 2.1)
    c = np.array([480.0, 520.0, top])
    img, _ = render_frame(site.world_tex, site.world_dem, CAM, c, r, rng=rng, step_m=1.0)
    fix = map_fix(img, CAM, c + np.array([-12.0, 14.0, 0.0]), r, same, site.world_dem)
    err = math.hypot(fix["est_xy"][0] - c[0], fix["est_xy"][1] - c[1]) if fix["est_xy"] else float("inf")
    if fix["accepted"]:
        check(err < 0.6, f"{window}: real imagery, 18 m prior error corrected to {err:.2f} m")
    else:
        check(fix["reason"] == "low_texture",
              f"{window}: no fix, and the reason is the texture gate ({fix['reason']}), not a wrong answer")
    n = 2 * int(round(80.0 / site.res / 2))
    stds = [float(site.world_tex.data[i:i + n, j:j + n].std() * 255)
            for i in range(0, 1666 - n, n) for j in range(0, 1666 - n, n)]
    print(f"  info: {window}: {100 * np.mean(np.array(stds) > 10):.0f}% of 80 m patches pass the std>10 texture gate "
          f"(median std {np.median(stds):.1f})")
    corr = site.anticheat_correlation()
    check(corr < 0.95, f"{window}: 2020 map is not the 2024 world (correlation {corr:.3f})")


def test_v2_and_gates():
    from matcher_v2 import lcn, match_v2
    from gates import GateConfig, apply_gates
    rng = np.random.default_rng(9)
    import cv2
    base = cv2.GaussianBlur(rng.normal(0, 1, (334, 334)).astype(np.float32), (0, 0), 3.0)
    a, b = lcn(base, 6.0), lcn(0.3 * base + 50.0, 6.0)
    check(float(np.abs(a - b).max()) < 1e-3 * float(np.abs(a).max()) + 1e-3,
          "contrast normalisation ignores gain and offset (dim dunes vs bright map)")
    tex = (base - base.min()) / np.ptp(base) * 120 + 60
    f = match_v2(tex[100:234, 90:224], tex, 0.6)
    check(abs(f["center_x"] - (90 + 67)) < 0.5 and abs(f["center_y"] - (100 + 67)) < 0.5 and f["ncc_margin"] > 0.5,
          f"v2 locates a cut-out of smooth texture exactly (margin {f['ncc_margin']:.2f}; phase "
          f"correlation, the second opinion, is {f['agree_m']:.0f} m off here)")
    yy, xx = np.mgrid[0:334, 0:334].astype(np.float32)
    stripes = 128 + 40 * np.sin(2 * np.pi * xx / 20.0) + rng.normal(0, 2, (334, 334)).astype(np.float32)
    g = match_v2(stripes[100:234, 90:224], stripes, 0.6)
    check(g["ncc_margin"] < 0.05, f"repeating stripes are flagged as not distinct (margin {g['ncc_margin']:.3f})")
    cfg = GateConfig()
    frames = []
    for k in range(40):
        t = 0.5 * k
        truth = np.array([10.0 * t, 3.0 * t])
        odo = truth * 1.01 + rng.normal(0, 0.1, 2)
        fix = truth + np.array([3.5, 0.0]) + rng.normal(0, 1.0, 2)   # constant map bias + scatter
        if k == 20:
            fix = truth + np.array([25.0, -6.0])                     # the confidently wrong one
        frames.append(dict(t=t, v2_reason="", v2_raw_std=20.0, v2_ncc_best=0.8, v2_ncc_margin=0.3,
                           v2_agree_m=0.5, v2_est_x=fix[0], v2_est_y=fix[1], odo_x=odo[0], odo_y=odo[1]))
    d = apply_gates(frames, cfg)
    check(not d[20]["accepted"] and d[20]["reason"] == "no_odometry_support",
          "a lone 25 m outlier finds no odometry support and is rejected")
    check(all(x["accepted"] for k, x in enumerate(d) if k not in (0, 20)),
          "every fix with a constant 3.5 m map bias is accepted (the gate cannot see map bias, by design)")
    check(not d[0]["accepted"], "the first fix waits for support (nothing earlier to agree with)")
    later = [dict(f) for f in frames]
    for f in later[25:]:
        f["v2_est_x"] += 500.0
    d2 = apply_gates(later, cfg)
    check([x["accepted"] for x in d[:25]] == [x["accepted"] for x in d2[:25]],
          "decisions use past frames only (changing the future changes nothing before it)")


def main():
    print("phase-correlation sign (from your corridor benchmark):")
    assert_shift_convention()
    print("  ok: assert_shift_convention")
    print("camera geometry:")
    test_camera_known_points()
    print("building a 400 m test desert...")
    desert = Desert(DesertParams(size_m=400.0))
    print("ray casting:")
    test_raycast_roundtrip(desert.world_dem)
    print("orthorectification:")
    test_ortho_consistency(desert)
    print("end-to-end offset recovery:")
    test_matcher_recovers_known_offset(desert)
    print("anti-cheating:")
    test_anticheat(desert)
    print("matcher v2 and gates:")
    test_v2_and_gates()
    print("Kelso real data:")
    test_kelso("mixed")
    test_kelso("dunes")
    print("ALL S0 CHECKS PASSED")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        print("FAIL:", e)
        sys.exit(1)
