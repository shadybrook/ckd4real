"""Candidate for round 18: round 17 (exam champion: witness, creep and memory watch over round 12's filter with strips S3) + the input "odometry lost" (nav_system_lost17.py) + "near" (estimator_near.py, results/near/PASS_MARKS.md).
The three watches only raise the level and see the same frames as before. NEAR = False gives nav_system_lost17.py bit for bit (next_check.py)."""
from dataclasses import fields, replace

import creep
import estimator_near
import memory
import nav_system as nav
import nav_system_lost17 as base
import nav_system_s3witness as s3
import witness
from lost import bridge, watch

NAME, GATES = base.NAME + "+near", base.GATES
FILTER = estimator_near.FilterConfig(**{f.name: getattr(s3.FILTER, f.name) for f in fields(s3.FILTER)}, near_m=8.0)


def navigate(frames, init_xy, init_sigma_m, map_info=None, **other):
    if not map_info or map_info["status"] != "certified":
        return base.navigate(frames, init_xy, init_sigma_m, map_info)
    frames = bridge(frames); out = estimator_near.run_filter(frames, init_xy, init_sigma_m, replace(FILTER, map_bias_bound_m=nav.map_bound(map_info), **other), GATES); out = [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]
    for test in (witness.watch, creep.watch, memory.watch):
        out = watch(test, frames, out, GATES)
    return out


def describe():
    return dict(base.describe(), name=NAME, filter=FILTER.as_dict(), near="estimator_near.py: while trusted, a match too weak for the gate counts if it lies where the filter expects it and a second one agrees")
