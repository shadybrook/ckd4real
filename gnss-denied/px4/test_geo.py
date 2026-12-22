"""Conversions between PX4 / SIH and our maps. Reference points: PROJ 9.8.1 (pyproj, UTM on GRS80). Run: python test_geo.py"""
import math

import numpy as np

import geo

PROJ = [(11, 34.53125, -115.78125, 611846.479, 3821736.8444, 0.690927), (14, 31.03125, -101.46875, 264360.6395, 3435683.2487, -1.273241),
        (11, 36.59375, -119.96875, 234419.0024, 4053911.1046, -1.770817), (11, 40.0, -114.01, 755245.8464, 4432040.3426, 1.922971),
        (14, 37.96875, -100.84375, 338048.1477, 4203951.2388, -1.13458)]
DEV = ["kelso_mixed", "amboy", "west_texas", "garden_city", "central_valley"]


def main():
    for z, lat, lon, e, n, g in PROJ:
        a = geo.utm(lat, lon, z)
        assert math.hypot(a[0] - e, a[1] - n) < 0.002, (a, e, n)
        b = geo.lonlat(e, n, z)
        assert abs(b[0] - lat) < 2e-8 and abs(b[1] - lon) < 2e-8, b
        assert abs(math.degrees(geo.convergence(lat, lon, z)) - g) < 5e-5              # spherical formula, 2e-5 deg at the zone edge
    print("  ok: UTM forward, inverse and convergence match PROJ (2 mm, 5e-5 deg)")
    for s in DEV:
        f = geo.SiteFrame(s)
        x, y = 321.0, 654.0
        lat, lon = f.to_latlon(x, y)
        assert np.allclose(f.to_xy(lat, lon), (x, y), atol=1e-4)
        # Step 100 m along true north and true east with ellipsoid radii, independent of UTM: the grid step must be the rotated vector.
        w = math.sqrt(1 - geo.E2 * math.sin(math.radians(lat)) ** 2)
        for ned, dlat, dlon in (([100, 0, 0], 100 / (geo.A * (1 - geo.E2) / w ** 3), 0), ([0, 100, 0], 0, 100 / (geo.A / w * math.cos(math.radians(lat))))):
            step = np.subtract(f.to_xy(lat + math.degrees(dlat), lon + math.degrees(dlon)), (x, y))
            want = f.vec_from_ned(ned)[:2]
            assert np.hypot(*(step - want)) < 0.06, (s, step, want)            # 0.04 % grid scale is the rest
            assert np.hypot(*(step - (geo.ENU_NED @ ned)[:2])) > 1.0 or abs(math.degrees(f.gamma)) < 0.7    # and it is not the unrotated one
        v = np.array([1.0, -2.0, 3.0])
        assert np.allclose(f.vec_to_ned(f.vec_from_ned(v)), v)
        print(f"  ok: {s}: round trip, true north and east steps; convergence {math.degrees(f.gamma):+.3f} deg")
    f = geo.SiteFrame("central_valley")
    # Level, nose at true north: our body x must point to true north in the grid, body z up, body y to true west.
    r = f.att_from_ned(np.eye(3))
    assert np.allclose(r[:, 0], f.vec_from_ned([1, 0, 0])) and np.allclose(r[:, 2], [0, 0, 1]) and np.allclose(r[:, 1], f.vec_from_ned([0, -1, 0]))
    # Nose-down pitch in FRD (negative) must tilt our thrust axis forward; heading 90 deg must point east.
    q = [math.cos(math.radians(45)), 0, 0, math.sin(math.radians(45))]
    assert np.allclose(geo.quat_dcm(q)[:, 0], [0, 1, 0])
    p = math.radians(-10); q = [math.cos(p / 2), 0, math.sin(p / 2), 0]
    t = f.att_from_ned(geo.quat_dcm(q))
    assert t[:, 2] @ f.vec_from_ned([1, 0, 0]) > 0.17 and np.allclose(f.att_to_ned(t), geo.quat_dcm(q))
    assert abs(f.yaw_to_ned(math.pi / 2) - f.gamma) < 1e-12                   # grid north is heading +g
    print("  ok: attitude FRD/NED <-> FLU/grid, heading")
    lat0, lon0 = f.to_latlon(500, 500)
    n, e = geo.px4_local(*f.to_latlon(700, 350), lat0, lon0)
    assert np.allclose(geo.px4_global(n, e, lat0, lon0), f.to_latlon(700, 350), atol=1e-10)
    true = f.vec_to_ned([200, -150, 0])
    print(f"  ok: PX4 sphere round trip; its local metres are off by {math.hypot(n - true[0], e - true[1]):.2f} m over 250 m")
    print("GEO CHECKS PASSED")


if __name__ == "__main__":
    main()
