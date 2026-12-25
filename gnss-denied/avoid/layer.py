"""Obstacle avoidance: wanted velocity in, safe velocity out. Knows no position. Rule, limits and marks: PASS_MARKS.md

  tick(v, dt)              velocity from the odometry (east, north, up), as often as it comes; summed up only to lay the last two seconds' pictures over each other
  see(depth, r_wc, age)    a depth picture (z in metres, 0 = no reading, FAR = nothing within range), camera to world, seconds since the exposure
  command(want, ok)        velocity to fly and heading to look at. ok False: the odometry is lost; then it holds its place by the depth pictures alone

A velocity is allowed if flying it for HOLD_S and then braking stays in space seen to be free, everywhere along the way. The newest picture that shows a place decides about it, but a reading there in any picture of the last SEEN_S blocks it: thin posts show in some pictures only. Not seen = occupied. No picture for OLD_S: brake.
Readings nearer than 3.5 m are remembered for NEAR_S, unless a newer picture looks through the place.
Nearer than NEAR_M the camera cannot see the drone's whole width; there the middle of the way has to be in view within the last second and no remembered reading within TIGHT of it (more for older ones), or the drone has just been there itself.
The heading sways by about one picture point: on a dead straight approach a thin post could otherwise stay between two points all the way.
No way may end closer than ENDS to anything read. It backs off from what is closer than COMFORT, and from a picture without readings in its middle: nearer than 0.4 m the camera reads nothing."""
import math
from collections import deque

import cv2
import numpy as np

W, H, FX, FY, CX, CY, FAR, Z0 = 64, 48, 32.0, 24 / math.tan(math.radians(30)), 31.5, 23.5, 20.0, 0.4
RADIUS, MARGIN, NEAR_M, NOISE = 0.35, 0.20, 1.2, 0.002                            # drone, room kept, see above, noise = NOISE z^2
KEEP_S, SIGMA_V, SIGMA_V_LOST = 2.0, 0.1, 0.3
HOLD_S, STEP_S, ACC, GAIN, LAG = 0.15, 0.08, 3.2, 2.2, 0.2                        # how the drone follows a velocity, on the careful side
LOOK_M, STUCK_S, SIDE_DEG, SIDE_S = 12.0, 0.7, 75.0, 12.0
TIGHT, ENDS, COMFORT, BACK_MPS, NEAR_S, FADE = 0.25, 0.5, 0.70, 0.8, 6.5, 0.04                 # FADE: how fast the place of a remembered reading gets uncertain, m/s; the first three beyond the drone's radius
SEEN_S, OLD_S, RUNS_AWAY, STEADY, SWAY = 0.7, 0.35, 0.3, 0.02, 0.02                    # RUNS_AWAY, STEADY: how a lost and a good velocity drift, m/s per root second; SWAY: rad
BINS = np.array([1.0, 1.5, 2.2, 3.2, 4.7, 7.0, 10.0, 14.0])
AZ = np.radians([0, 8, -8, 16, -16, 25, -25, 35, -35, 50, -50, 65, -65, 80, -80]); EL = np.radians([0, 12, 24, -12]); PART = (1.0, 0.75, 0.5, 0.25)
U, V = np.meshgrid((np.arange(W) - CX) / FX, (np.arange(H) - CY) / FY); RAYS = np.stack([U, V, np.ones_like(U)], -1).astype(np.float32)


