"""Few matches, little trust (results/few/PASS_MARKS.md). Where the ground has hardly given a match, a sudden dense run of matches may steer the position but does not earn trust: the level stays at 15 m or more unless at least
SHARE of the pictures between LAST_S and GAP_S ago gave a match that passes the front end's gates. The last GAP_S do not count, because an attack or a wrong place fills exactly those. The level is never lower, position and matches used do not change."""
from collections import deque

from gates import stage1

LAST_S, GAP_S, SHARE, MIN_S, FLOOR_M = 180.0, 60.0, 0.2, 20.0, 15.0             # MIN_S: with less than this of older pictures there is nothing to judge (start of the flight)


class Few:
    def __init__(self, gates):
        self.gates, self.new, self.old, self.hits = gates, deque(), deque(), 0

    def step(self, f, pl):
        t = f["t"]; self.new.append((t, bool(stage1(f, self.gates)[0])))
        while self.new and self.new[0][0] <= t - GAP_S:
            q = self.new.popleft(); self.old.append(q); self.hits += q[1]
        while self.old and self.old[0][0] < t - LAST_S:
            self.hits -= self.old.popleft()[1]
        if not self.old or self.old[-1][0] - self.old[0][0] < MIN_S or self.hits >= SHARE * len(self.old):
            return pl
        return max(pl, FLOOR_M)


def watch(frames, out, gates):
    w = Few(gates); return [dict(o, pl=w.step(f, o["pl"])) for f, o in zip(frames, out)]
