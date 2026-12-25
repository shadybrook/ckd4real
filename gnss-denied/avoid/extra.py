"""Reported beside the marks, never a pass: wires and moving things. Same drone, same layer, same worlds as sim.py plus:

  wires         three lines of 6 to 12 mm across the way, one to three wires each, 3 to 15 m up, poles every 40 m; the camera sees a wire where one of its points happens to hit it
  wires_hidden  the same, but the wires never show in the depth picture, only the poles: a real stereo camera with its baseline along the wire
  moving        twenty balls of 0.6 m across at the drone's height, 1 to 3 m/s, straight on, in all directions; the layer does not know that anything moves

Usage: python extra.py wires|wires_hidden|moving --worlds 20000 20200 [--layer yes|no] [--workers 4] [--save FILE]"""
import argparse
import json
import math
from multiprocessing import Pool

import numpy as np

import sim
from layer import FAR, H, NOISE, RADIUS, RAYS, W

Base = sim.World


def lines(seed):
    """Wires as (x, y, z of one end, x, y, z of the other, radius) and the poles they hang on."""
    r = np.random.default_rng([79, seed]); wire, pole = [], []
    for x0 in (r.uniform(12, 22), r.uniform(26, 38), r.uniform(42, 55)):
        a = r.uniform(-0.5, 0.5); d = np.array([math.sin(a), math.cos(a)]); s0 = r.uniform(5, 35); top = r.uniform(3, 15); rad = r.uniform(0.003, 0.006); ends = [np.array([x0, 0.0]) + d * (s0 + 40 * k) for k in (-2, -1, 0, 1)]
        for e in ends:
            pole.append([*e, 0.12, 0.0, top + 0.3])
        for h in top - 0.4 * np.arange(r.integers(1, 4)):
            wire.append([*ends[0], h, *ends[-1], h, rad])
    return np.array(wire), np.array(pole)


class Wires(Base):
    hidden = False

    def __init__(self, seed, wires=0):
        super().__init__(seed); self.wire, p = lines(seed)
        for b in self.box:                                                       # no pole inside a building
            c, s = math.cos(b[4]), math.sin(b[4]); x, y = p[:, 0] - b[0], p[:, 1] - b[1]; p = p[(np.abs(c * x + s * y) > b[2] + 0.5) | (np.abs(-s * x + c * y) > b[3] + 0.5)]
        self.cyl = np.concatenate([self.cyl, p])

    def gap(self, p):
        a, b = self.wire[:, :3], self.wire[:, 3:6]; d = b - a; t = np.clip(((p - a) * d).sum(1) / (d ** 2).sum(1), 0, 1)
        return min(super().gap(p), float((np.linalg.norm(a + t[:, None] * d - p, axis=1) - self.wire[:, 6]).min()))

    def depth(self, p, r_wc, rng):
        z = super().depth(p, r_wc, rng)
        if self.hidden:
            return z
        g = (RAYS.reshape(-1, 3) @ r_wc.T).astype(np.float64); near = np.full(len(g), 1e9)
        for w in self.wire:                                                      # closest approach of every ray to the wire's line
            d = w[3:6] - w[:3]; L = np.linalg.norm(d); d = d / L; o = p - w[:3]; gd = g @ d; gg = (g ** 2).sum(1); den = np.maximum(gg - gd ** 2, 1e-12); s = (gd * (o @ d) - g @ o) / den; u = o @ d + s * gd; q = np.linalg.norm(o + s[:, None] * g - u[:, None] * d, axis=1); hit = (s > 0) & (u > 0) & (u < L) & (q < w[6]); near = np.where(hit, np.minimum(near, s), near)
        near = near.reshape(H, W); m = (near < FAR) & (near < np.where(z > 0, z, FAR)) & (near > 0.4) & (z > 0); z[m] = np.clip(near[m] + rng.normal(0, 1, m.sum()) * NOISE * near[m] ** 2, 0.05, FAR)
        return z


class Hidden(Wires):
    hidden = True


class Moving(Base):
    def __init__(self, seed, wires=0):
        super().__init__(seed); r = np.random.default_rng([80, seed]); n = 20; a, v = r.uniform(0, 2 * math.pi, n), r.uniform(1, 3, n); self.fixed = self.ball; self.vel = np.column_stack([v * np.cos(a), v * np.sin(a), np.zeros(n)]); self.start = np.column_stack([r.uniform(10, 60, n), r.uniform(-12, 12, n), np.clip(self.height + r.uniform(-0.5, 0.5, n), 0.5, None)]); self.t = 0.0; self.place()

    def place(self):
        self.ball = np.concatenate([self.fixed, np.column_stack([self.start + self.vel * self.t, np.full(len(self.start), 0.3)])])

    def gap(self, p):                                                            # fly() asks once per step
        self.t += sim.DT; self.place(); return super().gap(p)


KINDS = dict(wires=Wires, wires_hidden=Hidden, moving=Moving)


def one(a):
    sim.World = KINDS[a[0]]; r = sim.fly((a[1], a[2], "none", None)); w = KINDS[a[0]](a[1]); r["what"] = ""
    if r["hit"]:                                                                 # what it was: the drone's last place is written down every 1/15 s only, so look for what is closest there
        p = np.array(r["at"]); d = dict(rest=Base.gap(w, p))
        if not issubclass(KINDS[a[0]], Moving):
            d["wire"] = Wires.gap(w, p); r["what"] = "wire" if d["wire"] < d["rest"] - 1e-9 else "rest"
        else:
            w.t = r["t"]; w.place(); m = np.linalg.norm(w.ball[len(w.fixed):, :3] - p, axis=1).min() - 0.3; keep = w.ball; w.ball = w.fixed; rest = Base.gap(w, p); w.ball = keep; r["what"] = "moving" if m < rest else "rest"
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=KINDS); ap.add_argument("--worlds", type=int, nargs=2, default=(20000, 20200)); ap.add_argument("--layer", default="yes"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--save"); a = ap.parse_args()
    with Pool(a.workers) as pool:
        R = list(pool.imap(one, [(a.kind, s, a.layer == "yes") for s in range(*a.worlds)], chunksize=2))
    sim.table(R); hit = [r for r in R if r["hit"]]; print("hit:", {k: sum(r["what"] == k for r in hit) for k in ("wire", "moving", "rest")}, "drone radius", RADIUS)
    if a.save:
        json.dump(R, open(a.save, "w"))
