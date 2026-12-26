"""Odometry out of the pictures the drone really sees, instead of a formula. Corner points of one picture are found again in the next (0.5 s later) with a check backwards; the gyro says where to look; each point is put on the ground with the height the drone believes
(barometer minus terrain map); one motion is fitted to all of them with RANSAC. It says "lost" itself when too few points agree. Nothing true goes in: fog, blur, drops on the lens, water, wrong height and camera delay act on it as they would on a real one.
What it is not: no accelerometer, no triangulation, 2 pictures a second. A real visual-inertial odometry at 20 a second should be better in clear air; it needs the same light and the same points."""
import cv2
import numpy as np

from frames import R_BC

CELL_PX, PER_CELL, BACK_PX, FIT_PX, LEAST, SHARE = 80, 4, 0.7, 2.0, 30, 0.2     # LEAST and SHARE from the practice blocks VER-1, -2, -4 (pic_odo_bench.py): above them the largest error of a step was 1.2 m of 4 to 6 m, below them up to 6.8 m
STILL_PX, MOVED_PX, SPOT_PX, FADE = 1.0, 4.0, 10, 0.9                            # a point that stays in the picture (px) while the ground should have moved this much is dirt on the lens; its spot is left out until it fades
LK = dict(winSize=(21, 21), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03))


class PictureOdometry:
    def __init__(self, cam):
        self.cam, self.prev, self.v, self.log = cam, None, np.zeros(2), []; self.dirt = np.zeros((cam.height, cam.width), np.float32)

    def rays(self, p, r):
        c = self.cam; return np.stack([(p[:, 0] - c.cx) / c.fx, (p[:, 1] - c.cy) / c.fy, np.ones(len(p))], 1) @ (r @ R_BC).T

    def corners(self, g):
        clean = (self.dirt < 0.5).astype(np.uint8); P = [q[:, 0] + [j, i] for i in range(0, g.shape[0], CELL_PX) for j in range(0, g.shape[1], CELL_PX) if (q := cv2.goodFeaturesToTrack(g[i:i + CELL_PX, j:j + CELL_PX], PER_CELL, 0.05, 10, mask=clean[i:i + CELL_PX, j:j + CELL_PX])) is not None]
        return np.concatenate(P).astype(np.float32) if P else np.zeros((0, 2), np.float32)

    def step(self, img, r, h):
        """img: grey picture; r: body to world as gyro and compass have it; h: believed height above the ground, m. Returns the way since the last picture (metres east, north), or None: lost."""
        g = img if img.dtype == np.uint8 else (np.clip(img, 0, 1) * 255).astype(np.uint8); old, self.prev = self.prev, (g, r, h)
        if old is None:
            return np.zeros(2)
        a, ra, ha = old; p = self.corners(a); d, n, share = None, 0, 0.0
        if len(p) >= LEAST:
            w = self.rays(p, ra); down = w[:, 2] < -0.2; p, w = p[down], w[down]; A = w[:, :2] * (ha / -w[:, 2:]); x = np.c_[A - self.v, np.full(len(A), -h)] @ (r @ R_BC); front = x[:, 2] > 1; p, A, x = p[front], A[front], x[front]
            q0 = np.stack([x[:, 0] / x[:, 2] * self.cam.fx + self.cam.cx, x[:, 1] / x[:, 2] * self.cam.fy + self.cam.cy], 1).astype(np.float32); inside = (q0 > 2).all(1) & (q0[:, 0] < g.shape[1] - 3) & (q0[:, 1] < g.shape[0] - 3); p, A, q0 = p[inside].astype(np.float32), A[inside], q0[inside]
            if len(p) >= LEAST:
                q, s, _ = cv2.calcOpticalFlowPyrLK(a, g, p[:, None], q0[:, None].copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **LK); b, s2, _ = cv2.calcOpticalFlowPyrLK(g, a, q, p[:, None].copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **LK)
                q = q[:, 0]; stay = (s[:, 0] > 0) & (np.hypot(*(q - p).T) < STILL_PX) & (np.hypot(*(q0 - p).T) > MOVED_PX); self.dirt *= FADE
                for x, y in p[stay]:
                    cv2.circle(self.dirt, (int(x), int(y)), SPOT_PX, 1.0, -1)
                ok = ~stay & (s[:, 0] > 0) & (s2[:, 0] > 0) & (np.hypot(*(b[:, 0] - p).T) < BACK_PX) & (q > 2).all(1) & (q[:, 0] < g.shape[1] - 3) & (q[:, 1] < g.shape[0] - 3); w = self.rays(q, r); ok &= w[:, 2] < -0.2
                if ok.sum() >= LEAST:
                    B = w[ok, :2] * (h / -w[ok, 2:]); M, e = cv2.estimateAffinePartial2D(B.astype(np.float32), A[ok].astype(np.float32), method=cv2.RANSAC, ransacReprojThreshold=FIT_PX * h / self.cam.fx, maxIters=1000, confidence=0.999, refineIters=10)
                    if M is not None:
                        n = int(e.sum()); share = n / max(len(p) - int(stay.sum()), 1); grow = float(np.hypot(M[0, 0], M[1, 0])); d = M[:, 2] if n >= LEAST and share >= SHARE and abs(grow - 1) < 0.1 else None
        self.v = self.v if d is None else np.asarray(d, float); self.log.append((n, share)); return None if d is None else self.v
