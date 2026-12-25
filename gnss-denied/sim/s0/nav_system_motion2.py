"""Tried and dropped, not in use: round 12 (nav_system.py) with two more terms in the promised level, against odometry that is wrong without saying so (waves, crops, traffic under the camera).
Estimate, matches used and alarms are round 12's own; the level is never lower. Added:
  time: V_MPS times (time since the last used match - GRACE_S);
  pull: GAIN times (size of the mean innovation of the matches of the last 10 s - FREE_M). Matches that keep pulling the same way say the odometry (or the matches) is steadily wrong, and by how much.
        At least 3 matches; with fewer the last value holds. ONLY_USED: only matches the filter used; otherwise all that pass the first gates.
Innovation = match minus the filter's prediction (its last position plus the odometry's step, turned and scaled as the filter believes). Marks and result: results/weather/PASS_MARKS.md, "harder test"."""
import math
from dataclasses import replace

import numpy as np

import nav_system
from estimator import J, run_filter
from gates import stage1
from nav_system import FILTER, GATES, map_bound

FORM = None                                                                      # (V_MPS, GRACE_S, GAIN, FREE_M, ONLY_USED); none was allowed, see the result: not usable as it is
WINDOW_S, FEWEST = 10.0, 3
NAME = nav_system.NAME + "+motion2"


def extra(t, used, nu, form):
    """Metres to add to each output. nu: innovation (x, y) of each frame, None without a match."""
    v, grace, gain, free, only = form; last, near, pull, out = t[0], [], 0.0, []
    for x, u, n in zip(t, used, nu):
        last = x if u else last
        if n is not None and (u or not only):
            near.append((x, *n))
        near = [q for q in near if x - q[0] < WINDOW_S - 1e-6]
        if len(near) >= FEWEST:
            pull = math.hypot(sum(q[1] for q in near), sum(q[2] for q in near)) / len(near)
        out.append(v * max(0.0, x - last - grace) + gain * max(0.0, pull - free))
    return out


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    cfg = replace(FILTER, map_bias_bound_m=map_bound(map_info)) if map_info else FILTER
    if not map_info or map_info["status"] != "certified":
        frames = [dict(f, v2_reason="map_uncertified") for f in frames]
    out, nu = run_filter(frames, init_xy, init_sigma_m, cfg, GATES), []           # as nav_system.navigate; heading and scale are needed too
    for i, f in enumerate(frames):
        p = np.array(init_xy, float)
        if i:
            o, d = out[i - 1], np.array([f["odo_x"] - frames[i - 1]["odo_x"], f["odo_y"] - frames[i - 1]["odo_y"]]); p = np.array([o["est_x"], o["est_y"]]) + d - (J @ d) * math.radians(o["theta_deg"]) - d * o["scale"]
        nu.append((f["v2_est_x"] - p[0], f["v2_est_y"] - p[1]) if stage1(f, GATES)[0] else None)
    add = extra([f["t"] for f in frames], [o["used"] for o in out], nu, FORM)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"] + a, used=o["used"]) for o, a in zip(out, add)]
