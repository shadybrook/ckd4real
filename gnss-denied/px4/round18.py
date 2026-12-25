"""The start as evidence, third try (sim/s0/start.py, results/stuck/PASS_MARKS.md), live, on top of round17.Filter17: it only ever raises the level.
Test: python round18.py [--workers 2]   (equals nav_system_start1.navigate exactly on dev sites, told a start known to 3 m; it is off by more there, so the test has something to do)"""
import math

import round17
from gates import stage1
from nav_system import GATES
from start import FIELDS, MemoryStart

NAME = round17.NAME + "+start"                                                   # as nav_system_start1.NAME (tested)


class Filter18(round17.Filter17):
    def __init__(self, init_xy, init_sigma_m, map_info):
        super().__init__(init_xy, init_sigma_m, map_info); self.start = MemoryStart(init_xy, init_sigma_m)

    def step(self, f):
        o = super().step(f)
        if self.certified:
            o["start"] = self.start.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, GATES)[0] else None, o["used"], o["pl"], [math.nan if f.get(k) in (None, "") else float(f[k]) for k in FIELDS])
            o["pl"] = max(o["pl"], o["start"])
        return o


if __name__ == "__main__":
    import evaluate_gauntlet as eg
    import round16
    eg.INIT_SIGMA_M = 3.0
    round16.check(Filter18, NAME, "nav_system_start1")
