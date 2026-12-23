"""CHAMPION (promoted 2026-12-23) "fused+relevel+attitude+conflict+memory+skeptic+mapcert+refuse+confirm80" (round 8). The round-7 champion, plus memory
(estimator.Conflict.remember): matches it could not yet confirm count as evidence, so a wrong match that contradicts them is a suspect.
Found by the closed loop (hover, then a wrong match: captured 10 of 10). Chosen on dev and random development sites only.
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "fused+relevel+attitude+conflict+memory+skeptic+mapcert+refuse+confirm80"
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0, theta_rw_deg_per_sqrt_s=0.11,
                      confirm_step_m=80.0, confirm_steps=1,
                      attitude=True, attitude_tau_s=180.0, sigma_fix_m=1.0,
                      conflict=True, skeptic=0.5, remember=True)


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    cfg = FILTER
    if map_info:
        cfg = replace(FILTER, map_bias_bound_m=float(map_info["map_bias_bound_m"]))
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = run_filter(frames, init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict(), map_term="certificate, as measured",
                uncertified_map="no fixes used", frontend="frontend.py: matcher_v2 + matcher_struct; relevel.py: terrain height at the matched patch")
