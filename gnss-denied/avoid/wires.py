"""Wires that the depth camera shows only now and then, on top of moving.py: same inputs, same outputs, knows no position either. Marks: WIRES_MARKS.md

see      keeps thin readings (nearer than what lies above and below) for a few seconds. Where several of them, from different pictures, lie on one straight line, there is a wire.
free     what comes too close to the whole line, also between and a little beyond its readings, is not free. look puts the part of it that is near among the remembered readings.
As long as no line is found, nothing changes."""
import math

import numpy as np

from layer import CX, CY, FX, FY, H, MARGIN, NEAR_M, NOISE, RADIUS, RAYS, W, Z0
from moving import Avoid2

MEM_S, HOLD_S, THIN_M, REACH_M, MOST = 2.5, 6.0, 0.5, 14.0, 160                   # seconds a reading counts for a line, a line stays after its last reading; how much nearer a wire is than what is above and below; range; readings kept
LEAST, APART_M, PICS, LONG_M, WIDE_M, BEYOND_M, STEEP = 5, 0.6, 3, 2.0, 0.10, 4.0, 0.5           # readings for a line, each this far from the next: things in a row give many readings at few places, a wire few at many; pictures, its length, how far off it they may lie (plus noise), how far it goes on beyond them, its steepness
ROOM_M, FADE = MARGIN, 0.05                                                       # room beyond the drone's radius, and how fast a line's place gets uncertain, m/s


class Line:
    def __init__(self, a, d, lo, hi, t, n, first):
        self.a, self.d, self.lo, self.hi, self.t, self.n, self.first = a, d, lo, hi, t, n, first


