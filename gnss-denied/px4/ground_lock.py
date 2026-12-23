"""Ground lock: in a hover, measure our own motion against our own stored images instead of adding up VIO increments.

Every image is laid onto a level plane at the estimated height (IMU attitude, barometer) and matched against a stored one ("key") from the
same hover: first one large patch, then many small ones across the frame. A tilt error shifts the whole picture like a movement, but also
distorts it towards the edges; from the small patches a least-squares fit separates the two (6 unknowns: 2 movement, 3 rotation, 1 height,
each held by a prior). The result does not grow with time, and no map is involved, so a wrong map match cannot influence it. While the
match is clear it replaces the VIO increments; otherwise VIO is used as before and the lock is tried again. Onboard quantities only.
The difference between VIO and the lock over a hover is VIO's own velocity error, measured without the map; after learn_s seconds of hover it is
taken off VIO's increments, for the past as well (flight.renavigate; assumption: it stays the same when the vehicle moves again; anchors and Skeptic guard against the case that not).
Marks and known limits (our simulated ground never moves): results/ground_lock/PASS_MARKS.md.
"""
import math
from dataclasses import dataclass, replace

import cv2
import numpy as np

from frames import Camera


@dataclass(frozen=True)
class LockConfig:
    """Lengths are for 100 m above ground; from there on up they grow with the height, so the picture always covers the frame."""
    res_m: float = 0.25
    size_m: float = 110.0           # stored and current picture
    patch_m: float = 44.0           # large patch
    window_m: float = 3.0           # search radius around the prediction, grows while unlocked
    window_growth_mps: float = 0.4
    window_max_m: float = 8.0
    min_ncc: float = 0.6
    min_ratio: float = 2.0          # unexplained part (1 - ncc) at the best place exclusion_m or more away, over that at the peak: a broad peak on a field is fine, a second equal one is not
    exclusion_m: float = 2.0
    min_std: float = 1.0            # contrast of the patch after the high-pass, grey levels
    highpass_m: float = 4.0
    small_m: float = 14.0           # small patches, their spacing and search radius
    small_step_m: float = 12.0
    small_window_m: float = 2.0
    small_sigma_m: float = 0.15     # assumed error of one small match
    min_small: int = 12
    max_fit_m: float = 0.4          # median misfit of the small patches: true matches stay under 0.25, unrelated images over 0.6
    tilt_deg: float = 0.7           # priors: how far the IMU attitude and height errors may have moved since the key
    yaw_deg: float = 2.8
    height_m: float = 1.5
    new_key_m: float = 8.0          # further than this from every key: store a new one
    max_keys: int = 12
    learn_s: float = 60.0
    learn_max_mps: float = 0.3      # a larger difference is a fault, not a drift: nothing is taken off
    restart_s: float = 10.0         # unlocked this long: start again from here (what VIO drifted meanwhile stays)


SCALED = ("res_m", "size_m", "patch_m", "window_m", "window_max_m", "exclusion_m", "highpass_m", "small_m", "small_step_m", "small_window_m", "small_sigma_m", "max_fit_m")


def turn(w):
    return cv2.Rodrigues(np.asarray(w, float).reshape(3, 1))[0]


