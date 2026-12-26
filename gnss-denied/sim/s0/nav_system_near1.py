"""Candidate: the version in use plus "near": while the position is trusted, a match too weak for the gate counts if it lies where the filter expects it. results/near/PASS_MARKS.md"""
from dataclasses import fields, replace

import estimator_near
import nav_system as now
from lost import bridge

NAME, GATES, map_bound = now.NAME + "+near", now.GATES, now.map_bound
FILTER = estimator_near.FilterConfig(**{f.name: getattr(now.FILTER, f.name) for f in fields(now.FILTER)}, near_m=8.0)


def navigate(frames, init_xy, init_sigma_m, map_info=None, **other):
    cfg = replace(FILTER, **other, **(dict(map_bias_bound_m=map_bound(map_info)) if map_info else {}))
    if not map_info or map_info["status"] != "certified":
        frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = estimator_near.run_filter(bridge(frames), init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(now.describe(), name=NAME, filter=FILTER.as_dict())
