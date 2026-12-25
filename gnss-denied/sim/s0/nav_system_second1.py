"""Candidate: round 17 (nav_system_memory1.py) with gates that listen to the matcher's second opinion (gates.GateConfig.second_margin_min, results/second_opinion/PASS_MARKS.md)."""
from dataclasses import replace

import creep
import memory
import nav_system as nav
import nav_system_memory1 as champion
import nav_system_s3witness as s3
import witness
from estimator import run_filter

NAME = champion.NAME + "+second"
FILTER, GATES = s3.FILTER, replace(champion.GATES, second_margin_min=0.03)


def navigate(frames, init_xy, init_sigma_m, map_info=None, gates=None):
    g = gates or GATES
    if not map_info or map_info["status"] != "certified":
        return champion.navigate(frames, init_xy, init_sigma_m, map_info)
    out = run_filter(frames, init_xy, init_sigma_m, replace(FILTER, map_bias_bound_m=nav.map_bound(map_info)), g)
    out = witness.watch(frames, [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out], g)
    return memory.watch(frames, creep.watch(frames, out, g), g)


def describe():
    return dict(champion.describe(), name=NAME, gates=GATES.as_dict(), second="a weak match counts if normalised cross-correlation and phase correlation point to the same place within 2 m, margin at least 0.03")
