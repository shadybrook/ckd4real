"""Candidate: round 16 (nav_system_creep1.py) plus the memory test (memory.py, results/stuck/PASS_MARKS.md). Position and used matches are round 16's, the level is never lower."""
import nav_system_creep1 as champion
from memory import watch

NAME = champion.NAME + "+memory"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = champion.navigate(frames, init_xy, init_sigma_m, map_info)
    return watch(frames, out, GATES) if map_info and map_info["status"] == "certified" else out


def describe():
    return dict(champion.describe(), name=NAME, memory="memory.py: a story that contradicts an earlier or later one, by more than the odometry's spec allows, needs three times its ground to be believed")
