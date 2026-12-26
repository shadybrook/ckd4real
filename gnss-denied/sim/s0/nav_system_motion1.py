"""Tried and dropped, not in use (on the harder test it removes 10 of 133 hazardous runs): round 12 (nav_system.py) with one more term in the promised level, against odometry that is wrong without saying so (waves, crops, traffic under the camera).
Estimate, matches used and alarms are round 12's own, bit by bit; the level is never lower: + V_MPS times (time since the last used match - GRACE_S), nothing during the grace time.
Marks and result: results/weather/PASS_MARKS.md, "level against silent odometry errors"."""
import nav_system
from nav_system import FILTER, GATES, map_bound                                  # noqa: F401 (same interface as nav_system)

V_MPS, GRACE_S = 0.5, 20.0                                                      # chosen on VER-1 and VER-2 by the rule in the marks
NAME = nav_system.NAME + "+motion1"


def extra(t, used, v, grace):
    """Metres to add to each output."""
    out, last = [], t[0]
    for x, u in zip(t, used):
        last = x if u else last; out.append(v * max(0.0, x - last - grace))
    return out


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = nav_system.navigate(frames, init_xy, init_sigma_m, map_info); add = extra([f["t"] for f in frames], [o["used"] for o in out], V_MPS, GRACE_S)
    return [dict(o, pl=o["pl"] + a) for o, a in zip(out, add)]
