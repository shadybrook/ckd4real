"""Candidate "fused+relevel+mht+mapcert+refuse": multi-hypothesis filter (estimator_mht.py), dev sites only."""

from dataclasses import replace

from estimator_mht import MHTConfig, run_mht

NAME = "fused+relevel+mht+mapcert+refuse"
FILTER = MHTConfig()


def navigate(frames, init_xy, init_sigma_m, map_info=None, **over):
    cfg = replace(FILTER, **over)
    if map_info:
        cfg = replace(cfg, map_bias_bound_m=float(map_info["map_bias_bound_m"]))
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out = run_mht(frames, init_xy, init_sigma_m, cfg)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, filter=FILTER.as_dict(), map_term="certificate, as measured",
                uncertified_map="no fixes used", frontend="frontend.py + relevel.py, plus weak matches as soft evidence")
