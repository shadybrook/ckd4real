"""Motion from camera, gyro and accelerometer: pic_odo.py extended (results/motion/MARKS.md). The gyro turns and the accelerometer drives a position, speed and attitude; two pictures, one now and one before, give the way between them (Pair, below), which corrects the speed in an error-state filter. Pairs of pictures only: no point is followed over more than two, no earlier camera position is kept in the state (patent US9766074).
It says itself when it is lost: speed not known well enough, or the pictures contradict gyro and accelerometer several times in a row. Meanwhile it goes on with gyro and accelerometer and says how wrong it may be (sigma).
What goes in: pictures, gyro, accelerometer, barometer, compass, the terrain map's height below the position the navigator believes. Nothing true, except as today's version has it too: heading and tilt at the start are those of the attitude system, speed at the start from GNSS.

State (error, 1 sigma at the start in START): 0 position, 3 speed, 6 attitude (world axes), 9 gyro offset, 12 accelerometer offset, 15 camera delay, 16 scale (height error), 17 compass error, the part that wanders, 18 pointing error of the picture before, 20 of the picture now, 22 compass error, the part that stays."""
import math

import cv2
import numpy as np

import pic_odo as po
from realism import _rot
from trajectory import G

DEG, N = math.pi / 180, 23
START = dict(pos=(0.01, 0.01, 1.0), vel=0.2, tilt=0.5 * DEG, yaw=0.2 * DEG, gyro=2.5 * DEG / 60, acc=0.03, delay=0.015, scale=0.032, compass=2.0 * DEG)    # scale: the barometer in hard weather, 1.5 m off and drifting by 4 m to and fro (sigma 2.8 m), over 100 m of height
DELAY_S = 0.025                                                                  # first guess of the camera's delay (small cameras: 5 to 50 ms); the rest is estimated. With 12 +- 12 ms, two flights with 44 and 49 ms refused good pictures and ran away (2026-12-28)
NOISE = dict(gyro=0.014 * DEG, acc=0.018, gyro_walk=np.array([6e-3, 6e-3, 2e-3]) * DEG, acc_walk=2e-3)    # per sqrt(Hz), per sqrt(s); the accelerometer with shaking (imu.py); the gyro's offset moves with the speed, since the air's push of up to 0.3 g works on it (0.1 deg/s per g)
SCALE_S, COMPASS_S = 120.0, 60.0                                                 # how long height error and the wandering half (of the variance) of the compass error persist, as attitude.persistent_errors has it; the other half stays
POINT, FIT_M, BARO_M, YAW_M = 0.0008, 0.1, 0.3, 0.7 * DEG                       # pointing of a picture (rad: shaking, jitter), noise of a pair (m), of the barometer (m), of the compass, fresh each time
ROUGH, FOLLOW = 9.0, 0.1                                                         # the noise of a pair follows how far the pairs really miss (shaking, bad light, few points): variance up to so many times POINT and FIT_M, never less; how fast
GATE, WRONG, OFTEN, LOST_MPS = 13.8, 4, 0.25, 0.35                               # chi-square of a pair (99.9 %); pairs refused in a row, or share of the last 20, until it says lost; 1 sigma of the speed above which it says lost
FASTEST = 35.0                                                                   # m/s over the ground; no flight can be faster, whatever the pictures say: 30 deg of tilt against a drag of 0.3 /s are 18.9 m/s through the air, 12 m/s of wind, 3 sigma of gusts 3.6 m/s
J2 = np.array([[0.0, -1.0], [1.0, 0.0]])


def cross(a):
    return np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0.0]])


