"""Round 17 (nav_system_memory1.py) plus the start as evidence, third try (start.py, results/stuck/PASS_MARKS.md). With the exam's start (known to 25 m) it equals round 17 in every number."""
import start
from nav_system_memory1 import *                                                 # noqa: F401,F403
from nav_system_memory1 import GATES, NAME as BEFORE, navigate as before

NAME = BEFORE + "+start"


def navigate(rows, init_xy, init_sigma_m, **kw):
    out = before(rows, init_xy, init_sigma_m, **kw)
    return out if (kw.get("map_info") or {}).get("status") != "certified" else start.watch(rows, out, GATES, (init_xy, init_sigma_m))
