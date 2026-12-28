"""Tests of imu.py and vio.py without pictures from outside: python test_vio.py"""
import math

import cv2
import numpy as np

import imu
import realism
import vio
from frames import Camera, rot_x
from trajectory import LoopParams

CAM = Camera(); LOOP = realism.WeatherLoop(LoopParams(), dict(realism.SPEC, wind_mps=6.0), 3); T, P, V, R, TURN, PUSH = imu.perfect(LOOP, 40.0)


def fly(m, turn, push, n=None):
    X = [m.p.copy()]
    for a, b in zip(turn[:n], push[:n]):
        m.imu(a, b, 0.01); X.append(m.p.copy())
    return np.array(X)


def test_perfect_sensors_return_the_path():
    m = vio.Motion(CAM, P[0], V[0], R[0]); X = fly(m, TURN, PUSH); assert np.abs(X - P).max() < 0.05, np.abs(X - P).max(); assert np.abs(m.r - R[-1]).max() < 1e-9


def test_drift_without_pictures_as_computed():
    """0.5 deg of tilt error and nothing else: g sin(tilt) t^2 / 2, for 15 m that is 18.7 s."""
    m = vio.Motion(CAM, P[0], V[0], rot_x(math.radians(0.5)) @ R[0]); X = fly(m, TURN, PUSH, 1870); d = float(np.hypot(*(X[-1] - P[1870])[:2])); assert abs(d - 9.81 * math.radians(0.5) * 18.7 ** 2 / 2) < 1.0, d


def test_says_how_wrong_it_may_be():
    """Many flights with the chip's errors, 15 s without a picture: the speed is as far off as the filter says (share within 95 % of its own circle), and it reports the loss."""
    inside, n = 0, 60
    for k in range(n):
        g = np.random.default_rng(k); a, b = imu.measured(TURN[:1500], PUSH[:1500], 0.5, g); s = vio.START; m = vio.Motion(CAM, P[0], V[0] + g.normal(0, s["vel"], 3), vio._rot(g.normal(0, [s["tilt"], s["tilt"], s["yaw"]])) @ R[0]); fly(m, a, b); e = (m.v - V[1500])[:2]; inside += float(e @ np.linalg.solve(m.P[3:5, 3:5], e)) < 5.99; assert m.lost
    assert inside / n > 0.85, inside / n


globals_path = lambda: (P, V, R, TURN, PUSH)
GROUND = cv2.GaussianBlur(np.random.default_rng(1).uniform(0, 1, (2200, 2200)).astype(np.float32), (0, 0), 2.0); GROUND = (np.clip((GROUND - GROUND.mean()) / GROUND.std() * 0.2 + 0.5, 0, 1) * 255).astype(np.uint8)      # flat ground, 0.5 m a pixel, 1100 m wide


def shoot(p, r):
    u, v = np.meshgrid(np.arange(CAM.width, dtype=float), np.arange(CAM.height, dtype=float)); d = CAM.rays_world(r, u, v); s = p[2] / -d[..., 2]; return cv2.remap(GROUND, ((p[0] + s * d[..., 0]) / 0.5).astype(np.float32), ((1100 - p[1] - s * d[..., 1]) / 0.5).astype(np.float32), cv2.INTER_LINEAR)


def with_pictures(dark=(999, 999), noise=True, seconds=20, wrong=None, path=None, compass=None, late=0.012):
    P, V, R, TURN, PUSH = path or globals_path(); g = np.random.default_rng(4); a, b = imu.measured(TURN, PUSH, 0.5, g) if noise else (TURN, PUSH); m = vio.Motion(CAM, P[0], V[0], R[0]); out = []
    for i in range(seconds * 100):
        if compass is not None and i % 50 == 0:
            m.heading(math.atan2(R[i][1, 0], R[i][0, 0]) + compass)
        if i % 25 == 0:
            x = i / 100; c, _, r = LOOP.state(max(x - late, 0)); img = shoot(c + (wrong(x) if wrong else 0), r); m.height(P[i, 2]); m.picture(np.full_like(img, 90) if dark[0] <= x < dark[1] else img, lambda x, y: 0 * x); out.append((x, *(m.p - P[i])[:2], *(m.v - V[i])[:2], m.sigma(), m.lost))
        m.imu(a[i], b[i], 0.01)
    return np.array(out, float), m


