"""Candidate: round 14 with the repaired strips S3 (results/strips/PASS_MARKS.md): a strip moves the position, never makes the system trusted and no longer prolongs trust either. Same table of strips, same witnesses."""
from dataclasses import replace

import nav_system as nav
import nav_system_s1strips as s1
from estimator import run_filter
from witness import watch

NAME = nav.NAME + "+strips3+witness"
FILTER, GATES = replace(nav.FILTER, strips="S3"), nav.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    if not map_info or map_info["status"] != "certified":
        return nav.navigate(frames, init_xy, init_sigma_m, map_info)
    out = run_filter(s1.with_strips(frames), init_xy, init_sigma_m, replace(FILTER, map_bias_bound_m=nav.map_bound(map_info)), GATES)
    return watch(frames, [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out], GATES)


def describe():
    return dict(s1.describe(), name=NAME, filter=FILTER.as_dict(), witness="witness.py V1: a rival story of weak matches raises the protection level")
