"""The memory test (sim/s0/memory.py, results/stuck/PASS_MARKS.md) live, on top of round16.Filter16: it only ever raises the level. Test: python round17.py [--workers 2]   (equals nav_system_memory1.navigate exactly, dev sites)"""
import round16
from gates import stage1
from memory import Memory
from nav_system import GATES

NAME = round16.NAME + "+memory"                                                  # as nav_system_memory1.NAME (tested)


class Filter17(round16.Filter16):
    def __init__(self, init_xy, init_sigma_m, map_info):
        super().__init__(init_xy, init_sigma_m, map_info); self.memory = Memory()

    def step(self, f):
        o = super().step(f); f = self.prev
        if f.get("odo_lost"):
            self.memory = Memory()
        elif self.certified:
            o["memory"] = self.memory.step(f["t"], (f["odo_x"], f["odo_y"]), (f["v2_est_x"], f["v2_est_y"]) if stage1(f, GATES)[0] else None, o["used"], o["pl"]); o["pl"] = max(o["pl"], o["memory"])
        return o


if __name__ == "__main__":
    round16.check(Filter17, NAME, "nav_system_memory1")
