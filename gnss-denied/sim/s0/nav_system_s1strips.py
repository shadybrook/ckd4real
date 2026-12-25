"""Candidate: round 12 (nav_system.py) plus strips in their own channel, form S1 (results/strips/PASS_MARKS.md). A strip adds up the matchers' evidence over 400 m of ground. It moves the
position, never vouches for a single match and never makes the system trusted (estimator.hear_strip).

The strips come from the flight's own pictures, like the single matches. Until 2026-12-24 14:20 UTC this module read them from a table made beforehand (strip_exam.py), and the exam's attacks did not reach them.
Since the owner toughened the exam, the exam hands them out (evaluate_gauntlet.with_strips), attacks included; with_strips below stays for the dev tools. On a map without a passed map check neither strips nor single matches are used."""
import hashlib
from dataclasses import replace
from pathlib import Path

import numpy as np

import nav_system as nav
from estimator import FIX_FIELDS, run_filter

NAME = nav.NAME + "+strips1"
FILTER, GATES = replace(nav.FILTER, strips="S1"), nav.GATES
TABLE = Path(__file__).resolve().parents[2] / "results" / "strips" / "exam_strips.npz"
_table = {}


def key(frames):
    """Time, odometry and the onboard sensitivities (all sites of the exam fly the same six loops, so odometry alone does not tell flights apart). No attack changes these."""
    return hashlib.sha256(np.array([[f[c] for c in ("t", "odo_x", "odo_y", *FIX_FIELDS)] for f in frames], float).tobytes()).hexdigest()[:24]


def with_strips(frames):
    if not _table:
        with np.load(TABLE) as z:
            _table.update({k: z[k] for k in z.files})
    frames = [dict(f) for f in frames]
    for r in _table[key(frames)]:                                   # frame, then position and sensitivity as estimator.strip_fix reads them
        frames[int(r[0])]["reason"] = "strip:" + " ".join(repr(float(q)) for q in r[1:])
    return frames


def navigate(frames, init_xy, init_sigma_m, map_info=None):
    if not map_info or map_info["status"] != "certified":
        return nav.navigate(frames, init_xy, init_sigma_m, map_info)
    out = run_filter(frames, init_xy, init_sigma_m, replace(FILTER, map_bias_bound_m=nav.map_bound(map_info)), GATES)
    return [dict(est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for o in out]


def describe():
    return dict(nav.describe(), name=NAME, filter=FILTER.as_dict(), strips=dict(table_sha256=hashlib.sha256(TABLE.read_bytes()).hexdigest(), made_by="strip_exam.py", form="S1"))
