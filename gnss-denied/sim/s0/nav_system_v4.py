"""Candidate "v2+kf+adaptR+mapcert": the champion, with the map term of the protection level taken
from the site's map certificate (data/certify_maps.py: archive imagery only) instead of NAIP's
blanket 6 m. An uncertified map keeps 6 m. Everything else is the champion unchanged.
"""

import math
from dataclasses import replace

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "v2+kf+adaptR+mapcert"
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0)


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    cfg = FILTER if not map_info else replace(FILTER, map_bias_bound_m=float(map_info["map_bias_bound_m"]))
    out = run_filter(frames, init_xy, init_sigma_m, cfg, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict(), map_term="certificate")
