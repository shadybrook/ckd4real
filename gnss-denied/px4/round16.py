"""The creep test (sim/s0/creep.py, results/creep/PASS_MARKS.md) live, on top of round14.Filter14: one frame at a time, it only ever raises the level. Test: python round16.py [--workers 2]   (equals nav_system_creep1.navigate exactly, dev sites)"""
import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
import round14                                                                   # noqa: E402
from creep import CreepTest                                                      # noqa: E402
from gates import stage1                                                         # noqa: E402
from nav_system import GATES                                                     # noqa: E402

NAME = round14.NAME + "+creep"                                                   # as nav_system_creep1.NAME (tested)


class Filter16(round14.Filter14):
    def __init__(self, init_xy, init_sigma_m, map_info):
        super().__init__(init_xy, init_sigma_m, map_info); self.creep = CreepTest()

    def step(self, f):
        o = super().step(f); f = self.prev
        if f.get("odo_lost"):
            self.creep = CreepTest()
        elif self.certified:
            o["creep"] = self.creep.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, GATES)[0] else None, o["used"]); o["pl"] = max(o["pl"], o["creep"])
        return o


def same(a):
    """One dev flight: the live filter's outputs must equal the exam version's, every number. a: site, loop, attack, live filter class, its name, module of the exam's version."""
    import importlib
    import evaluate_gauntlet as eg
    from evaluate_v2 import load
    site, k, kind, live, name, module = a; exam = importlib.import_module(module); info = eg.map_info(site)
    with np.load(eg.STRIPS) as z:
        rows = eg.with_strips(load(eg.GAUNTLET / site / f"loop{k:03d}" / "frames.csv"), z)
    if kind != "natural":
        rows = eg.mislead_strips(rows, eg.inject(rows, eg.INJECT[kind], np.random.default_rng([1, k, len(site)])))
    assert name == exam.NAME, (name, exam.NAME); init = (rows[0]["prior_x"], rows[0]["prior_y"]); rows = eg.hide_truth(rows); want = exam.navigate(rows, init, eg.INIT_SIGMA_M, map_info=info); f, n, up, T = live(init, eg.INIT_SIGMA_M, info), 0, 0, []
    for r, w in zip(rows, want):
        t = time.perf_counter(); g = f.step(r); T.append(time.perf_counter() - t); assert all(g[q] == w[q] for q in ("est_x", "est_y", "pl", "used")), (site, k, kind, r["t"], g, w); n += 1; up += 0 < max(g.get("creep", 0.0), g.get("memory", 0.0)) >= g["pl"]
    return n, up, float(np.percentile(T, 99))


def check(live, name, module):
    from seq_surfaces import dev_sites
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    with Pool(a.workers) as p:
        R = p.map(same, [(s, k, q, live, name, module) for s in dev_sites() for k in range(6) for q in ("natural", "stuck_60s", "creep_36m_120s")], chunksize=1)
    print(f"{len(R)} flights, {sum(r[0] for r in R)} frames: position, level and used matches identical to {module}; its tests set the level in {sum(r[1] for r in R)} frames; everything after the matcher within {max(r[2] for r in R) * 1000:.0f} ms per frame (99 %, slowest flight)")


if __name__ == "__main__":
    check(Filter16, NAME, "nav_system_creep1")
