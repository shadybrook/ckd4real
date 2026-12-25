"""Flights for MOVING_MARKS.md. Same worlds and drone as sim.py and extra.py; --layer new: moving.Avoid2, old: layer.Avoid.
Usage: python moving_test.py moving|still|lost|fast --worlds 21000 21100 [--layer new|old] [--workers 4] [--save FILE]"""
import argparse
import json
import math
import time
from multiprocessing import Pool

import numpy as np

import extra
import moving
import sim


class Fast(extra.Moving):
    def __init__(self, seed, wires=0):
        super().__init__(seed); self.vel *= 1.0 + np.clip(3.0 / np.maximum(np.linalg.norm(self.vel, axis=1, keepdims=True), 1e-9), 0, 3) * 0.5     # 1 to 3 m/s become 2.5 to 4.5


extra.KINDS["fast"] = Fast


def one(a):
    kind, seed, new = a; yaws, L = [], []; cam, old = sim.camera, sim.Avoid

    def camera(yaw, acc):
        yaws.append(yaw); return cam(yaw, acc)

    def make():
        L.append(moving.Avoid2() if new else old()); return L[0]
    sim.camera, sim.Avoid = camera, make
    try:
        if kind in extra.KINDS:
            r = extra.one((kind, seed, True))
        else:
            sim.World = extra.Base; r = sim.fly((seed, True, "odometry" if kind == "lost" else "none", None)); r["what"] = "rest" if r["hit"] else ""
    finally:
        sim.camera, sim.Avoid, sim.World = cam, old, extra.Base
    r["turned"] = getattr(L[0], "turned", 0); r["risked"] = getattr(L[0], "risked", 0); r["jumps"] = getattr(L[0], "jumps", 0)
    if r["what"] == "moving":                                                    # how long the thing had been in view in the last four seconds, and where it was
        w = extra.KINDS[kind](seed); T, P = r["t"], np.array(r["at"][:2]); i = int(np.argmin(np.linalg.norm((w.start + w.vel * T)[:, :2] - P, axis=1))); S = []
        for q, y in zip(r["track"], yaws):
            m = (w.start[i] + w.vel[i] * q[0])[:2] - q[1:3]; e = (math.atan2(m[1], m[0]) - y + math.pi) % (2 * math.pi) - math.pi
            if T - q[0] <= 4:
                S.append((abs(e) < math.radians(43) and np.hypot(*m) < 18, round(float(np.hypot(*m)), 1), round(math.degrees(e)), [round(float(x), 1) for x in q[4:7]]))
        r["view"] = round(sum(s[0] for s in S) / 15, 1); r["last"] = [S[max(0, len(S) - n)][1:] for n in (30, 15, 8, 2)] if S else []; r["thing"] = w.vel[i][:2].round(1).tolist()
    r.pop("track", None); r.pop("cmds", None); return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=("moving", "fast", "still", "lost", "wires", "wires_hidden")); ap.add_argument("--worlds", type=int, nargs=2, default=(21000, 21100)); ap.add_argument("--layer", default="new"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--save"); a = ap.parse_args(); t0 = time.time()
    with Pool(a.workers) as pool:
        R = list(pool.imap(one, [(a.kind, s, a.layer == "new") for s in range(*a.worlds)], chunksize=1))
    hit = [r for r in R if r["hit"]]; ms = np.concatenate([r["ms"] for r in R]); print(f"{a.kind}, {a.layer} layer, worlds {a.worlds[0]} to {a.worlds[1] - 1}: collisions {len(hit)} of {len(R)} (moving {sum(r['what'] == 'moving' for r in hit)}), arrived {100 * np.mean([r['done'] for r in R]):.1f} %, least room {min(r['near'] for r in R) - sim.RADIUS:.3f} m, "
          f"decisions 99 % {np.percentile(ms, 99):.1f} ms, largest {ms.max():.0f}; the new part decided {sum(r['turned'] for r in R)} times in {sum(r['turned'] > 0 for r in R)} worlds; {time.time() - t0:.0f} s")
    for r in hit:
        print("  ", r["seed"], r["kind"], r["speed"], r["what"], {k: r[k] for k in ("thing", "view", "last", "turned", "risked") if k in r})
    if a.save:
        json.dump(R, open(a.save, "w"))
