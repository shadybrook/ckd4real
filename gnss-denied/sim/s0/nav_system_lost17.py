"""Candidate: round 17 (nav_system_memory1.py) that can be told the odometry is lost (lost.py, results/lost/PASS_MARKS.md). Without such a frame it is round 17: the same filter and the same three tests in the same order."""
from dataclasses import replace

import creep
import memory
import nav_system as nav
import nav_system_memory1 as champion
import nav_system_s3witness as s3
import witness
from estimator import run_filter
from lost import bridge, watch

NAME, GATES, describe = champion.NAME + "+lost", champion.GATES, champion.describe


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    if not map_info or map_info["status"] != "certified":
        return champion.navigate(frames, init_xy, init_sigma_m, map_info)        # lays the bridge itself (nav_system.navigate)
    frames = bridge(frames)
    out = run_filter(frames, init_xy, init_sigma_m, replace(s3.FILTER, map_bias_bound_m=nav.map_bound(map_info)), GATES); out = [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]
    for test in (witness.watch, creep.watch, memory.watch):
        out = watch(test, frames, out, GATES)
    return out
