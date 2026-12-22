"""Former champion (2026-12-22, superseded by mapcert-widen) "v2+kf+adaptR". The improvement loop changes nav_system.py only.

evaluate_gauntlet.py (locked) calls navigate() on logged per-frame matcher features and scores
what comes back. A candidate may change anything here (gates, filter, new cues computed from the
logged features), but it must stay causal: output k may depend only on frames 0..k.
Changes to the matcher itself need the gauntlet re-flown (gauntlet.py), since its features are logged.

Candidate "v2+kf+adaptR": as v2+kf, but the filter learns the fix noise from its last 20 used
innovations (covariance matching, floor 1.5 m, cap 5 m).
"""

import math

from estimator import FilterConfig, run_filter
from gates import GateConfig

NAME = "v2+kf+adaptR"
GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)
FILTER = FilterConfig(adapt_window=20, sigma_fix_max_m=5.0)


def navigate(frames, init_xy, init_sigma_m):
    """frames: time-ordered dicts (evaluate_v2.load rows). Returns per frame dict(est_x, est_y, pl)."""
    out = run_filter(frames, init_xy, init_sigma_m, FILTER, GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(name=NAME, gates=GATES.as_dict(), filter=FILTER.as_dict())
