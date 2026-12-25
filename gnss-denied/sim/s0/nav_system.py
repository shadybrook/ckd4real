"""Round 12, champion since 2026-12-23 by the locked rule = round 11 (nav_system_v15anchors.py) plus one term in the protection level: 0.05 m/s (S1's VIO spec, not tuned)
times the time since the last used match. Why: without matches a constant VIO error adds up, 0.05 m/s; the champion's level grew by 0.01 m/s. In 122 flights in PX4 at random sites
51 of 53 hazardous outputs came more than 60 s after the last used match. The estimate, the matches used and the alarms are bit-identical; the level is never lower.
Two forms were tried (results/vio_drift/PASS_MARKS.md): the exact effect of such an error on the estimate (pl_vio_mps) removes all of it, but costs 1.9 points of availability on the 780 random
flights, over the limit of 1.0 set before. This is the simple form (pl_vio_age_mps).
Since 2026-12-25 (owner's decision, results/lost/PASS_MARKS.md, five of six marks met) a frame may say odo_lost: the step into it is not valid. The filter then lays the last speed over it, widens the level at once and
trusts nothing until matches over fresh ground confirm the position again. Without such a frame every output is bit-identical to round 12.
KNOWN LIMITS: a wrong match that starts together with the loss can be believed afterwards (the missed mark, N4); those of round 11 (anchors), and: after a hover with matches, heading and scale have taken in part of the VIO error; the level does not show that. The ground lock removes the cause.
"""
import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig
from lost import bridge

NAME = "fused+relevel+attitude+conflict+memory+unproven8+anchors+skeptic+coast+mapcert4+refuse+confirm80"
MAP_BOUND_MIN_M = 4.0      # owner's decision 2026-12-23; the certificate alone promised too little at 4 of 49 sites with lidar
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0, theta_rw_deg_per_sqrt_s=0.11,
                      confirm_step_m=80.0, confirm_steps=1,
                      attitude=True, attitude_tau_s=180.0, sigma_fix_m=1.0,
                      conflict=True, skeptic=0.5, remember=True, unproven_ratio=8.0,
                      anchor_gate=6.0, anchor_vio_mps=0.05, anchor_patches=5,         # round 11, against creeping wrong matches
                      pl_vio_age_mps=0.05)                                         # see above


def map_bound(map_info):
    """The map term of the protection level, metres. Used by everything that runs this filter (px4/online.py, dev tools)."""
    return max(MAP_BOUND_MIN_M, float(map_info["map_bias_bound_m"]))


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    """map_info: the map check's result (data/certify_maps.py). It is required: without one, or with one that failed, no match is used (results/mapcheck/PASS_MARKS.md)."""
    cfg = replace(FILTER, map_bias_bound_m=map_bound(map_info)) if map_info else FILTER
    if not map_info or map_info["status"] != "certified":
        frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = run_filter(bridge(frames), init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict(), map_term=f"certificate, at least {MAP_BOUND_MIN_M:g} m",
                uncertified_map="no fixes used", lost_odometry="told by odo_lost (lost.py)", frontend="frontend.py: matcher_v2 + matcher_struct; relevel.py: terrain height at the matched patch")
