"""Round 16 plus the memory test with the start as evidence (memory.py, results/stuck/PASS_MARKS.md, second try). With a start known no better than 5 m, as in the exam (25 m), it is nav_system_memory1.py bit for bit."""
import memory
import nav_system_creep1 as champion

NAME = champion.NAME + "+memory+start"
GATES = champion.GATES


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    out = champion.navigate(frames, init_xy, init_sigma_m, map_info)
    return memory.watch(frames, out, GATES, (tuple(init_xy), init_sigma_m)) if map_info and map_info["status"] == "certified" else out


def describe():
    return dict(champion.describe(), name=NAME, memory="memory.py: stories that contradict each other need three times the ground; a start known better than 5 m is never outweighed")