class Avoid3(Avoid2):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.dots, self.lines, self.draw, self.found = np.zeros((0, 5)), [], np.random.default_rng(5), 0       # dots: time, place, noise

    def see(self, depth, r_wc, age):
        super().see(depth, r_wc, age); self.string(self.pics[0])

    def string(self, k):
        d = np.where(k.d > 0, k.d, 99.0); m = (k.d > Z0) & (k.d < REACH_M); m[:2] = m[-2:] = False
        for i in (-2, -1, 1, 2):                                                 # a wire fills one row only, whatever its distance
            m[2:-2] &= d[2 + i:H - 2 + i] > d[2:-2] + THIN_M
        dots = self.dots[k.t - self.dots[:, 0] < MEM_S]; new = 0
        if m.any():
            z = k.d[m]; p = (RAYS[m] * z[:, None]) @ k.r.T + k.at; i = ~self.upright(k, p)
            p, z = p[i], z[i]; new = len(p)
        if new:
            dots = np.concatenate([dots, np.column_stack([np.full(new, k.t), p, NOISE * z * z])])
        for x in self.things:                                                    # something round and far away fills one row too: what lies on the path of a thing that moves is no wire
            if x.moves() and len(dots) and hasattr(x, "c0"):
                dots = dots[np.linalg.norm(dots[:, 1:4] - x.c0 - (dots[:, :1] - x.t0) * x.v, axis=1) > x.r + 0.5]
        self.dots = dots[-MOST:]; self.lines = [x for x in self.lines if k.t - x.t < HOLD_S]
        if new and len(self.dots) >= LEAST:
            self.search(k.t)

    @staticmethod
    def upright(k, p):
        """Does something at the same distance stand above or below these places? Then they belong to a post: seen aslant, a thin one shows in single points too."""
        up = np.array([-2.4, -2.0, -1.6, -1.2, -0.9, -0.6, 0.6, 0.9, 1.2, 1.6, 2.0, 2.4]); q = (p[:, None] + up[:, None] * np.array([0, 0, 1.0]) - k.at) @ k.r; z = np.maximum(q[..., 2], 1e-3); u, v = np.rint(q[..., 0] / z * FX + CX).astype(int), np.rint(q[..., 1] / z * FY + CY).astype(int); n = np.zeros(z.shape, bool)
        for du in (-1, 0, 1):
            a = (z > Z0) & (u + du >= 0) & (u + du < W) & (v >= 0) & (v < H); n[a] |= np.abs(k.d[v[a], u[a] + du] - z[a]) < 0.3 + 3 * NOISE * z[a] ** 2
        return n.any(1)

    def search(self, t):
        """Lines among the kept readings: first those known, laid anew through their readings, then new ones through pairs."""
        D = self.dots; left = np.ones(len(D), bool)
        for x in self.lines:
            m = self.on(D, x.a, x.d) & left
            if m.sum() >= LEAST and D[m, 0].max() > x.t:
                self.lay(x, D[m]); left &= ~m
            else:
                left &= ~m
        for _ in range(2):
            i = np.flatnonzero(left)
            if len(i) < LEAST:
                return
            n = i[D[i, 0] > t - 0.2]; n = n if len(n) else i[-1:]; a = self.draw.choice(n, 40); b = self.draw.choice(i, 40); e = D[b, 1:4] - D[a, 1:4]; L = np.linalg.norm(e, axis=1); g = (L > LONG_M) & (np.abs(e[:, 2]) < STEEP * L)
            if not g.any():
                return
            e, o = e[g] / L[g][:, None], D[a[g], 1:4]; q = D[i, 1:4][None] - o[:, None]; s = np.einsum("nij,nj->ni", q, e); off = np.linalg.norm(q - s[..., None] * e[:, None], axis=2) < WIDE_M + 2 * D[i, 4]; c = np.array([len(np.unique(np.round(r[m] / APART_M))) if m.sum() >= LEAST else 0 for r, m in zip(s, off)]); j = int(np.argmax(c))
            if c[j] < LEAST:
                return
            m = np.zeros(len(D), bool); m[i[off[j]]] = True; x = Line(None, None, 0, 0, t, 0, t)
            if self.lay(x, D[m]):
                self.lines.append(x); self.found += 1; left &= ~self.on(D, x.a, x.d)
            else:
                return

    @staticmethod
    def on(D, a, d):
        q = D[:, 1:4] - a; s = q @ d; return np.linalg.norm(q - s[:, None] * d, axis=1) < WIDE_M + 2 * D[:, 4]

    @staticmethod
    def lay(x, D):
        """The line through readings D, weighted by their noise. False if they are too few pictures, too short, too steep or all in one clump."""
        w = 1 / (0.03 + D[:, 4]) ** 2; a = (w[:, None] * D[:, 1:4]).sum(0) / w.sum(); q = D[:, 1:4] - a; _, v = np.linalg.eigh((q * w[:, None]).T @ q); d = v[:, 2]; s = q @ d; lo, hi = s.min(), s.max()
        if len(np.unique(D[:, 0])) < PICS or hi - lo < LONG_M or abs(d[2]) > STEEP or len(np.unique(np.round((s - lo) / APART_M))) < LEAST:
            return False
        u = D[:, 0] - D[:, 0].mean(); s = s - s.mean()
        if abs(u @ s) > 0.9 * math.sqrt((u @ u) * (s @ s)):                      # the readings run along the line with time: one thing that moves, not a wire
            return False
        x.a, x.d, x.lo, x.hi, x.t, x.n = a, d, lo, hi, D[:, 0].max(), len(D); return True

    # ---- the line as an obstacle
    def off(self, g):
        """Distance of places g (summed-up frame) from the nearest line, less what its place is uncertain by."""
        out = np.full(len(g), 9.9)
        for x in self.lines:
            q = g - x.a; s = np.clip(q @ x.d, x.lo - BEYOND_M, x.hi + BEYOND_M); out = np.minimum(out, np.linalg.norm(q - s[:, None] * x.d, axis=1) - FADE * (self.t - x.t))
        return out

    def look(self):
        super().look()
        for x in self.lines:                                                     # the part of the line that is near, one place per 10 cm
            s0 = float((self.at - x.a) @ x.d); s = np.arange(max(x.lo - BEYOND_M, s0 - 2.0), min(x.hi + BEYOND_M, s0 + 2.0), 0.1)
            if len(s):
                c = x.a + s[:, None] * x.d - self.at; c = c[(c ** 2).sum(1) < (NEAR_M + 1.2) ** 2]
                if len(c):
                    old, pad = self.room[0], self.pad if self.room[0] is not None else np.zeros(0, np.float32); n = np.linalg.norm(c, axis=1); i = int(np.argmin(n)); self.pad = np.concatenate([pad, np.full(len(c), FADE * (self.t - x.t), np.float32)]); self.room = (c if old is None else np.concatenate([old, c]), c[i] if n[i] < self.room[2] else self.room[1], min(self.room[2], float(n[i])))

    def free(self, p, lost=False, rows=None, rays=False):
        out = super().free(p, lost, rows, rays)
        if self.lines and out.any():
            i = np.flatnonzero(out); i = i[(p[i] ** 2).sum(1) >= NEAR_M ** 2]; out[i] = self.off(p[i] + self.at) > RADIUS + ROOM_M
        return out

    def command(self, want, ok=True):
        if ok and self.P is not None:                                            # the odometry is back: older places are wrong by the drift since
            self.dots = self.dots[self.t - self.dots[:, 0] < 1.0]; self.lines = [x for x in self.lines if self.t - x.t < 1.0]
        return super().command(want, ok)