class Pair(po.PictureOdometry):
    """pic_odo.PictureOdometry between two given pictures, with one difference: every point stands on the terrain map at its own height, and in the second picture it is as much lower as the camera has climbed. The original takes the ground as flat, at the height below
    the drone, and looks that height up anew for each picture: a drone that flies tilted over a rise of 1 m then seems to move by up to 0.3 m."""

    def between(self, a, ra, za, g, r, climb, guess, ground):
        """a, g: pictures before and now; ra, r: attitudes; za: height of the camera then; climb: since then; guess: way expected (2); ground(dx, dy): map height there, metres from the place of picture a. Way (2) or None."""
        K, L, d, n, share = po.LK, po.LEAST, None, 0, 0.0; p = self.corners(a); c = self.cam; edge = lambda q: (q > 2).all(1) & (q[:, 0] < g.shape[1] - 3) & (q[:, 1] < g.shape[0] - 3); self.dirt *= po.FADE
        if len(p) >= L:
            w = self.rays(p, ra); k = w[:, 2] < -0.2; p, w = p[k], w[k]; h = np.full(len(p), za - float(ground(np.zeros(1), np.zeros(1))[0]))
            for _ in range(3):
                h = za - ground(*(w[:, :2] * (h / -w[:, 2])[:, None]).T)
            A = w[:, :2] * (h / -w[:, 2])[:, None]; x = np.c_[A - guess, -h - climb] @ (r @ po.R_BC); q0 = np.stack([x[:, 0] / x[:, 2] * c.fx + c.cx, x[:, 1] / x[:, 2] * c.fy + c.cy], 1).astype(np.float32); k = (x[:, 2] > 1) & edge(q0); p, A, h, q0 = p[k].astype(np.float32), A[k], h[k], q0[k]
            if len(p) >= L:
                q, s, _ = cv2.calcOpticalFlowPyrLK(a, g, p[:, None], q0[:, None].copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **K); b, s2, _ = cv2.calcOpticalFlowPyrLK(g, a, q, p[:, None].copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **K)
                q = q[:, 0]; stay = (s[:, 0] > 0) & (np.hypot(*(q - p).T) < po.STILL_PX) & (np.hypot(*(q0 - p).T) > po.MOVED_PX)
                for x, y in p[stay]:
                    cv2.circle(self.dirt, (int(x), int(y)), po.SPOT_PX, 1.0, -1)
                w = self.rays(q, r); ok = ~stay & (s[:, 0] > 0) & (s2[:, 0] > 0) & (np.hypot(*(b[:, 0] - p).T) < po.BACK_PX) & edge(q) & (w[:, 2] < -0.2)
                if ok.sum() >= L:
                    B = w[ok, :2] * ((h[ok] + climb) / -w[ok, 2])[:, None]; M, e = cv2.estimateAffinePartial2D(B.astype(np.float32), A[ok].astype(np.float32), method=cv2.RANSAC, ransacReprojThreshold=po.FIT_PX * float(np.median(h)) / c.fx, maxIters=1000, confidence=0.999, refineIters=10)
                    if M is not None:
                        n = int(e.sum()); share = n / max(len(p) - int(stay.sum()), 1); d = M[:, 2].astype(float) if n >= L and share >= po.SHARE and abs(math.hypot(M[0, 0], M[1, 0]) - 1) < 0.1 else None
        self.log.append((n, share)); return d


