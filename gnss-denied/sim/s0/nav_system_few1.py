"""Candidate: round 17 (nav_system_memory1.py) plus few.py: no trust on ground that has hardly given a match (results/few/PASS_MARKS.md). Position and used matches are round 17's, the level is never lower."""
import nav_system_memory1 as champion
from few import watch

NAME = champion.NAME + "+few"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    return watch(frames, champion.navigate(frames, init_xy, init_sigma_m, map_info), GATES)


def describe():
    return dict(champion.describe(), name=NAME, few="few.py: 15 m or more unless a fifth of the pictures between 180 and 60 s ago gave a match")
