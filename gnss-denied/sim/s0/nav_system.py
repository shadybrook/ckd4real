"""CHAMPION (promoted 2026-12-22) "v2+kf+adaptR+mapcert-widen+refuse": the champion, plus: no map fixes from an
UNCERTIFIED map. Such a map could not be registered even against other years of the same place
(data/certify_maps.py), so a confident match on it is not evidence. The position then runs on VIO
only and the protection level grows honestly. No new constants: the certificate status already exists.
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "v2+kf+adaptR+mapcert-widen+refuse"
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0)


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
                uncertified_map="no fixes used")
