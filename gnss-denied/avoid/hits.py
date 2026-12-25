"""For every hit by a moving thing: from where on was it really visible, and was there still room? Reported beside the marks of MOVING_MARKS.md.

Visible: the depth picture shows the thing itself at its place (nothing in front of it), from then on in at least 8 of 10 pictures until the hit. Room needed: closing speed x (0.1 s picture age + 1/15 s until the next decision + 0.15 s until the drone follows) + braking way at 4 m/s2 + both radii.
A hit with less room than that was physics; with more it is the layer's fault.
Usage: python hits.py FILE.json moving|fast [new|old]"""
import json
import sys
from multiprocessing import Pool

import numpy as np

import extra
import layer
import moving
import moving_test
from layer import CX, CY, FX, FY, H, RADIUS, W


def one(a):
    kind, seed, new = a; w = extra.KINDS[kind](seed); rows = []; cls = moving.Avoid2 if new else layer.Avoid; see = cls.see

    def note(self, depth, r_wc, age):
        see(self, depth, r_wc, age); rows.append((self.t - age, depth, r_wc))
    cls.see = note
    try:
        r = moving_test.one((kind, seed, new))
    finally:
        cls.see = see
    P = np.array(r["at"][:2]); i = int(np.argmin(np.linalg.norm((w.start + w.vel * r["t"])[:, :2] - P, axis=1))); return seed, i, r, rows


def judge(a):
    kind, seed, new = a; keep = extra.sim.fly; box = {}

    def fly(q):
        box["r"] = dict(keep(q)); return dict(box["r"])
    extra.sim.fly = fly
    try:
        seed, i, r, rows = one(a)
    finally:
        extra.sim.fly = keep
    w = extra.KINDS[kind](seed); tr = np.array([q[:7] for q in box["r"]["track"]]); out = []
    for t, depth, R in rows:
        j = int(np.argmin(np.abs(tr[:, 0] - t))); p, v = tr[j, 1:4], tr[j, 4:7]; m = w.start[i] + w.vel[i] * t - p; q = m @ R; seen = False
        if 0.4 < q[2] < 15:
            u, x = int(round(q[0] / q[2] * FX + CX)), int(round(q[1] / q[2] * FY + CY))
            if 0 <= u < W and 0 <= x < H:
                b = depth[max(0, x - 1):x + 2, max(0, u - 1):u + 2]; seen = bool((np.abs(b - (q[2] - 0.2)) < 0.5 + 0.006 * q[2] ** 2).any())
        d = float(np.linalg.norm(m)); out.append((t, seen, d, float(-(w.vel[i] - v) @ m / max(d, 1e-6)), float(np.linalg.norm(v))))
    while out and out[-1][2] < 1.2:                                              # so close that the camera reads nothing
        out.pop()
    s = np.array([o[1] for o in out], float); k = len(s)
    while k > 0 and s[k - 1:].mean() >= 0.8:
        k -= 1
    while k < len(s) and not s[k]:
        k += 1
    if k >= len(s):
        return dict(seed=seed, first=None)
    t, _, d, close, v = out[k]; need = max(close, 0) * (0.1 + 1 / 15 + 0.15) + v * v / 8 + RADIUS + 0.3; return dict(seed=seed, kind=r["kind"], first=round(d, 1), before=round(r["t"] - t, 2), closing=round(close, 1), need=round(need, 1), late=bool(d < need))


if __name__ == "__main__":
    kind, new = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "new") == "new"; R = [r["seed"] for r in json.load(open(sys.argv[1])) if r["hit"] and r["what"] == "moving"]
    with Pool(4) as pool:
        for q in pool.imap(judge, [(kind, s, new) for s in R], chunksize=1):
            print("not in view at the end" if q["first"] is None else ("no room left" if q["late"] else "there was room"), q)
