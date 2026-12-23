"""The corrected velocity for PX4 (flight.Flight.follow), without PX4: a vehicle moves anyhow, VIO has a constant error, the lock measures the true movement. Run: python test_follow.py"""
import math
from types import SimpleNamespace

import numpy as np

import flight
from ground_lock import GroundLock, LockConfig


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def hover(bias, seconds, seen=lambda t: True, restart=None, noise=0.15, seed=0, learned=None):
    """25 Hz velocity, 2 Hz frames as in flight.py. Returns per frame: gap between what PX4 was told and the truth (m), correction (m/s), and the object."""
    rng = np.random.default_rng(seed); F = flight.Flight.__new__(flight.Flight); L = GroundLock(LockConfig()); L.starts = 1
    F.lock, F.phase, F.v_off, F.v_next, F.sent_xy, F.lock_xy, F.follow_start = L, "hold", np.zeros(2), np.zeros(2), np.zeros(2), np.zeros(2), None
    if learned is not None:
        L.diff, L.locked_s = np.array(learned) * 100.0, 100.0
    true, told, meas, G, V, b = np.zeros(2), np.zeros(2), np.zeros(2), [], [], np.array(bias)
    for i in range(int(2 * seconds)):
        t, before = i / 2, true.copy()
        for _ in range(12):                                                     # the vehicle is pushed about by gusts, up to 1 m/s
            v = np.array([math.sin(0.7 * t + 0.3), math.cos(0.4 * t)]) * 0.5
            s = v + b - F.v_off + rng.normal(0, 0.1, 2)
            true, told, F.sent_xy = true + v / 24, told + s / 24, F.sent_xy + s / 24
        lk, new = bool(seen(t)), true + rng.normal(0, noise, 2)
        if restart == t:
            L.starts += 1
        step = new - meas if lk else true - before + (b - L.vio_error()) * 0.5 + rng.normal(0, 0.05, 2)
        meas = new if lk else meas + step
        if lk:
            L.diff, L.locked_s = L.diff + b * 0.5, L.locked_s + 0.5
        F.odo_step = [None, 0.5, step, lk]; F.follow(lk)
        G.append(float(np.hypot(*(told - true)))); V.append(F.v_off.copy())
    return np.array(G), np.array(V), F


def main():
    for b in ((0.2, 0.0), (-0.1, 0.17), (0.0, 0.0)):
        g, v, _ = hover(b, 300); m = float(np.hypot(*b))
        check(g.max() < m * flight.FOLLOW_S + 0.5 and g[200:].max() < 0.6, f"VIO error {m:.2f} m/s, 5 min: PX4 is never told more than {g.max():.2f} m wrong (raw: {300 * m:.0f} m), {g[200:].max():.2f} m once the error is known")
        check(np.abs(v[200:].mean(0) - b).max() < 0.01, f"and the correction settles at the error: {v[200:].mean(0).round(3).tolist()}")
    g, v, _ = hover((0.2, 0.0), 300, seen=lambda t: False)
    check(np.all(v == 0) and 55 < g[-1] < 65, f"no lock: velocity as it is, {g[-1]:.0f} m as today")
    g, v, _ = hover((0.2, 0.0), 300, seen=lambda t: not 100 < t < 160)
    check(g.max() < 1.5, f"lock lost from 100 to 160 s, after the error was measured: at most {g.max():.2f} m")
    g, v, _ = hover((0.2, 0.0), 300, seen=lambda t: not 20 < t < 50)
    check(g[-1] < 0.6, f"lock lost from 20 to 50 s, before it was measured: {g.max():.1f} m on the way, back to {g[-1]:.2f} m when the lock returns")
    g, v, _ = hover((0.2, 0.0), 200, restart=100.0)
    check(g.max() < 1.6 and np.abs(np.diff(v, axis=0)).max() < 0.25, f"lock starts again from a new picture: no jump, at most {g.max():.2f} m")
    g, v, F = hover((3.0, 0.0), 60)
    check(np.hypot(*v.T).max() <= flight.FOLLOW_MAX_MPS + 0.301, "a broken VIO (3 m/s): the correction stays within its limit")
    _, _, F = hover((0.2, 0.0), 120); F.phase = "survey"; F.lock.reset(); F.odo_step = [None, 0.5, np.zeros(2), False]; F.follow(False); F.follow(False)
    check(np.allclose(F.v_off, (0.2, 0.0), atol=1e-6) and not F.sent_xy.any(), "moving again: exactly the measured error is taken off")
    print("FOLLOW CHECKS PASSED")


if __name__ == "__main__":
    main()
