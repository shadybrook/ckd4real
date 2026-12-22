"""Former champion (2026-12-22), DO NOT FLY: hazardous output under a persistent attitude error (README round 5). "fused+adaptR+mapcert+refuse+confirm80" (round 4), for flights fused by frontend.py. On top of the champion:
  - fixes come from two matchers (brightness, edge direction); weak matches count when both agree on
    ground that held still in both archive years;
  - returning from "not healthy" needs an agreeing earlier fix at least 80 m away, i.e. on a patch
    that shares no ground with this one;
  - VIO heading random walk 0.11 deg/sqrt(s), from the simulated drift (1.5 deg over a 180 s loop).
Chosen on dev sites only, before the second matcher was run on any test site.
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "fused+adaptR+mapcert+refuse+confirm80"
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0, theta_rw_deg_per_sqrt_s=0.11,
                      confirm_step_m=80.0, confirm_steps=1)


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    cfg = FILTER
    if map_info:
        cfg = replace(FILTER, map_bias_bound_m=max(FILTER.map_bias_bound_m, float(map_info["map_bias_bound_m"])))
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = run_filter(frames, init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict(), map_term="certificate, widen only",
                uncertified_map="no fixes used", frontend="frontend.py: matcher_v2 + matcher_struct")
