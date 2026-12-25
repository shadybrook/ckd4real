"""Small worlds, a depth camera and a drone to test layer.py. Everything assumed here is listed in PASS_MARKS.md
Usage: python sim.py --worlds 0 200 [--layer yes|no] [--fault none|odometry|picture] [--workers 4] [--save FILE]      python sim.py test"""
import argparse
import json
import math
import time
from multiprocessing import Pool

import cv2
import numpy as np

import layer
from layer import CX, CY, FAR, FX, FY, H, NOISE, RADIUS, RAYS, W, Avoid

cv2.setNumThreads(1)
LONG, WIDE, DT, PIC_S, AGE_S, DECK = 60.0, 30.0, 0.01, 1 / 15, 0.1, 0.0


class World:
    """Upright cylinders (x, y, r, bottom, top), balls (x, y, z, r), boxes (x, y, half length, half width, turn, top), ground at 0."""

    def __init__(self, seed, wires=0):
        r = self.r = np.random.default_rng([77, seed]); self.kind = ("wood", "posts", "buildings")[seed % 3]; area = (LONG + 10) * 2 * WIDE; self.cyl, self.ball, self.box = np.zeros((0, 5)), np.zeros((0, 4)), np.zeros((0, 6))
        self.speed, self.height = r.uniform(2, 8), r.uniform(2, 6); xy = lambda n: np.column_stack([r.uniform(0, LONG + 5, n), r.uniform(-WIDE, WIDE, n)])
        if self.kind == "wood":
            n = int(area / r.uniform(30, 80)); p = xy(n); p = p[np.hypot(*p.T) > 4]; n = len(p); self.cyl = np.column_stack([p, r.uniform(0.15, 0.5, n), np.zeros(n), r.uniform(8, 20, n)]); c = p[r.random(n) < 0.3]; self.ball = np.column_stack([c, r.uniform(5, 10, len(c)), r.uniform(1.0, 2.5, len(c))])
        elif self.kind == "posts":
            n = int(area / r.uniform(30, 80)); p = xy(n); p = p[np.hypot(*p.T) > 4]; n = len(p); self.cyl = np.column_stack([p, r.uniform(0.05, 0.2, n), np.zeros(n), r.uniform(4, 25, n)])
        else:
            out = []
            for _ in range(400):
                b = np.array([r.uniform(8, LONG + 5), r.uniform(-WIDE, WIDE), *r.uniform(2, 7.5, 2), r.uniform(0, math.pi), r.uniform(5, 20)]); q = math.hypot(b[2], b[3])
                if math.hypot(b[0], b[1]) > q + 4 and all(math.hypot(b[0] - o[0], b[1] - o[1]) > q + math.hypot(o[2], o[3]) + 3 for o in out):
                    out.append(b)
            self.box = np.array(out)

    def gap(self, p):
        """Distance from the drone's middle to the nearest surface."""
        d = [p[2] - DECK]
        if len(self.cyl):
            c = self.cyl; h = np.hypot(c[:, 0] - p[0], c[:, 1] - p[1]) - c[:, 2]; z = np.maximum(c[:, 3] - p[2], p[2] - c[:, 4]); d.append(np.where(z > 0, np.hypot(np.maximum(h, 0), z), h).min())
        if len(self.ball):
            d.append((np.linalg.norm(self.ball[:, :3] - p, axis=1) - self.ball[:, 3]).min())
        if len(self.box):
            b = self.box; x, y = p[0] - b[:, 0], p[1] - b[:, 1]; c, s = np.cos(b[:, 4]), np.sin(b[:, 4]); q = np.stack([np.abs(c * x + s * y) - b[:, 2], np.abs(-s * x + c * y) - b[:, 3], p[2] - b[:, 5]]); d.append((np.linalg.norm(np.maximum(q, 0), axis=0) + np.minimum(q.max(0), 0)).min())
        return min(d)

    def depth(self, p, r_wc, rng):
        """z of the first surface on every ray, with noise and missing points; FAR where nothing is in range."""
        g = (RAYS.reshape(-1, 3) @ r_wc.T).astype(np.float64); t = np.where(g[:, 2] < -1e-9, (DECK - p[2]) / np.minimum(g[:, 2], -1e-9), 1e9)
        c = self.cyl[np.hypot(self.cyl[:, 0] - p[0], self.cyl[:, 1] - p[1]) < FAR * 1.5 + 1] if len(self.cyl) else self.cyl
        if len(c):
            ox, oy = p[0] - c[:, 0], p[1] - c[:, 1]; a = (g[:, 0] ** 2 + g[:, 1] ** 2)[:, None]; b = g[:, :1] * ox + g[:, 1:2] * oy; q = b * b - a * (ox * ox + oy * oy - c[:, 2] ** 2); s = np.where(q > 0, (-b - np.sqrt(np.maximum(q, 0))) / np.maximum(a, 1e-12), 1e9); z = p[2] + s * g[:, 2:3]; s = np.where((s > 0) & (z >= c[:, 3]) & (z <= c[:, 4]), s, 1e9); t = np.minimum(t, s.min(1))
        if len(self.ball):
            o = p - self.ball[:, :3]; a = (g ** 2).sum(1)[:, None]; b = g @ o.T; q = b * b - a * ((o ** 2).sum(1) - self.ball[:, 3] ** 2); s = np.where(q > 0, (-b - np.sqrt(np.maximum(q, 0))) / a, 1e9); t = np.minimum(t, np.where(s > 0, s, 1e9).min(1))
        for b in self.box:
            c, s = math.cos(b[4]), math.sin(b[4]); x, y = p[0] - b[0], p[1] - b[1]; o = np.array([c * x + s * y, -s * x + c * y, p[2]]); d = np.stack([c * g[:, 0] + s * g[:, 1], -s * g[:, 0] + c * g[:, 1], g[:, 2]], 1); d = np.where(np.abs(d) < 1e-9, 1e-9, d); lo, hi = np.array([-b[2], -b[3], 0]), np.array([b[2], b[3], b[5]]); a1, a2 = (lo - o) / d, (hi - o) / d; n, f = np.minimum(a1, a2).max(1), np.maximum(a1, a2).min(1); t = np.minimum(t, np.where((n <= f) & (n > 0), n, 1e9))
        z = t + rng.normal(0, 1, len(t)) * NOISE * np.minimum(t, 60) ** 2; z = np.where(t >= FAR, FAR, np.clip(z, 0.05, FAR)); z[(rng.random(len(z)) < 0.02) | (t < layer.Z0)] = 0
        return z.reshape(H, W).astype(np.float32)


