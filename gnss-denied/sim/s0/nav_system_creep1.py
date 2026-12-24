"""Candidate: round 15 (nav_system_s3witness.py) plus the creep test (creep.py, results/creep/PASS_MARKS.md). Position and used matches are round 15's, the level is never lower."""
import nav_system_s3witness as champion
from creep import watch

NAME = champion.NAME + "+creep"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = champion.navigate(frames, init_xy, init_sigma_m, map_info)
    return watch(frames, out, GATES) if map_info and map_info["status"] == "certified" else out


def describe():
    return dict(champion.describe(), name=NAME, creep="creep.py: a story of matches that needs a steady creep to fit the odometry's spec raises the protection level")
