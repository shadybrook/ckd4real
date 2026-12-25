"""Was the candidate "round 12 that can be told the odometry is lost"; in use since 2026-12-25, so it is nav_system.py itself. Kept for the tools that name it."""
from nav_system import FILTER, GATES, describe, map_bound, navigate                                                    # noqa: F401
from nav_system import NAME as _NAME

NAME = _NAME + "+lost"