def test_pictures_hold_the_speed():
    o, m = with_pictures(); assert not o[:, 6].any(); assert np.hypot(o[20:, 3], o[20:, 4]).max() < 0.5, np.hypot(o[20:, 3], o[20:, 4]).max(); assert np.hypot(*o[-1, 1:3]) < 3.0, o[-1]


def test_two_and_a_half_minutes_do_not_turn_or_shrink_the_way():
    """Both happened on 2026-12-28 and no clip of 20 s showed it: the heading ran off by 8 to 12 deg (the gyro's offset moves with the speed), the scale by 5 % (measured way in its own weights). The compass is 1.1 deg wrong, as in a flight; without it nothing holds the heading (6.7 deg after 150 s on 2026-12-28, the filter's own sigma then 5.3)."""
    o, m = with_pictures(seconds=150, path=imu.perfect(LOOP, 150.0)[1:], compass=0.02); r = LOOP.state(150.0)[2]; turn = math.degrees(math.atan2(m.r[1, 0], m.r[0, 0]) - math.atan2(r[1, 0], r[0, 0])); assert abs((turn + 180) % 360 - 180) < min(3, 2 * math.degrees(math.sqrt(m.P[8, 8]))), turn; assert abs(m.scale) < 0.03, m.scale; assert np.hypot(o[20:, 3], o[20:, 4]).max() < 0.8, np.hypot(o[20:, 3], o[20:, 4]).max()


def test_a_camera_that_is_very_late_is_not_refused():
    """49 ms, as in a hard flight of 2026-12-28 in which the filter, starting from 12 +- 12 ms, refused more than half of the good pairs."""
    o, m = with_pictures(late=0.049, seconds=40, path=imu.perfect(LOOP, 40.0)[1:], compass=0.02); assert not o[:, 6].any(), o[o[:, 6] > 0, 0]; assert np.mean([not g for d, g, _ in m.log if d]) < 0.05; assert abs(m.delay - 0.049) < 0.01, m.delay; assert np.hypot(o[20:, 3], o[20:, 4]).max() < 0.8, np.hypot(o[20:, 3], o[20:, 4]).max()


def test_a_loss_is_reported_and_ends():
    o, m = with_pictures(dark=(6, 17), seconds=20); lost = o[:, 6] > 0; assert not lost[o[:, 0] < 6].any(); assert lost[(o[:, 0] > 16) & (o[:, 0] < 17)].all(), o[lost][:1]; assert not lost[o[:, 0] > 18].any()


def test_an_impossible_speed_is_lost_and_not_kept():
    """Whatever it believes: at more than 35 m/s it says lost at once, begins again and finds the speed back from the pictures."""
    P, V, R, TURN, PUSH = path = imu.perfect(LOOP, 40.0)[1:]; m = vio.Motion(CAM, P[0], V[0] + [36.0, 0, 0], R[0]); said = []; miss = []
    for i in range(4000):
        if i % 50 == 0:
            m.heading(math.atan2(R[i][1, 0], R[i][0, 0]))
        if i % 25 == 0:
            c, _, r = LOOP.state(max(i / 100 - 0.012, 0)); m.height(P[i, 2]); m.picture(shoot(c, r), lambda x, y: 0 * x); said.append(m.lost); miss.append(np.hypot(*(m.v - V[i])[:2]))
        m.imu(TURN[i], PUSH[i], 0.01); assert np.hypot(*m.v[:2]) <= vio.FASTEST
    assert m.restarts == 1 and all(said[1:12]), said[:20]; assert not any(said[80:]) and max(miss[80:]) < 0.8, (said[80:], miss[80:])


def test_pictures_that_contradict_the_gyro_and_accelerometer_are_not_believed():
    """The ground seems to slide away at 6 m/s from second 6 (another picture source, moving water): refused, and reported within a second."""
    o, m = with_pictures(wrong=lambda x: np.array([6.0 * max(0, x - 6), 0, 0]), seconds=9); assert o[(o[:, 0] > 7), 6].all()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n, flush=True)
