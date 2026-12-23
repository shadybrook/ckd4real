"""Fly a campaign set with a candidate system in place of the champion, without promoting it.
Usage: python fly_candidate.py nav_system_r9 --set attack_lost_r9 [--workers 4]
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
name = sys.argv.pop(1)
sys.modules["nav_system"] = importlib.import_module(name)                       # before campaign and online import it; workers are forked

import campaign                                                                 # noqa: E402
import online                                                                   # noqa: E402

assert online.FILTER is sys.modules["nav_system"].FILTER
print("flying", sys.modules["nav_system"].NAME, flush=True)
campaign.main()