def thin(c):
    if not len(c):
        return np.zeros((0, 3))
    k = np.unique((np.round(c * 10).astype(np.int64) + 64) @ (1, 128, 16384)); return np.stack([k % 128, k // 128 % 128, k // 16384], 1) / 10.0 - 6.4


def slim(d, r):
    """Thin things in a depth picture, row by row: nearer by half a metre than what is three to six points to the left and to the right. Returns rows, middle columns, distances."""
    e = np.where(d > 0, d, 99.0); m = np.zeros(d.shape, bool); lo = e[:, 6:-6]
    for k in (3, 6):
        m[:, 6:-6] |= (np.minimum(e[:, 6 - k:W - 6 - k], e[:, 6 + k:W - 6 + k]) > lo + 0.5) & (lo < 10)
    m &= np.abs(r[2, 0]) < 0.35; v, u = np.nonzero(m)
    if not len(v):
        return np.zeros(0, int), np.zeros(0), np.zeros(0)
    z = d[v, u]; new = np.r_[True, (np.diff(v) != 0) | (np.diff(u) > 1) | (np.abs(np.diff(z)) > 0.5)]; g = np.cumsum(new) - 1; n = np.bincount(g); return v[new], np.bincount(g, u) / n, np.bincount(g, z) / n


class Picture:
    def __init__(self, depth, r, at, t):
        d = depth.astype(np.float32); hole = d <= 0
        if hole.any():                                                           # a single missing point: the nearest of its neighbours, if most of them have a reading
            low = cv2.erode(np.where(hole, 1e3, d).astype(np.float32), np.ones((3, 3))); n = cv2.boxFilter((~hole).astype(np.float32), -1, (3, 3), normalize=False, borderType=cv2.BORDER_CONSTANT); d = np.where(hole & (n >= 5) & (low < 1e3), low, d)
        self.d, self.r, self.at, self.t, self.low, self.close, self.flat, self.around = d, r, at, t, {}, None, None, None

    def cloud(self):
        """Readings nearer than 3.5 m, one per 10 cm, relative to where the picture was taken. Worked out once."""
        if self.close is None:
            m = (self.d > 0) & (self.d < 3.5); self.close = thin((RAYS[m] * self.d[m][:, None]) @ self.r.T)
        return self.close + self.at

    def ring(self):
        """In every column the nearest reading within 0.8 m of the drone's height, seen from above."""
        if self.around is None:
            q = (RAYS * self.d[..., None]) @ self.r.T; h = np.where((self.d > 0) & (self.d < 12) & (np.abs(q[..., 2]) < 0.8), np.hypot(q[..., 0], q[..., 1]), 99.0); i = h.argmin(0); c = np.arange(W); m = h[i, c] < 90; self.around = q[i, c][m][:, :2]
        return self.around

    def planes(self):
        """A plane through 5 x 5 points around each reading. In 1/z a plane is a straight function of the direction and the noise is the same everywhere."""
        if self.flat is None:
            q = 1 / np.maximum(self.d, 0.05).astype(np.float64); su, sv = 2.0 / FX ** 2, 2.0 / FY ** 2; box = lambda x: cv2.boxFilter(x, -1, (5, 5), borderType=cv2.BORDER_CONSTANT); m = box(q); a = (box(q * U) - U * m) / su; b = (box(q * V) - V * m) / sv; rest = box(q * q) - m * m - a * a * su - b * b * sv; good = (rest < (3 * NOISE) ** 2) & (self.d > Z0) & (self.d < 12); good[:2] = good[-2:] = False; good[:, :2] = good[:, -2:] = False
            self.flat = np.stack([a, b, m - a * U - b * V], -1), good, NOISE / 5 / math.sqrt((su + sv) / 2)
        return self.flat

    def judge(self, p, room):
        """p: places (n, 3) in the summed-up frame. Returns for each: 1 seen free, 0 hidden behind something, -1 not in the picture, -2 something is there."""
        q = (p - self.at) @ self.r; z = q[:, 2]; out = np.full(len(p), -1); i = np.flatnonzero(z >= BINS[0])
        if not len(i):
            return out
        z = z[i]; u, v = q[i, 0] / z * FX + CX, q[i, 1] / z * FY + CY; b = np.searchsorted(BINS, z, "right") - 1; kx, ky = np.ceil(FX * room / BINS)[b], np.ceil(FY * room / BINS)[b]
        a = np.flatnonzero((u >= kx) & (u <= W - 1 - kx) & (v >= ky) & (v <= H - 1 - ky)); i, z, u, v, b = i[a], z[a], np.rint(u[a]).astype(int), np.rint(v[a]).astype(int), b[a]
        if room not in self.low:
            self.low[room] = np.zeros((len(BINS), H, W), np.float32), np.zeros(len(BINS), bool)
        low, have = self.low[room]
        for k in np.flatnonzero((np.bincount(b, minlength=len(BINS)) > 0) & ~have):
            low[k] = cv2.erode(self.d, np.ones((2 * int(math.ceil(FY * room / BINS[k])) + 1, 2 * int(math.ceil(FX * room / BINS[k])) + 1), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0); have[k] = True
        low, e = low[b, v, u], room + 2 * NOISE * z ** 2; out[i] = np.where(low > z + e, 1, np.where((low > z - e) & (low > 0), -2, 0)); return out


class Avoid:
    def __init__(self, gain=GAIN, lag=LAG, brake=ACC, rise=ACC, rise_gain=None):
        """Vehicle data: how the drone follows a velocity. brake and rise are different on purpose: careful means braking weaker and speeding up harder than it really does."""
        self.gain, self.lag, self.brake, self.rise, self.rise_gain, self.acc = gain, lag, brake, rise, rise_gain or gain, None
        self.t, self.at, self.v = 0.0, np.zeros(3), np.zeros(3); self.trail, self.pics, self.raw, self.room = deque(maxlen=300), deque(), np.zeros(3), (None, None, 9.9); self.last, self.slow, self.side, self.since, self.err, self.P = np.zeros(3), 0.0, 0, 0.0, np.zeros(3), None; self.Q, self.yaw, self.mem, self.mem_t = None, None, np.zeros((0, 3)), np.zeros(0)

    def tick(self, v, dt, acc=None):
        """acc: the acceleration right now, if known. Without it the drone counts as not accelerating."""
        self.acc = None if acc is None else np.asarray(acc, float); self.v = np.asarray(v, float); self.t += dt; self.at = self.at + (self.v - self.err) * dt; self.raw = self.raw + self.v * dt; self.trail.append((self.t, self.at, self.raw))

    def see(self, depth, r_wc, age):
        t = self.t - age; _, at, raw = min(self.trail, key=lambda q: abs(q[0] - t)) if self.trail else (0, self.at, self.raw); self.pics.appendleft(Picture(depth, np.asarray(r_wc, float), at, t)); self.pics[0].raw = raw; self.remember(self.pics[0])
        while self.pics and self.t - self.pics[-1].t > NEAR_S:
            self.pics.pop()

    def remember(self, k):
        """Close readings, in the summed-up frame. What the new picture looks through goes, one reading per 10 cm stays, the newest."""
        m, t = self.mem, self.mem_t
        if len(m):
            q = (m - k.at) @ k.r; z = np.maximum(q[:, 2], 1e-3); u, v = np.rint(q[:, 0] / z * FX + CX), np.rint(q[:, 1] / z * FY + CY); a = (q[:, 2] > Z0) & (u >= 1) & (u < W - 1) & (v >= 1) & (v < H - 1); gone = np.zeros(len(m), bool); gone[a] = cv2.erode(k.d, np.ones((3, 3), np.uint8))[v[a].astype(int), u[a].astype(int)] > z[a] + 0.3; a = ~gone & (k.t - t < NEAR_S) & (((m - self.at) ** 2).sum(1) < 3.6 ** 2); m, t = m[a], t[a]
        c = k.cloud(); m, t = np.concatenate([c, m]), np.concatenate([np.full(len(c), k.t), t]); _, i = np.unique((np.clip(np.round((m - self.at) * 10), -63, 63).astype(np.int64) + 64) @ (1, 128, 16384), return_index=True); self.mem, self.mem_t = m[i], t[i]

    def look(self):
        """The remembered readings close to the drone, relative to it: places, the nearest one, its distance from the drone's middle."""
        c = self.mem - self.at; a = (c ** 2).sum(1) < (NEAR_M + 1.2) ** 2; c = c[a]; self.pad = (FADE * (self.t - self.mem_t[a])).astype(np.float32)
        if len(c):
            d = np.linalg.norm(c, axis=1); i = int(np.argmin(d)); self.room = (c, c[i], float(d[i]))
        else:
            self.room = (None, None, 9.9)
        k = self.pics[0] if self.pics else None
        if k is not None and (k.d[12:36, 16:48] <= 0).mean() > 0.5 and self.room[2] > RADIUS + 0.1:
            self.room = (self.room[0], k.r[:, 2] * 0.45, 0.45)                   # blind to the front: something is right there

    def shown(self, g):
        """Is the place itself, without the drone's width, seen free in one of the pictures of the last second?"""
        out = np.zeros(len(g), bool)
        for n, k in enumerate(self.pics):
            if self.t - k.t > 1.0 or out.all():
                break
            if n % 3 == 0:
                q = (g - k.at) @ k.r; z = np.maximum(q[:, 2], 1e-3); u, v = np.rint(q[:, 0] / z * FX + CX), np.rint(q[:, 1] / z * FY + CY); a = (q[:, 2] > 0.2) & (u >= 0) & (u < W) & (v >= 0) & (v < H); out[a] |= k.d[v[a].astype(int), u[a].astype(int)] > z[a] + 0.1
        return out

    def dist(self, p):
        c = self.room[0]
        if c is None:
            return np.full(len(p), 9.9)
        if len(p) * len(c) > 200_000:                                            # many places close together: ask once per 10 cm, on the careful side
            k = np.round(p * 10).astype(np.int64); k = np.clip(k, -500, 500) + 512; u, i = np.unique(k @ (1, 1024, 1048576), return_inverse=True); q = np.stack([u % 1024, u // 1024 % 1024, u // 1048576], 1) / 10.0 - 51.2; return self._dist(q, c)[i] - 0.05
        return self._dist(p, c)

    def _dist(self, p, c):
        p, c = p.astype(np.float32), c.astype(np.float32); return (np.sqrt(np.maximum((p ** 2).sum(1)[:, None] + (c ** 2).sum(1) - 2 * p @ c.T, 0)) - self.pad).min(1)

    def back(self):
        """Velocity away from everything that is closer than COMFORT, the closer the more."""
        c, near, d = self.room
        if d >= RADIUS + COMFORT:
            return np.zeros(3)
        c = near[None] if c is None else np.concatenate([c, near[None]]); e = np.linalg.norm(c, axis=1); m = e < RADIUS + COMFORT; w = ((RADIUS + COMFORT - e[m]) / COMFORT) ** 2; v = -(c[m] / np.maximum(e[m], 0.1)[:, None] * w[:, None]).sum(0); n = np.linalg.norm(v)
        return v / n * BACK_MPS * min(1.0, 0.3 + (RADIUS + COMFORT - d) / COMFORT) if n > 1e-6 else np.zeros(3)

    def face(self):
        """Something too close to the side: look at it until there is room again. Its remembered place drifts, its measured one does not."""
        c = self.room[1]
        if self.room[2] >= RADIUS + COMFORT or np.hypot(c[0], c[1]) < 0.5 * abs(c[2]):
            return False
        self.yaw = math.atan2(c[1], c[0]); return True

    def sway(self):
        return SWAY * math.sin(2 * math.pi * 1.7 * self.t)

    def watch(self):
        """Look where the danger has grown most: 24 directions, each the more urgent the nearer the last thing seen there and the longer ago that was."""
        near, seen = np.full(24, 9.0), np.full(24, -9.0); every = [k for n, k in enumerate(self.pics) if n % 3 == 0]
        for k in reversed(every):                                                # the newest last, it decides
            mid = math.atan2(k.r[1, 2], k.r[0, 2]); a = np.abs((np.arange(24) * math.pi / 12 - mid + math.pi) % (2 * math.pi) - math.pi) < math.radians(38); near[a], seen[a] = 9.0, k.t
            q = k.ring() + (k.at - self.at)[:2]; j = np.rint(np.arctan2(q[:, 1], q[:, 0]) / (math.pi / 12)).astype(int) % 24; np.minimum.at(near, j, np.hypot(*q.T))
        age = self.t - seen; never = seen < 0; age[never], near[never] = 2.0, np.minimum(near[never], 3.0); self.yaw = int(np.argmax((0.3 + age) / np.maximum(near - RADIUS, 0.2))) * math.pi / 12

    # ---- what is free
    def free(self, p, lost=False, rows=None, rays=False):
        """p: (n, 3) relative to the drone now. True where the drone fits, by what was seen.
        rows: how many ways p holds, one after the other. Then a way is given up as soon as one of its places is not free (rays: everything behind that place); what comes out for all(1) and for the first place that is not free stays the same, only faster."""
        g = p + self.at; dist = np.linalg.norm(p, axis=1); near = dist < NEAR_M; state = np.full(len(p), -1); s = SIGMA_V_LOST if lost else SIGMA_V; no = np.zeros(len(p), bool); dead = no
        if near.any():
            q = p[near]; d = self.dist(q); ok = (d >= min(RADIUS + TIGHT, self.room[2] - 0.02)) & (((q ** 2).sum(1) < 0.12 ** 2) | self.shown(g[near]))
            if not ok.all() and self.trail:                                      # where it has just been itself
                b = np.array([k[1] for k in self.trail if self.t - k[0] < 1.5][::5]) - self.at; b = b if len(b) else np.zeros((1, 3)); i = np.flatnonzero(~ok & (d >= RADIUS)); q = q[i]; ok[i] = ((q ** 2).sum(1)[:, None] + (b ** 2).sum(1) - 2 * q @ b.T < 0.15 ** 2).any(1)
            no[near] = ~ok
        for n, k in enumerate(self.pics):
            if n > 2 and n % 3:
                continue
            if rows:
                m = no.reshape(rows, -1); dead = (np.logical_or.accumulate(m, 1) if rays else np.repeat(m.any(1)[:, None], m.shape[1], 1)).ravel()
            age = self.t - k.t; todo = np.where(~near & ~dead & (state != -2) & ((state == -1) | (age < SEEN_S)))[0]
            if not len(todo) or age > KEEP_S:
                break
            j = k.judge(g[todo], RADIUS + MARGIN + round(2 * s * age, 1)); state[todo] = np.where((state[todo] == -1) | (j == -2), j, state[todo]); no[todo] = (state[todo] == 0) | (state[todo] == -2)
        out = (state == 1) & ~no
        if near.any():
            out[near] = ~no[near] & bool(self.pics)
        return out

    def way(self, cmd):
        """Places passed when each velocity (n, 3) is flown for HOLD_S and then braked away. (n, steps, 3)"""
        v, a, x, out = np.tile(self.v - self.err, (len(cmd), 1)), np.zeros((len(cmd), 3)) if self.acc is None else np.tile(self.acc, (len(cmd), 1)), np.zeros((len(cmd), 3)), []; top = max(float(np.linalg.norm(cmd, axis=1).max()), float(np.linalg.norm(self.v)), 0.5); steps = int(math.ceil((HOLD_S + self.lag + top / self.brake + 1.2) / STEP_S))
        for i in range(steps):
            up = i * STEP_S < HOLD_S; w = (self.rise_gain if up else self.gain) * ((cmd if up else 0.0) - v); n = np.linalg.norm(w, axis=1, keepdims=True); w = w * np.minimum(1.0, (self.rise if up else self.brake) / np.maximum(n, 1e-9)); a = a + (w - a) * min(1.0, STEP_S / self.lag); v = v + a * STEP_S; x = x + v * STEP_S; out.append(x)
        k = int(np.clip(0.45 / (top * STEP_S), 1, 4)); return np.stack(out[k - 1::k] + out[-1:], 1)         # places at most 0.45 m apart

    def allowed(self, cmd):
        w = self.way(cmd); return self.free(w.reshape(-1, 3), rows=len(w)).reshape(w.shape[:2]).all(1)

    # ---- the decision
    def command(self, want, ok=True):
        want = np.asarray(want, float); speed = float(np.linalg.norm(want)); self.look()
        if not ok:
            return self.hold()
        if self.P is not None:                                                   # the odometry is back: what is older than a second lies in the wrong place by the drift since
            self.pics = deque(k for k in self.pics if self.t - k.t < 1.0); a = self.t - self.mem_t < 1.0; self.mem, self.mem_t = self.mem[a], self.mem_t[a]; self.trail = deque((q for q in self.trail if self.t - q[0] < 1.0), maxlen=300); self.side, self.slow = 0, 0.0
            self.err, self.P = np.zeros(3), None
        dt = 1 / 15
        if np.linalg.norm(self.v) < 1.5:                                         # lingering: a velocity 0.1 m/s off moves the drone a metre in ten seconds, so measure it too
            self.measure(STEADY); n = float(np.linalg.norm(self.err)); self.err = self.err * min(1.0, 0.3 / max(n, 1e-9))
        else:
            self.err, self.Q = np.zeros(3), None
        if speed < 1e-6 or not self.pics or self.t - self.pics[0].t > OLD_S:
            self.last = np.zeros(3); return self.err + self.back(), self.yaw
        if self.room[2] < RADIUS + ENDS - 0.1:                                   # too close: one thing to do, nothing else is weighed
            self.last = self.back(); self.face(); return self.err + self.last, self.yaw
        head = math.atan2(want[1], want[0]); el0 = math.asin(want[2] / speed); turn = math.radians(SIDE_DEG) * self.side
        far = np.arange(NEAR_M, LOOK_M + 0.1, 0.7); D = np.array([[math.cos(e) * math.cos(head + turn + a), math.cos(e) * math.sin(head + turn + a), math.sin(e)] for e in EL + el0 for a in AZ]); F = self.free((D[:, None] * far[None, :, None]).reshape(-1, 3), rows=len(D), rays=True).reshape(len(D), -1); L = np.where(F.all(1), LOOK_M, far[np.argmin(F, 1)] - 0.7)
        straight = self.free(want / speed * far[:, None]); open_ = LOOK_M if straight.all() else far[np.argmin(straight)] - 0.7
        if self.side and (open_ >= 8.0 or self.t - self.since > SIDE_S):
            self.side, self.since, self.slow, turn = (0 if open_ >= 8.0 else -self.side), self.t, 0.0, 0.0
        if not self.side and open_ >= LOOK_M and self.room[2] > RADIUS + COMFORT and self.allowed(want[None])[0]:
            self.last, self.slow, self.yaw = want, 0.0, head; return want, head + self.sway()    # nothing in the way: unchanged
        C = np.concatenate([D * speed * f for f in PART]); w = self.way(C); good = self.free(w.reshape(-1, 3), rows=len(w)).reshape(w.shape[:2]).all(1); end = self.dist(w[:, -1]); good &= end >= min(RADIUS + ENDS, self.room[2] - 0.02); lack = np.clip(RADIUS + COMFORT - end, 0, None) / COMFORT; f = np.repeat(PART, len(D)); ang = np.tile(np.hypot(np.tile(AZ, len(EL)), np.repeat(EL, len(AZ)) * 1.5), len(PART))
        cost = (ang / 1.0) ** 2 + 2.0 * (1 - np.tile(L, len(PART)) / LOOK_M) + 0.8 * (1 - f) + 0.25 * np.linalg.norm(C - self.last, axis=1) / speed + 3.0 * lack; cost[~good] = np.inf; i = int(np.argmin(cost)); b = self.back(); v = C[i] + (b if C[i] @ b <= 0 else 0) if np.isfinite(cost[i]) else b
        self.slow = self.slow + dt if np.linalg.norm(v) < 0.3 * speed else 0.0
        if self.slow > STUCK_S and not self.side:                                # nothing ahead: look and go to the side with more room, keep to it until the way ahead is open again
            left, right = (float(np.mean(L[(np.tile(AZ, len(EL)) * s) > 0])) for s in (1, -1)); self.side, self.since, self.slow = (1 if left >= right else -1), self.t, 0.0
        self.yaw = math.atan2(v[1], v[0]) if np.linalg.norm(v[:2]) > 0.3 * speed else head + math.radians(SIDE_DEG) * self.side; self.last = v
        return self.err + v, self.yaw + self.sway()

    def hold(self):
        """No odometry: stay in place and keep an eye on what is near. How far the velocity the autopilot believes in has run away is read from pairs of depth pictures (attitude known) and taken out. A flat wall says nothing about
        sliding along it; so each pair counts only in the directions it shows, and looking elsewhere brings the others."""
        new = self.pics[0] if self.pics else None; self.last = np.zeros(3)
        if self.P is None:
            self.P, self.Q = True, None; f = new.r[:, 2] if new else (1, 0); self.yaw = math.atan2(f[1], f[0]) if self.yaw is None else self.yaw
        self.watch(); self.measure(RUNS_AWAY)
        return self.err + self.back(), self.yaw

    def measure(self, runs):
        """How far the odometry's velocity is off, from the newest depth picture against one from 0.6 s before; runs: how fast that changes."""
        new = self.pics[0] if self.pics else None
        if self.Q is None:
            self.Q, self.used_t = np.eye(3) * 0.1 ** 2, self.t
        self.Q = self.Q + np.eye(3) * runs ** 2 * (self.t - self.used_t); self.used_t = self.t
        old = next((k for k in self.pics if new and new.t - k.t >= 0.58), None)
        if old is None or self.t - new.t > OLD_S or new.t - old.t > 1.0:
            return
        got = self.motion(old, new, new.raw - old.raw - self.err * (new.t - old.t))
        if got is not None:
            T = new.t - old.t; e = (new.raw - old.raw - got[0]) / T; val, vec = np.linalg.eigh(got[1]); R = (vec * (0.05 ** 2 + runs ** 2 * T / 3 + 15 / np.maximum(val, 1e-9) / T ** 2)) @ vec.T; K = self.Q @ np.linalg.inv(self.Q + R); self.err = self.err + K @ (e - self.err); self.Q = (np.eye(3) - K) @ self.Q; self.Q = (self.Q + self.Q.T) / 2

    @staticmethod
    def motion(a, b, guess):
        """How far the camera moved between pictures a and b, from their depths (points of a against surfaces of b), starting at a guess and held to it where the pictures say nothing. With it, how much they say in each direction (information, 1/m2)."""
        n, good, loose = b.planes()                                              # each surface as n . x = 1 in the camera of b, and how much of its direction is only noise
        m = (a.d > Z0) & (a.d < 12); A = (RAYS[m] * a.d[m][:, None]) @ a.r.T; t = np.array(guess, float)
        va, ua, za = slim(a.d, a.r); vb, ub, zb = slim(b.d, b.r); two = len(va) > 0 and len(vb) > 0; S = ((np.stack([(ua - CX) / FX, (va - CY) / FY, np.ones(len(va))], 1) * za[:, None]) @ a.r.T) if two else None; Mt = np.zeros((3, 3))
        for n_ in range(6):
            q = (A - t) @ b.r; z = q[:, 2]; i = z > Z0; u, v = np.full(len(z), -1), np.full(len(z), -1); u[i], v[i] = np.rint(q[i, 0] / z[i] * FX + CX), np.rint(q[i, 1] / z[i] * FY + CY); i &= (u >= 0) & (u < W) & (v >= 0) & (v < H); i[i] &= good[v[i], u[i]]
            if i.sum() < 60 and not two:
                return None
            f = n[v[i], u[i]]; ln = np.linalg.norm(f, axis=1); e = ((f * q[i]).sum(1) - 1) / ln; nn = (f / ln[:, None]) @ b.r.T; s = 0.03 + NOISE * z[i] ** 2; w = (np.abs(e) < 0.6) / s ** 2 / np.maximum(1.0, np.abs(e) / (2 * s)); J = nn * w[:, None]; M = J.T @ nn; h = J.T @ e; fake = w * (loose / ln) ** 2; known = M - fake.sum() * np.eye(3) + (nn * fake[:, None]).T @ nn
            if two:                                                              # thin things: their middle must lie on the same thing in the other picture; the rows of one post are one measurement, hence the tenth
                q = (S - t) @ b.r; k = q[:, 2] > Z0; q = q[k]; us, vs = q[:, 0] / q[:, 2] * FX + CX, np.rint(q[:, 1] / q[:, 2] * FY + CY); far = np.abs(us[:, None] - ub) + 1e3 * (np.abs(vs[:, None] - vb) > 0.5) + 1e3 * (np.abs(q[:, 2:3] - zb) > 0.6); j = far.argmin(1) if len(q) else np.zeros(0, int); g = far[np.arange(len(q)), j] * q[:, 2] / FX < (0.6 if n_ < 3 else 0.3); Mt = np.zeros((3, 3))
                if g.sum() >= 4:
                    j, z1 = j[g], q[g, 2]
                    for ax, res, sig in ((b.r[:, 0], (us[g] - ub[j]) * z1 / FX, 0.4 * z1 / FX + 0.02), (b.r[:, 2], z1 - zb[j], 0.05 + NOISE * z1 ** 2)):
                        w = 0.1 / sig ** 2 / np.maximum(1.0, np.abs(res) / (2 * sig)); Mt += w.sum() * np.outer(ax, ax); h = h + (w * res).sum() * ax
            if i.sum() < 60 and Mt[0, 0] == 0:
                return None
            t = t + np.linalg.solve(M + Mt + np.eye(3) * 50.0, h + 50.0 * (guess - t))
        val, vec = np.linalg.eigh(known + Mt); return t, (vec * np.maximum(val, 1e-3)) @ vec.T
