"""Things that move, on top of layer.py: same inputs, same outputs, knows no position either. Marks: MOVING_MARKS.md

see      finds readings where pictures of 0.25 to 0.8 s ago looked through free space: something came there. The connected piece around them is followed from picture to picture, its velocity is the straight line through its last places.
command  takes the old layer's decision. Only if a thing that moves would come too close within AHEAD_S, another velocity is taken: one that passes it, whose way still ends in space seen to be free (the old rule), as near to the old decision as possible.
The readings of a thing proven to move no longer count for what stands still: its trail would otherwise close every way out. What it hides is left to other pictures. Proven means: most of its readings lay in space seen free before, in most of its last pictures.
As long as nothing is taken for moving, the old decision is returned untouched."""
import math

import cv2
import numpy as np

from layer import CX, CY, ENDS, FAR, FX, FY, H, NOISE, RADIUS, RAYS, W, Avoid, OLD_S, Picture, RUNS_AWAY, SEEN_S, Z0

REFS, FAR_M, LAST_S, KEEP_S, SLOWEST = (0.27, 0.5, 0.75), 12.0, 0.8, 1.5, 0.5     # ages of the pictures compared; how far away things are followed; seconds a velocity is fitted over; seconds a thing out of view is still counted on; m/s
AHEAD_S, STEP, ROOM, GROWS = 3.0, 0.15, 0.30, 0.20                                # looking ahead; room kept beyond both radii now, and how it grows, m/s
UP, JUMP = 0.3, 16.3                                                             # drift upwards against sideways; squared jump in 3 directions that happens by chance once in a thousand
AROUND = np.radians(np.arange(0, 360, 15)); UPDOWN = np.radians([0, 22, -22])


class Without(Picture):
    """A depth picture in which things that move are painted over (k.bare) with the nearest distance seen all around them."""

    def judge(self, p, room):
        d, self.d = self.d, self.bare
        try:
            return super().judge(p, room)
        finally:
            self.d = d


