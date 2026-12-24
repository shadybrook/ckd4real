"""Candidate: round 12 (nav_system.py) that can be told the odometry is lost (lost.py, results/lost/PASS_MARKS.md). Without such a frame it is round 12."""
import nav_system as champion
from lost import bridge

NAME, GATES, describe = champion.NAME + "+lost", champion.GATES, champion.describe


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    return champion.navigate(bridge(frames), init_xy, init_sigma_m, map_info)
