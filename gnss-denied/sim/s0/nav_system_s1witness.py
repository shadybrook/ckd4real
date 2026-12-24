"""Candidate: the champion with strips (nav_system_s1strips.py) plus weak matches as witnesses (witness.py, results/witness/PASS_MARKS.md). Position and used matches are the champion's, the level is never lower."""
import nav_system_s1strips as champion
from witness import watch

NAME = champion.NAME + "+witness"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = champion.navigate(frames, init_xy, init_sigma_m, map_info)
    return watch(frames, out, GATES) if map_info and map_info["status"] == "certified" else out


def describe():
    return dict(champion.describe(), name=NAME, witness="witness.py V1: a rival story of weak matches raises the protection level")
