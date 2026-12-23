"""CANDIDATE round 11, against creeps: the champion plus Anchors (estimator.py). Copies of the filter that stopped listening to fixes 10-60 s ago fly on by
odometry alone; if the main filter has moved away from one by more than their covariances allow, the fixes since then are disowned. After an alarm the
disowned story needs 15 independent patches (1.2 km) to come back.
Gate 9.21 is chi-square 99 % for 2 degrees of freedom. It was picked AFTER seeing gates 13.8, 9 and 6 on dev and on the random flights; 12 filter variants were
tried in all, none on test sites. Also tried: solution separation in the protection level (anchor_pl_k 1-3), too expensive (dev 29.5 % -> 22.3 % or less).
KNOWN LIMITS: (1) a creep that starts before the filter trusts anything looks like the 2 deg heading error the VIO is allowed to have, until the vehicle has
turned; most of what is left is this. (2) At 0.3 m/s the alarm comes after about 53 s, when the error is already 15 m.
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "fused+relevel+attitude+conflict+memory+unproven8+anchors+skeptic+mapcert4+refuse+confirm80"
MAP_BOUND_MIN_M = 4.0      # owner's decision 2026-12-23; the certificate alone promised too little at 4 of 49 sites with lidar
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0, theta_rw_deg_per_sqrt_s=0.11,
                      confirm_step_m=80.0, confirm_steps=1,
                      attitude=True, attitude_tau_s=180.0, sigma_fix_m=1.0,
                      conflict=True, skeptic=0.5, remember=True, unproven_ratio=8.0,
                      anchor_gate=9.21, anchor_patches=5)         # see above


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
