"""Candidate, second try: gates that listen to the matcher's second opinion (nav_system_second1.py) together with the start as evidence (start.py), results/second_opinion/PASS_MARKS.md. With a start known to more than 5 m it is nav_system_second1."""
import nav_system_second1 as champion
from start import watch

NAME = champion.NAME + "+start"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = champion.navigate(frames, init_xy, init_sigma_m, map_info)
    return watch(frames, out, GATES, (init_xy, init_sigma_m)) if map_info and map_info["status"] == "certified" else out


def describe():
    return dict(champion.describe(), name=NAME, start="start.py: a story of matches that contradicts the known start is not trusted")