def camera(yaw, acc):
    """Camera to world: x right, y down, z ahead; the drone leans into its acceleration, the camera is fixed to it."""
    up = np.array([acc[0], acc[1], 9.81 + acc[2]]); up /= np.linalg.norm(up); f = np.array([math.cos(yaw), math.sin(yaw), 0.0]); f -= up * (f @ up); f /= np.linalg.norm(f)
    return np.stack([np.cross(f, up), -up, f], 1)


def exact(q):
    return np.round(np.asarray(q) * 2.0 ** 30) / 2.0 ** 30                       # so fine that adding 2^17 m loses nothing


def fly(a):
    seed, use, fault, shift = a; w = World(seed); rng = np.random.default_rng([78, seed]); p, v, acc, I = np.array([0.0, 0.0, w.height]), np.zeros(3), np.zeros(3), np.zeros(3)
    if shift is not None:
        for q in (w.cyl, w.ball, w.box):
            q[:, :2] = exact(q[:, :2]) + shift
        p[:2] += shift
    x0 = p[0]; b = rng.uniform(0, 2 * math.pi); wind = rng.uniform(0, 5) * np.array([math.cos(b), math.sin(b), 0]); gust, bias, drift = np.zeros(3), rng.normal(0, 0.1, 3), np.zeros(3); L, yaw, look, cmd, t, pics, near, used, track, cmds = Avoid(), 0.0, 0.0, np.zeros(3), 0.0, [], 9.9, [], [], []; plan = LONG / w.speed; end = 3 * plan + 5; t_f, next_p, hit, done = 1 + 0.4 * plan, 0.0, False, False
    while t < end:
        bad = t_f <= t < t_f + (10 if fault == "odometry" else 2 if fault == "picture" else 0)
        if bad and fault == "odometry":
            drift = drift + rng.normal(0, 0.3 * math.sqrt(DT), 3) * (1, 1, 0.3)       # the autopilot's velocity runs away: 1 m/s after 10 s (1 sigma)
        else:
            drift = np.zeros(3)
        ve = v + bias + drift + rng.normal(0, 0.03, 3); L.tick(ve, DT)
        if t >= next_p:
            next_p += PIC_S; r = camera(yaw, acc)
            if not (bad and fault == "picture"):
                pics.append((t, w.depth(p, r, rng) if use else None, r))
            want = np.array([w.speed, 0.0, np.clip(0.8 * (w.height - p[2]), -1, 1)])
            if use:
                t0 = time.perf_counter()
                while pics and t - pics[0][0] >= AGE_S:
                    q = pics.pop(0); L.see(q[1], q[2], t - q[0])
                cmd, y = L.command(want, ok=not (bad and fault == "odometry")); used.append(time.perf_counter() - t0); look = look if y is None else y
            else:
                cmd = want
            cmds.append(cmd.tolist()); track.append([round(float(q), 2) for q in (t, *(p - [x0, shift or 0, 0]), *v)])
        gust = gust + (-gust / 2.0) * DT + rng.normal(0, math.sqrt(2 * DT / 2.0), 3) * (1, 1, 0.3); e = cmd - ve; I = np.clip(I + 0.6 * e * DT, -2, 2); u = 2.5 * e + I; n = np.linalg.norm(u); u = u * min(1.0, 4.0 / max(n, 1e-9)); acc = acc + (u - acc) * DT / 0.15; v = v + (acc + 0.2 * (wind + gust - v)) * DT; p = p + (v * DT if shift is None else exact(v * DT)); yaw += float(np.clip((look - yaw + math.pi) % (2 * math.pi) - math.pi, -1.6 * DT, 1.6 * DT)); t += DT
        g = w.gap(p); near = min(near, g)
        if g < RADIUS:
            hit = True; break
        if p[0] - x0 >= LONG:
            done = True; break
    return dict(seed=seed, kind=w.kind, speed=round(w.speed, 2), hit=hit, done=done, t=round(t, 2), plan=round(plan, 2), near=round(float(near), 3), at=[round(float(q), 1) for q in p - [x0, shift or 0, 0]], ms=[round(1000 * q, 2) for q in used], track=track, cmds=cmds if shift is not None else None)


