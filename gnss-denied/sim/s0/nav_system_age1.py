"""Candidate: round 17 (nav_system_memory1.py) with a filter whose old story ages (estimator.Conflict.tells_apart, results/stories/PASS_MARKS.md)."""
from dataclasses import replace

import creep
import memory
import nav_system as nav
import nav_system_memory1 as champion
import nav_system_s3witness as s3
import witness
from estimator import run_filter

NAME = champion.NAME + "+ages"
FILTER, GATES = replace(s3.FILTER, story_ages=1), champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None, ages=None):
    if not map_info or map_info["status"] != "certified":
        return champion.navigate(frames, init_xy, init_sigma_m, map_info)
    out = run_filter(frames, init_xy, init_sigma_m, replace(FILTER, story_ages=FILTER.story_ages if ages is None else ages, map_bias_bound_m=nav.map_bound(map_info)), GATES)
    out = witness.watch(frames, [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out], GATES)
    return memory.watch(frames, creep.watch(frames, out, GATES), GATES)


def describe():
    return dict(champion.describe(), name=NAME, filter=FILTER.as_dict(), ages="a rival story is refused only while the odometry can tell it from the accepted one")