def leave_out(k, m):
    if isinstance(k, Without):
        if not (m & ~k.mask).any():
            return
    else:
        k.__class__ = Without; k.mask = np.zeros((H, W), bool)
    k.mask = k.mask | m; k.bare, k.low = k.d.copy(), {}; n, lab = cv2.connectedComponents(cv2.dilate(k.mask.astype(np.uint8), np.ones((3, 3), np.uint8)), connectivity=4)
    for i in range(1, n):                                                        # each time anew for all of them: one thing must not be painted over with the distance of the next one
        w = lab == i; ring = k.d[(cv2.dilate(w.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & ~w]; ring = ring[ring > 0]; k.bare[w] = min(ring.min(), k.d[w & ~k.mask & (k.d > 0) & (np.abs(k.d - np.median(k.d[w & k.mask])) > 0.6)].min(initial=99.0)) if len(ring) else 0


def cut(m):
    return m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any()


class Thing:
    def __init__(self, t, c, r, s):
        self.seen, self.v, self.sure, self.r, self.gone, self.news, self.stood, self.where, self.clear, self.shape = [(t, c, s)], np.zeros(3), False, r, 0, [], [], [], 0.0, []

    def note(self, k, m, new, old):
        """How much of the piece lies in space seen free before, and how much where something was seen before."""
        self.shape = (self.shape + [(int(m.any(0).sum()), int(m.any(1).sum()), int(m.sum()))])[-6:]
        self.news, self.stood = (self.news + [float((new[m] > 0).mean())])[-6:], (self.stood + [float((old[m] > 0).mean())])[-6:]; self.where = [w for w in self.where if k.t - w[0].t < 1.0] + [(k, m)]

    def line(self):
        """A row of single points, a post or a wire: pieces of it seem to slide along it."""
        c, r, n = np.median(np.array(self.shape), 0); return n < 3 or (c < 2 and r / FY > 1.6 * c / FX) or (r < 2 and c / FX > 1.6 * r / FY)

    def moves(self):
        return self.sure and not self.line() and np.mean(self.stood) < 0.3 and (np.mean(self.news) > 0.2 or self.clear >= 5)

    def proven(self):
        return self.moves() and len(self.news) >= 4 and (np.mean(self.news) >= 0.6 or (self.clear >= 6 and len(self.news) >= 6 and np.mean(self.stood) < 0.15))

    def add(self, t, c, r, s):
        self.seen = [q for q in self.seen if t - q[0] <= LAST_S] + [(t, c, s)]; self.r = 0.7 * self.r + 0.3 * r; self.gone = 0; T = np.array([q[0] for q in self.seen]); T0 = T.mean()
        if len(T) >= 4 and T[-1] - T[0] >= 0.2:
            w = 1 / np.array([q[2] for q in self.seen]) ** 2; T0 = (w * T).sum() / w.sum(); C = np.array([q[1] for q in self.seen]); S = (w * (T - T0) ** 2).sum(); self.v = ((w * (T - T0))[:, None] * C).sum(0) / S; self.c0, self.t0 = (w[:, None] * C).sum(0) / w.sum(), T0
            n = float(np.hypot(*self.v[:2])); self.clear = n * math.sqrt(S); self.sure = n >= SLOWEST and self.clear >= 3.0

    def at(self, t):
        return self.c0 + self.v * (t - self.t0) if len(self.seen) >= 4 and hasattr(self, "c0") else self.seen[-1][1] + self.v * (t - self.seen[-1][0])


class Avoid2(Avoid):
    Thing, far, keep, blur = Thing, FAR_M, KEEP_S, 0.0                           # quick.py puts others here

    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.things, self.turned, self.risked, self.jumps, self.dodge = [], 0, 0, 0, (-9.0, np.zeros(3))

    def see(self, depth, r_wc, age):
        super().see(depth, r_wc, age); self.follow(self.pics[0])

    # ---- what moves
    def fresh(self, k):
        """Two pictures: the readings that lie where at least two of the older pictures saw free space, and those where an older one, at least 0.4 s back, already had a reading."""
        m = (k.d > Z0) & (k.d < self.far); out, was = np.zeros((H, W), np.uint8), np.zeros((H, W), np.uint8)
        if not m.any():
            return out, was
        p = (RAYS[m] * k.d[m][:, None]) @ k.r.T + k.at; n, h = np.zeros(len(p), int), np.zeros(len(p), bool); refs = []
        for a in REFS:
            q = min(self.pics, key=lambda o: abs(k.t - o.t - a)); refs += [q] if abs(k.t - q.t - a) < 0.1 and q not in refs else []
        for o in refs:
            if not hasattr(o, "low3"):
                o.low3 = cv2.erode(o.d, np.ones((3, 3)), borderType=cv2.BORDER_CONSTANT, borderValue=0)
            q = (p - o.at) @ o.r; z = np.maximum(q[:, 2], 1e-3); u, v = np.rint(q[:, 0] / z * FX + CX), np.rint(q[:, 1] / z * FY + CY); i = (q[:, 2] > Z0) & (u >= 1) & (u < W - 1) & (v >= 1) & (v < H - 1); g = np.zeros(len(p), bool); g[i] = o.low3[v[i].astype(int), u[i].astype(int)] > z[i] + 0.35 + 3 * NOISE * z[i] ** 2; n += g
            if k.t - o.t > 0.4:
                g[i] = np.abs(o.d[v[i].astype(int), u[i].astype(int)] - z[i]) < 0.2 + 3 * NOISE * z[i] ** 2; h |= g
        out[m], was[m] = n >= 2, h; return out, was

    def piece(self, k, u, v):
        """The connected piece of the picture around a point: middle, radius, scatter of the middle; None if it is no small thing."""
        z = float(k.d[v, u])
        if not Z0 < z < self.far + 1:
            return None
        s = 0.3 + 3 * NOISE * z * z; mask = np.zeros((H + 2, W + 2), np.uint8); cv2.floodFill(k.d.copy(), mask, (int(u), int(v)), 0, s, s, 4 | cv2.FLOODFILL_MASK_ONLY | (1 << 8)); m = mask[1:-1, 1:-1] > 0; b, a = np.nonzero(m); zm = float(np.median(k.d[m])); wide = (a.max() - a.min() + 1) * zm / FX, (b.max() - b.min() + 1) * zm / FY
        if max(wide) > 2.5:
            return None
        r = max(0.15, 0.5 * max(wide)); c = np.array([(a.mean() - CX) / FX, (b.mean() - CY) / FY, 1.0]) * zm; c = c * (1 + 0.6 * r / np.linalg.norm(c)); return k.r @ c + k.at, r, 0.03 + 1.2 * NOISE * zm * zm + 0.3 * zm / FX / math.sqrt(len(a)), m

    def follow(self, k):
        used = np.zeros((H, W), bool); keep = []; f, was = self.fresh(k)
        for x in self.things:
            q = (x.at(k.t) - k.at) @ k.r; ok = False
            if q[2] > Z0:
                u, v = int(round(q[0] / q[2] * FX + CX)), int(round(q[1] / q[2] * FY + CY))
                if 0 <= u < W and 0 <= v < H:
                    a, b, c, d = max(0, u - 2), min(W, u + 3), max(0, v - 2), min(H, v + 3); e = np.abs(k.d[c:d, a:b] - (q[2] - 0.6 * x.r)); j = np.unravel_index(int(np.argmin(e)), e.shape)
                    if e[j] < 0.8:
                        g = self.piece(k, a + j[1], c + j[0])
                        if g and np.linalg.norm(g[0] - k.at - k.r @ q) < 0.8 and not used[g[3]].any():
                            used |= g[3]; ok = True
                            if not cut(g[3]):                                    # cut off by the edge of the picture, its middle says nothing
                                x.eye = k.at; x.add(k.t, *g[:3]); x.note(k, g[3], f, was)
                            elif x.proven():
                                x.where.append((k, g[3]))
                    if not ok and k.d[v, u] > q[2] + x.r + 0.5:
                        x.gone += 1                                              # its place is seen to be empty
            if x.gone < 3 and k.t - x.seen[-1][0] < (self.keep if x.moves() else 0.3):
                keep.append(x)
        self.things = keep; f[used] = 0
        if f.any():
            n, lab, st, mid = cv2.connectedComponentsWithStats(cv2.dilate(f, np.ones((3, 3), np.uint8)))
            for i in range(1, n):
                b, a = np.nonzero((lab == i) & (f > 0))
                if len(a) < 2 or used[b, a].any():
                    continue
                j = int(np.argmin(np.hypot(a - a.mean(), b - b.mean()))); g = self.piece(k, a[j], b[j])
                if g and not cut(g[3]):
                    x = self.Thing(k.t, *g[:3]); x.eye = k.at; x.note(k, g[3], f, was); self.things.append(x); used |= g[3]
        for x in self.things:
            if x.proven() and x.where and x.where[-1][0] is k:
                for o, m in x.where:
                    leave_out(o, m)
                    if len(self.mem):
                        a = np.abs(self.mem_t - o.t) < 1e-6; a[a] = ((self.mem[a] - x.at(o.t)) ** 2).sum(1) < (x.r + 0.35) ** 2; self.mem, self.mem_t = self.mem[~a], self.mem_t[~a]

    def unseen_or_free(self, w):
        """Ways on which no picture of the last SEEN_S shows anything, and which keep the drone's radius and a hand's breadth from every remembered reading."""
        p = w.reshape(-1, 3); g = p + self.at; hit = self.dist(p) < RADIUS + 0.1
        for n, k in enumerate(self.pics):
            if self.t - k.t > SEEN_S:
                break
            if n % 2 == 0:
                hit |= k.judge(g, RADIUS + 0.1) == -2
        return ~hit.reshape(w.shape[:2]).any(1)

    def measure(self, runs):
        """As in layer.py, but a drift that jumps is not believed: the autopilot's velocity runs away slowly, and upwards slower still, because it has a barometer. One pair of pictures laid over each other wrongly drove the drone into the ground otherwise."""
        if runs != RUNS_AWAY:                                                    # odometry good: as in layer.py
            return super().measure(runs)
        new = self.pics[0] if self.pics else None
        if self.Q is None:
            self.Q, self.used_t = np.eye(3) * 0.1 ** 2, self.t
        self.Q = self.Q + np.diag([1.0, 1.0, UP ** 2]) * runs ** 2 * (self.t - self.used_t); self.used_t = self.t; old = next((k for k in self.pics if new and new.t - k.t >= 0.58), None)
        if old is None or self.t - new.t > OLD_S or new.t - old.t > 1.0:
            return
        got = self.motion(old, new, new.raw - old.raw - self.err * (new.t - old.t))
        if got is not None:
            T = new.t - old.t; e = (new.raw - old.raw - got[0]) / T - self.err; val, vec = np.linalg.eigh(got[1]); R = (vec * (0.05 ** 2 + runs ** 2 * T / 3 + 15 / np.maximum(val, 1e-9) / T ** 2)) @ vec.T; S = self.Q + R
            if e @ np.linalg.solve(S, e) > JUMP:
                self.jumps += 1; return
            K = self.Q @ np.linalg.inv(S); self.err = self.err + K @ e; self.Q = (np.eye(3) - K) @ self.Q; self.Q = (self.Q + self.Q.T) / 2

    # ---- where it will be
    def meets(self, cmd):
        """For each velocity (n, 3), kept for AHEAD_S: how badly it meets a moving thing, 0 not at all. The sooner the worse."""
        v = np.tile(self.v - self.err, (len(cmd), 1)); x = np.zeros((len(cmd), 3)); a = np.zeros((len(cmd), 3)); bad = np.zeros(len(cmd)); M = [(q.at(self.t) - self.at, q.v, q.r + RADIUS + ROOM + self.blur * (self.t - q.seen[-1][0])) for q in self.things if q.moves()]
        top = float(np.sqrt((cmd * cmd).sum(1).max())) + float(np.linalg.norm(self.v)); M = [m for m in M if np.linalg.norm(m[0]) < m[2] + (GROWS + np.linalg.norm(m[1]) + top) * AHEAD_S]          # only what can be met at all
        if not M:
            return bad
        c, u, r = np.array([m[0] for m in M]), np.array([m[1] for m in M]), np.array([m[2] for m in M])
        for i in range(1, int(AHEAD_S / STEP) + 1):
            w = self.gain * (cmd - v); n = np.sqrt((w * w).sum(1, keepdims=True)); w = w * np.minimum(1.0, self.brake / np.maximum(n, 1e-9)); a = a + (w - a) * min(1.0, STEP / self.lag); v = v + a * STEP; x = x + v * STEP; t = i * STEP
            m = c + u * t; d = np.sqrt(np.maximum((x * x).sum(1)[:, None] + (m * m).sum(1) - 2 * x @ m.T, 0)); need = r + GROWS * t; bad = np.maximum(bad, (np.clip((need - d) / (ROOM + GROWS * t), 0, 3)).max(1) * (1.2 - t / AHEAD_S))
        return bad

    def command(self, want, ok=True):
        v0, yaw = super().command(want, ok)
        if not ok or not any(q.moves() for q in self.things):
            return v0, yaw
        c0 = np.asarray(v0, float) - self.err; b0 = self.meets(c0[None])[0]
        if b0 <= 0:
            return v0, yaw
        speed = max(float(np.linalg.norm(want)), 2.5); D = np.array([[math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)] for e in UPDOWN for a in AROUND] + [[0, 0, 1.0], [0, 0, -1.0]]); C = np.concatenate([D * speed, D * speed * 0.6, c0 * np.array([1.0, 0.75, 0.5, 0.25, 0.0])[:, None], self.dodge[1][None]]); on = self.t - self.dodge[0] < 0.4     # a dodge begun is kept up if nothing speaks against it
        bad = self.meets(C); cost = 4.0 * bad + np.linalg.norm(C - c0, axis=1) / speed + (1.0 * np.linalg.norm(C - self.dodge[1], axis=1) if on else 0.3 * np.linalg.norm(C - self.last, axis=1)) / speed; o = np.argsort(cost, kind="stable")[:45]; w = self.way(C[o]); good = self.free(w.reshape(-1, 3), rows=len(w)).reshape(w.shape[:2]).all(1) & (self.dist(w[:, -1]) >= min(RADIUS + ENDS, self.room[2] - 0.02))
        if not good.any():                                                       # nothing proven free is left. Braking into a certain hit is worse than a way on which nothing was seen
            if b0 < 1.0:
                return v0, yaw
            good = self.unseen_or_free(w) & (bad[o] < 0.6 * b0)
            if not good.any():
                return v0, yaw
            self.risked += 1
        i = o[good][0]; self.turned += 1
        if bad[i] >= b0:
            return v0, yaw
        self.last = C[i]; self.dodge = self.t, C[i]; return self.err + C[i], yaw