class Motion:
    def __init__(self, cam, pos, vel, r, start=None):
        s = dict(START, **(start or {})); self.eye = Pair(cam); self.p, self.v, self.r = np.array(pos, float), np.array(vel, float), np.array(r, float); self.bg, self.ba, self.delay, self.scale, self.compass, self.stays = np.zeros(3), np.zeros(3), DELAY_S, 0.0, 0.0, 0.0
        self.P = np.diag(np.r_[s["pos"], [s["vel"]] * 3, s["tilt"], s["tilt"], s["yaw"], [s["gyro"]] * 3, [s["acc"]] * 3, s["delay"], s["scale"], s["compass"] / math.sqrt(2), [0.0] * 4, s["compass"] / math.sqrt(2)] ** 2); self.way, self.since, self.turn = np.zeros(3), 0.0, np.zeros(3); self.old, self.refused, self.log, self.e, self.rough, self.last = None, 0, [], np.zeros(4), 1.0, []; self.restarts = 0
        if s.get("by_compass"):                                                  # the heading at the start is the compass's: the same error in both, so the compass says nothing new about it
            c = s["compass"] ** 2; self.P[8, 8] = c; self.P[8, [17, 22]] = self.P[[17, 22], 8] = -c / 2

    def imu(self, turn, push, dt):
        """turn, push: turning (rad) and change of speed without gravity (m/s) over dt, body axes."""
        a = self.r @ (push - self.ba * dt); v = self.v + a - [0, 0, G * dt]; self.way = self.way + (self.v + v) / 2 * dt; self.p = self.p + (self.v + v) / 2 * dt; self.v = v; w = turn - self.bg * dt; self.turn = self.r @ w / dt
        F = np.eye(N); F[0:3, 3:6] = np.eye(3) * dt; F[3:6, 6:9] = -cross(a); F[3:6, 12:15] = -self.r * dt; F[6:9, 9:12] = -self.r * dt; F[16, 16], F[17, 17] = math.exp(-dt / SCALE_S), math.exp(-dt / COMPASS_S); self.scale *= F[16, 16]; self.compass *= F[17, 17]
        q = np.zeros(N); q[3:6], q[6:9], q[9:12], q[12:15] = NOISE["acc"] ** 2 * dt, NOISE["gyro"] ** 2 * dt, NOISE["gyro_walk"] ** 2 * dt, NOISE["acc_walk"] ** 2 * dt; q[16], q[17] = START["scale"] ** 2 * 2 * dt / SCALE_S, START["compass"] ** 2 * dt / COMPASS_S
        self.P = F @ self.P @ F.T; self.P[np.diag_indices(N)] += q; self.r = self.r @ _rot(w); self.since += dt
        if math.hypot(*self.v[:2]) > FASTEST:
            self.restart()

    def restart(self):
        """The speed is impossible, so speed and tilt are wrong and what the pictures agreed with was too: begin again from standing still, tilt open, no picture before. Lost until most of 20 new pairs fit."""
        tilt = _rot(np.cross(self.r[:, 2], [0, 0, 1.0])); i = [3, 4, 5, 6, 7, 18, 19, 20, 21]; self.v = np.zeros(3); self.r = tilt @ self.r; self.P[i] = 0; self.P[:, i] = 0; self.P[i[:5], i[:5]] = np.r_[[FASTEST / 2] * 2, 2.0, [10 * DEG] * 2] ** 2; self.old, self.way, self.since, self.refused, self.last, self.restarts = None, np.zeros(3), 0.0, 0, [True] * 20, self.restarts + 1

    def correct(self, H, y, R, gate=math.inf):
        S = H @ self.P @ H.T + R; k = np.linalg.solve(S, H @ self.P).T; self.miss = float(y @ np.linalg.solve(S, y))
        if self.miss > gate:
            return False
        k[16] = 0                                                                # the scale is only reckoned with, not estimated: the sensors hardly show it, and in hard weather the estimate crept to the wrong side (+1.4 % where -1.5 % was right, 9 flights of 2026-12-28)
        x = k @ y; A = np.eye(N) - k @ H; self.P = A @ self.P @ A.T + k @ R @ k.T; self.p += x[0:3]; self.v += x[3:6]; self.r = _rot(x[6:9]) @ self.r; self.bg += x[9:12]; self.ba += x[12:15]; self.delay += x[15]; self.scale += x[16]; self.compass += x[17]; self.stays += x[22]; self.e = self.e + x[18:22]
        if self.old:                                                             # the picture before was seen with the same tilt and height error: it is corrected with the rest, or each correction would look like a movement
            i, r, z, w = self.old; self.old = (i, _rot(x[6:9]) @ r, z + x[2], w)
        return True

    def height(self, z):
        H = np.zeros((1, N)); H[0, 2] = 1; self.correct(H, np.array([z - self.p[2]]), np.eye(1) * BARO_M ** 2)

    def heading(self, yaw):
        """yaw: of the compass, rad. Its error lasts, so it can only hold back the slow turning of the gyro."""
        mine = math.atan2(self.r[1, 0], self.r[0, 0]) + self.compass + self.stays; H = np.zeros((1, N)); H[0, [8, 17, 22]] = 1; self.correct(H, np.array([(yaw - mine + math.pi) % (2 * math.pi) - math.pi]), np.eye(1) * YAW_M ** 2, 15.0)

    def picture(self, img, ground):
        """img: grey picture taken now, less the camera's delay; ground(dx, dy): height of the terrain map, metres east and north from where the navigator believes to be. True if it corrected the speed."""
        g = img if img.dtype == np.uint8 else (np.clip(img, 0, 1) * 255).astype(np.uint8); h = self.p[2] - float(ground(np.zeros(1), np.zeros(1))[0]); r = _rot(-self.turn * self.delay) @ self.r; old, self.old = self.old, (g, r, self.p[2], self.turn.copy()); dt, self.since = self.since, 0.0; way, self.way = self.way, np.zeros(3)
        if old is None:
            self.P[18:20, 18:20] = np.eye(2) * (POINT * h) ** 2 * self.rough; return False
        guess = way[:2] * (1 - self.scale); d = self.eye.between(*old[:3], g, r, self.p[2] - old[2], guess, lambda x, y: ground(x - way[0], y - way[1])); self.P[20:22, :] = 0; self.P[:, 20:22] = 0; self.P[20:22, 20:22] = np.eye(2) * (POINT * h) ** 2 * self.rough; self.e[2:] = 0; good = False
        if d is not None:
            # the weights come from the way expected, not from the way measured: with its own noise in them the scale would creep in one direction
            S = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0]]); H = np.zeros((2, N)); H[:, 3:5] = np.eye(2) * dt; H[:, 8] = -J2 @ guess; H[:, 9:12] = -h * dt * S @ self.r; H[:, 15] = -h * S @ (self.turn - old[3]); H[:, 16] = -way[:2]; H[:, 18:20] = -np.eye(2); H[:, 20:22] = np.eye(2)
            good = self.correct(H, d - guess + self.e[:2], np.eye(2) * FIT_M ** 2 * self.rough, GATE); self.last = self.last[-19:] + [not good]; self.rough = min(ROUGH, max(1.0, self.rough * math.exp(FOLLOW * (min(self.miss / 2, 4.0) - 1))))
        self.refused = 0 if good else self.refused + (d is not None); self.e[:2] = self.e[2:]; self.P[18:20] = self.P[20:22]; self.P[:, 18:20] = self.P[:, 20:22]; self.P[20:22] = 0; self.P[:, 20:22] = 0; self.log.append((d is not None, good, self.sigma())); return good

    def sigma(self):
        """1 sigma of the speed over the ground, m/s, apart from what a constant heading and scale error do to it: those turn and stretch the whole way, the navigator estimates them, and they are told separately (doubt)."""
        i, j = [3, 4], [8, 16]; C = self.P[np.ix_(i, j)]; return math.sqrt(max(0.0, float(np.linalg.eigvalsh(self.P[3:5, 3:5] - C @ np.linalg.solve(self.P[np.ix_(j, j)], C.T)).max())))

    def doubt(self):
        """1 sigma of heading (rad), scale and speed (m/s), as the filter has them now."""
        return math.sqrt(self.P[8, 8]), math.sqrt(self.P[16, 16]), self.sigma()

    @property
    def lost(self):
        return self.sigma() > LOST_MPS or self.refused >= WRONG or sum(self.last) >= OFTEN * 20