class GroundLock:
    def __init__(self, cfg=LockConfig()):
        self.base = self.c = cfg; self.cam = Camera()
        self.diff, self.locked_s = np.zeros(2), 0.0                             # VIO minus lock, and over how long; kept from hover to hover
        self.open = [np.zeros(2), 0.0]                                          # the same since the last locked frame: counts once the lock is back
        self.reset()

    def reset(self):
        self.open = [np.zeros(2), 0.0]
        self.keys, self.d, self.unlocked_s, self.t, self.ratio, self.small = [], np.zeros(2), 0.0, None, 0.0, 0     # d: displacement since the hover began, map axes
        self.starts, self.w, self.dh = 0, np.zeros(3), 0.0                                      # rotation and height correction that make the images consistent with the first key

    def _picture(self, img, r, height, centre, psi):
        """Picture of the level plane, axes turned by psi, centred on a point given relative to the camera's nadir."""
        n = 2 * int(self.c.size_m / self.c.res_m / 2)
        a = (np.arange(n, dtype=np.float32) - (n - 1) / 2) * self.c.res_m
        u, v = np.meshgrid(a, a); c, s = math.cos(psi), math.sin(psi)
        p = np.stack([centre[0] + c * u - s * v, centre[1] + s * u + c * v, np.zeros_like(u)], -1).astype(np.float32)
        x, y, depth = self.cam.project(np.array([0, 0, height], np.float32), r.astype(np.float32), p)
        ok = (depth > 0) & (x >= 0) & (x <= self.cam.width - 1) & (y >= 0) & (y <= self.cam.height - 1)
        q = cv2.remap(img.astype(np.float32), x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return q - cv2.GaussianBlur(q, (0, 0), self.c.highpass_m / self.c.res_m), ok

    def _ray(self, r, u):
        return self.cam.rays_world(r, np.array([[u]], np.float32), np.array([[self.cam.cy]], np.float32))[0, 0].astype(float)

    def _store(self, img, r, height):
        d, e = self._ray(r, self.cam.cx), self._ray(r, self.cam.width - 1.0)
        g, psi = d[:2] * height / -d[2], math.atan2(e[1], e[0])                  # grid along the image rows: most room to move
        q, ok = self._picture(img, r, height, g, psi)
        self.keys = (self.keys + [dict(img=q, ok=ok, g=g, psi=psi, d=self.d.copy())])[-self.c.max_keys:]

    def _find(self, key, q, ok, y, x, n, at, w):
        """Patch q[y:y+n, x:x+n] in the key near top-left `at` (x, y): (place with sub-pixels, ncc, ratio) or a reason."""
        res, t = self.c.res_m, q[y:y + n, x:x + n]
        if ok[y:y + n, x:x + n].mean() < 0.999:
            return "patch_outside_image"
        if t.std() < self.c.min_std:
            return "no_contrast"
        x0, y0 = np.round(at).astype(int) - w
        if min(x0, y0) < 0 or max(x0, y0) + 2 * w + n > len(key["img"]):
            return "outside_key"
        s = cv2.matchTemplate(key["img"][y0:y0 + 2 * w + n, x0:x0 + 2 * w + n], t, cv2.TM_CCOEFF_NORMED)
        i, j = np.unravel_index(int(np.argmax(s)), s.shape); best = float(s[i, j])
        if not (0 < i < s.shape[0] - 1 and 0 < j < s.shape[1] - 1):
            return "peak_at_edge"
        if key["ok"][y0 + i:y0 + i + n, x0 + j:x0 + j + n].mean() < 0.999:
            return "outside_key"
        yy, xx = np.ogrid[:s.shape[0], :s.shape[1]]
        far = (yy - i) ** 2 + (xx - j) ** 2 >= (min(self.c.exclusion_m / res, w - 1)) ** 2
        def sub(a, b, e):
            k = a - 2 * b + e
            return 0.0 if k >= 0 else 0.5 * (a - e) / k
        return np.array([x0 + j + sub(s[i, j - 1], best, s[i, j + 1]), y0 + i + sub(s[i - 1, j], best, s[i + 1, j])]), best, (1 - float(s[far].max())) / max(1 - best, 1e-6)

    def _match(self, key, img, r_est, height):
        """(displacement since the hover began, rotation, height correction) against one key, or a reason."""
        c, res = self.c, self.c.res_m
        r, h = turn(self.w) @ r_est, height + self.dh
        ax = self._ray(r, self.cam.cx); g = ax[:2] * h / -ax[2]
        q, ok = self._picture(img, r, h, g, key["psi"])
        N, n = len(q), 2 * int(c.patch_m / res / 2)
        rot = np.array([[math.cos(key["psi"]), math.sin(key["psi"])], [-math.sin(key["psi"]), math.cos(key["psi"])]])
        shift = rot @ (self.d - key["d"] + g - key["g"]) / res                   # where a pixel of the current picture lies in the key, minus its own place
        w = int(math.ceil(min(c.window_max_m, c.window_m + c.window_growth_mps * self.unlocked_s) / res)); o = (N - n) // 2
        m = self._find(key, q, ok, o, o, n, o + shift, w)
        if isinstance(m, str):
            return m
        self.ncc, self.ratio = m[1:]
        if self.ncc < c.min_ncc or self.ratio < c.min_ratio:
            return "unclear"
        shift = m[0] - o
        # small patches: the rest of the shift as a function of the place in the picture
        k, w, step = 2 * int(c.small_m / res / 2), int(c.small_window_m / res), int(c.small_step_m / res)
        A, b, W = [], [], []
        for y in range((N - k) // 2 % step, N - k, step):
            for x in range((N - k) // 2 % step, N - k, step):
                f = self._find(key, q, ok, y, x, k, np.array([x, y]) + shift, w)
                if isinstance(f, str) or f[1] < c.min_ncc or f[2] < c.min_ratio:
                    continue
                P = g + rot.T @ ((np.array([x, y]) + (k - 1) / 2 - (N - 1) / 2) * res)           # ground point relative to the nadir, map axes
                u = rot.T @ ((f[0] - np.array([x, y])) * res) + key["g"] - g + key["d"] - self.d      # measured minus predicted movement
                X, Y = P
                # d(point laid on the plane)/d(rotation, height) of the attitude used; the key's own is the reference
                J = np.array([[X * Y / h, -h - X * X / h, -Y, X / h], [h + Y * Y / h, -X * Y / h, X, Y / h]])
                A.append(np.hstack([np.eye(2), J])); b.append(u); W.append(f[0] * 0 + 1)
        self.small = len(b)
        if len(b) < c.min_small:
            return "few_small_patches"
        A, b = np.vstack(A), np.concatenate(b)
        prior = np.array([1e3, 1e3, *np.radians([c.tilt_deg, c.tilt_deg, c.yaw_deg]), c.height_m])
        mean = np.array([0, 0, *(-self.w), -self.dh])                           # the prior holds the total correction near zero, not the step
        z, wt = np.zeros(6), np.ones(len(b))
        for _ in range(5):                                                      # Huber weights: single wrong small matches lose their say
            S = np.diag(1 / prior ** 2) + (A * (wt / c.small_sigma_m ** 2)[:, None]).T @ A
            z = np.linalg.solve(S, mean / prior ** 2 + A.T @ (wt * b) / c.small_sigma_m ** 2)
            e = np.hypot(*(b - A @ z).reshape(-1, 2).T); wt = np.repeat(np.minimum(1, 2 * c.small_sigma_m / np.maximum(e, 1e-9)), 2)
        self.fit = float(np.median(e))
        if self.fit > c.max_fit_m:
            return "small_patches_disagree"
        return self.d + z[:2], z[2:5], z[5]

    def vio_error(self):
        """VIO's velocity error as measured in the hovers so far, m/s."""
        v = self.diff / max(self.locked_s, 1e-9)
        return v if self.locked_s >= self.base.learn_s and np.hypot(*v) <= self.base.learn_max_mps else np.zeros(2)

    def step(self, t, img, r_est, height, vio_step):
        """One frame in the hover, see _step. Keeps the books on VIO's error."""
        dt = 0.0 if self.t is None else t - self.t
        n = self.starts
        used, locked, why = self._step(t, img, r_est, height, vio_step - self.vio_error() * dt)
        self.open = [np.zeros(2), 0.0] if self.starts > n else [self.open[0] + vio_step - used, self.open[1] + dt]      # a new start: what VIO did before it was not measured
        if locked:
            self.diff, self.locked_s, self.open = self.diff + self.open[0], self.locked_s + self.open[1], [np.zeros(2), 0.0]
        return used, locked, why

    def _step(self, t, img, r_est, height, vio_step):
        """vio_step: VIO increment since the last call, map axes. Returns (increment to use, locked, reason)."""
        dt = 0.0 if self.t is None else t - self.t
        before, self.t = self.d.copy(), t
        self.d = self.d + vio_step
        self.unlocked_s += dt; self.ratio = self.ncc = self.fit = 0.0; self.small = 0
        why = "first_key"
        for key in sorted(self.keys, key=lambda k: np.hypot(*(k["d"] - self.d)))[:2]:
            m = self._match(key, img, r_est, height)
            if not isinstance(m, str):
                self.d, self.unlocked_s = m[0], 0.0
                self.w, self.dh = self.w + m[1], self.dh + m[2]
                if min(np.hypot(*(k["d"] - self.d)) for k in self.keys) > self.c.new_key_m:
                    self._store(img, turn(self.w) @ r_est, height + self.dh)
                return self.d - before, True, ""
            why = m
        if not self.keys or self.unlocked_s > self.c.restart_s:
            self.keys, self.unlocked_s, self.w, self.dh, self.starts = [], 0.0, np.zeros(3), 0.0, self.starts + 1
            f = max(1.0, height / 100.0)
            self.c = replace(self.base, **{k: f * getattr(self.base, k) for k in SCALED})
            self._store(img, r_est, height)
        return self.d - before, False, why
