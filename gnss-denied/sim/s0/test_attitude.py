"""Checks for attitude.py. Run: python test_attitude.py"""
import math
import numpy as np
from attitude import boresight, persistent_errors, sensitivity
from frames import attitude_from_thrust, rot_x, rot_y, rot_z


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def tilted_flight(path, h, bias, fix_sigma=0.6, seed=3):
    """Good fixes on every frame of a path (t -> position, true attitude), all shifted by a constant tilt error."""
    from attitude import FIELDS
    rng, fr, odo, prev = np.random.default_rng(seed), [], None, None
    for i in range(380):
        t = i / 2.0
        p, r = path(t)
        if odo is None:
            odo = p.copy()
        else:
            a = math.radians(0.5) / 60 * t
            d = (p - prev) * 1.01
            odo = odo + np.array([math.cos(a) * d[0] - math.sin(a) * d[1], math.sin(a) * d[0] + math.cos(a) * d[1]]) \
                + rng.normal(0, 0.05, 2)
        prev, S = p, sensitivity(r, h)
        z = p + S @ np.array([*bias, 0.0]) + rng.normal(0, fix_sigma, 2)
        f = dict(t=t, true_x=p[0], true_y=p[1], odo_x=odo[0], odo_y=odo[1], v2_reason="", v2_est_x=z[0], v2_est_y=z[1],
                 v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        f.update(zip(FIELDS, S.ravel().tolist()))
        fr.append(f)
    return fr


def filter_checks():
    """300 m up with a constant 0.7 deg roll and -0.5 deg pitch error."""
    from dataclasses import replace
    import nav_system_r5 as r5
    from estimator import run_filter
    from trajectory import Loop, LoopParams
    bias, h = np.radians([0.7, -0.5, 0.0]), 300.0
    new = replace(r5.FILTER, map_bias_bound_m=2.0)
    old = replace(new, attitude=False, sigma_fix_m=1.5)

    def fly(path, cfg):
        fr = tilted_flight(path, h, bias)
        out = run_filter(fr, (fr[0]["true_x"] + 10.0, fr[0]["true_y"]), 25.0, cfg, r5.GATES)
        e = np.array([math.hypot(o["est_x"] - f["true_x"], o["est_y"] - f["true_y"]) for o, f in zip(out, fr)])
        return e, np.array([o["pl"] for o in out]), out
    loop = Loop(LoopParams(altitude_m=h))

    def survey(t):
        p, _, r = loop.state(t)
        return p[:2].copy(), r

    def circle(t):
        a = 0.04 * t
        return (np.array([500 + 250 * math.cos(a), 500 + 250 * math.sin(a)]),
                attitude_from_thrust([-0.4 * math.cos(a), -0.4 * math.sin(a), 9.81], a + math.pi / 2))
    e0, pl0, _ = fly(survey, old)
    check(np.median(e0[100:]) > 2.5, f"survey loop, no attitude states: tilt stays in the position (median {np.median(e0[100:]):.1f} m)")
    e, pl, out = fly(survey, new)
    check(np.median(e[200:]) < 1.5, f"with them the tilt is separated by the turns (median {np.median(e[200:]):.1f} m)")
    got = np.degrees(out[-1]["bias"][:2])
    check(np.allclose(got, [0.7, -0.5], atol=0.2), f"and recovered: roll {got[0]:+.2f}, pitch {got[1]:+.2f} deg (true +0.70, -0.50)")
    check((e <= pl).all(), "the error stays inside the protection level throughout")
    e, pl, _ = fly(circle, new)
    check((e <= pl).all() and pl[-1] > 10, f"perfect circle, where tilt looks exactly like VIO scale error: error {e[-1]:.1f} m "
                                           f"cannot be removed, and the protection level says so ({pl[-1]:.0f} m)")


def main():
    level = attitude_from_thrust([0, 0, 9.81], 0.0)
    S = sensitivity(level, 100.0)
    check(abs(np.linalg.norm(S[:, 0]) - 100) < 0.5 and abs(np.linalg.norm(S[:, 1]) - 100) < 0.5,
          "level at 100 m: 1 rad of roll or pitch error moves the fix 100 m (0.87 m per 0.5 deg)")
    check(np.abs(S[:, 2:]).max() < 1e-3, "level: heading and height error do not move it")
    r = attitude_from_thrust([3.0, -2.0, 9.81], 0.8); e = np.array([0.006, -0.008, 0.03]); h, dh = 300.0, 1.5
    r_est = rot_z(e[2]) @ r @ rot_x(e[0]) @ rot_y(e[1])
    off = lambda q, z: boresight(q)[:2] * z / -boresight(q)[2]
    true = off(r, h) - off(r_est, h + dh)
    lin = sensitivity(r_est, h + dh) @ np.array([*e, dh])
    check(np.linalg.norm(true - lin) < 0.05 * np.linalg.norm(true),
          f"tilted, all four errors at once: linear prediction {np.round(lin, 2)} m vs exact {np.round(true, 2)} m")
    t = np.arange(0, 180, 0.5)
    E = np.array([persistent_errors(t, np.random.default_rng(i)) for i in range(400)])
    sd = np.degrees(E.std((0, 1)))
    check(np.allclose(sd, [0.5, 0.5, 2.0], rtol=0.08), f"persistent error has the same size as the simulator's: {np.round(sd, 2)} deg")
    c = np.corrcoef(E[:, 0, 0], E[:, 20, 0])[0, 1]
    check(0.85 < c < 0.98, f"and persists: correlation over 10 s is {c:.2f}")
    filter_checks()
    print("ATTITUDE CHECKS PASSED")


if __name__ == "__main__":
    main()
