"""The start as evidence, third try (start.py), on the flights of start_score.py with fresh start errors (results/stuck/PASS_MARKS.md, marks X1 to X3). Usage: python start3_score.py same | dev | shapes | random [--workers 2]
same: with the exam's start (25 m) nothing changes against round 17."""
import math
import zlib

import numpy as np

import evaluate_gauntlet as eg
import memory
import start as third
import start_score as s

GATES = s.champion.GATES


def three(rows, init, info):
    vis = eg.hide_truth(rows); o = s.champion.navigate(vis, init, s.TOLD_M, map_info=info); e = np.array([math.hypot(q["est_x"] - f["true_x"], q["est_y"] - f["true_y"]) for q, f in zip(o, rows)]); m, r = memory.watch(vis, o, GATES), []
    for x in (o, m, third.watch(vis, o, GATES, (init, s.TOLD_M))):
        pl = np.array([q["pl"] for q in x]); ok = pl < eg.ALERT_M; r.append((int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())))
    return r


class Third:                                                                    # in place of nav_system_memory2
    @staticmethod
    def navigate(vis, init, sigma, map_info=None):
        return third.watch(vis, s.champion.navigate(vis, init, sigma, map_info=map_info), GATES, (init, sigma))


s.three, s.m2, s.SEED, s.NAMES = three, Third, 78, ["round 16", "round 17", "+ start, third try"]
s.start = lambda rows, *key: tuple(np.array([rows[0]["true_x"], rows[0]["true_y"]]) + np.random.default_rng([s.SEED, zlib.crc32(rows[0].get("site", "").encode()) if "site" in rows[0] else 0, *key]).normal(0, s.REAL_M, 2))

if __name__ == "__main__":
    s.main()