def table(R):
    n = len(R); q = np.concatenate([r["ms"] for r in R]) if R[0]["ms"] else np.zeros(1); print(f"{n} worlds: collisions {sum(r['hit'] for r in R)}, reached the far side {100 * np.mean([r['done'] for r in R]):.1f} %, closest distance beyond the drone's own radius: least {min(r['near'] for r in R) - RADIUS:.2f} m, median {np.median([r['near'] for r in R]) - RADIUS:.2f} m, time against the straight line (median, those that arrived) {np.median([r['t'] / r['plan'] for r in R if r['done']] or [0]):.2f}, per decision median {np.median(q):.1f} ms, 99 % {np.percentile(q, 99):.1f} ms")
    for k in ("wood", "posts", "buildings"):
        X = [r for r in R if r["kind"] == k]
        if X:
            print(f"  {k:10s} {len(X):4d}: collisions {sum(r['hit'] for r in X)}, arrived {100 * np.mean([r['done'] for r in X]):.0f} %, worlds hit {[r['seed'] for r in X if r['hit']][:12]}, not arrived {[r['seed'] for r in X if not r['done'] and not r['hit']][:12]}")


def test():
    """V0: nothing in the way, the velocity comes back to the last bit. V3: the same commands 131 km (2^17 m) away; in test runs places are rounded to 2^-30 m, so that the simulator itself does not calculate differently there."""
    L = Avoid(); same = 0
    for i in range(60):
        L.tick([6.0, 0, 0], 1 / 15); L.see(np.full((H, W), FAR, np.float32), camera(0.0, np.zeros(3)), 0.0); want = np.array([6.0 + 0.01 * i, 0.1, 0.0]); same += (L.command(want)[0] == want).all()
    print("V0 unchanged in", same, "of 60"); a, b = fly((4, True, "odometry", 0.0)), fly((4, True, "odometry", 2.0 ** 17)); n = min(len(a["cmds"]), len(b["cmds"])); print("V3 largest difference between the commands here and 131 km away:", float(np.abs(np.array(a["cmds"][:n]) - np.array(b["cmds"][:n])).max()), "m/s over", n, "decisions,", len(a["cmds"]), len(b["cmds"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", nargs="?"); ap.add_argument("--worlds", type=int, nargs=2, default=(0, 200)); ap.add_argument("--layer", default="yes"); ap.add_argument("--fault", default="none"); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--save"); a = ap.parse_args()
    if a.what == "test":
        test()
    else:
        with Pool(a.workers) as pool:
            R = list(pool.imap(fly, [(s, a.layer == "yes", a.fault, None) for s in range(*a.worlds)], chunksize=2))
        table(R)
        if a.save:
            json.dump(R, open(a.save, "w"))
