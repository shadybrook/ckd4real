"""FORMER CHAMPION (adopted by the owner 2026-12-23 against the locked rule, replaced the same day by round 11) "...+conflict+memory+unproven8+skeptic+mapcert4+...".
nav_system_v13map4, plus: as long as no story was ever accepted, a rival needs 8 instead of 3 times the independent ground (estimator.Conflict.proven).
For it: closed loop, hover then wrong match, 10 of 10 captured -> 0 of 10 (flown as nav_system_r9, i.e. without the 4 m minimum); 780 random flights,
injected 6,840 -> 5,546. Against it: exam dev 60 s hazards 708 -> 818, so the rule says REJECT. See README, "Owner's decisions 2026-12-23".
KNOWN HOLE: a wrong fix that creeps away slowly is followed while healthy (stress_ramp.py on branch realism/wave2, 51 of 60 dev flights).
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "fused+relevel+attitude+conflict+memory+unproven8+skeptic+mapcert4+refuse+confirm80"
MAP_BOUND_MIN_M = 4.0      # owner's decision 2026-12-23; the certificate alone promised too little at 4 of 49 sites with lidar
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0, theta_rw_deg_per_sqrt_s=0.11,
                      confirm_step_m=80.0, confirm_steps=1,
                      attitude=True, attitude_tau_s=180.0, sigma_fix_m=1.0,
                      conflict=True, skeptic=0.5, remember=True, unproven_ratio=8.0)


def map_bound(map_info):
    """The map term of the protection level, metres. Used by everything that runs this filter (px4/online.py, dev tools)."""
    return max(MAP_BOUND_MIN_M, float(map_info["map_bias_bound_m"]))


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    cfg = FILTER
    if map_info:
        cfg = replace(FILTER, map_bias_bound_m=map_bound(map_info))
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = run_filter(frames, init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict(), map_term=f"certificate, at least {MAP_BOUND_MIN_M:g} m",
                uncertified_map="no fixes used", frontend="frontend.py: matcher_v2 + matcher_struct; relevel.py: terrain height at the matched patch")
