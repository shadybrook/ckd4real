"""Step 1 of PASS_MARKS.md: the stored Veraval flights with a heading that is right. Run in sim/s0: python ../../results/heading/ceiling.py fly day|hard OUT_DIR | score OUT_DIR"""
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parents[1] / "sim" / "s0"))
import india_real as R                                                           # noqa: E402
import online                                                                    # noqa: E402

BLOCKS, TOLD_DEG = ("VER-5", "VER-7", "VER-8"), 0.3; STORED = R.OUT


def right_heading():
    errors, draw = R.attitude.persistent_errors, R.draw; R.SECOND = 2
    R.attitude.persistent_errors = lambda *a, **q: errors(*a, **q) * np.array([1.0, 1.0, 0.0])                                 # same draws, heading error taken out
    R.draw = lambda level, k: {x: v for x, v in draw(level, k).items() if x != "compass"}
    c = online.FILTER; online.FILTER = replace(c, yaw_sigma_deg=TOLD_DEG, yaw_white_deg=min(c.yaw_white_deg, TOLD_DEG))


def score(d):
    print("| Level | Flights | Matched, before / right heading | Trusted, before / right | times | under 10 m | Hazardous / misleading |\n|" + "---|" * 7)
    for level in ("day", "hard"):
        F = [p for b in BLOCKS if (p := d / f"{level}_second2" / f"{b}.npz").exists()]; A, B = [], []
        for p in F:
            new, old = np.load(p), np.load(STORED / f"{level}_second2" / p.name); K = [k for k in new.files if k.endswith("/rows")]; assert K == [k for k in old.files if k.endswith("/rows")]
            for k in K:
                assert np.array_equal(new[k][:, 1:3], old[k][:, 1:3]); A.append(R.measure(old[k])); B.append(R.measure(new[k]))
        if A:
            s = lambda M, k: sum(m[k] for m in M); n = s(A, "frames"); t = lambda M, k: 100 * s(M, k) / n
            print(f"| {level} | {len(A)} | {t(A, 'accepted'):.1f} / {t(B, 'accepted'):.1f} % | {t(A, 'trusted'):.1f} / {t(B, 'trusted'):.1f} % | {s(B, 'trusted') / s(A, 'trusted'):.2f} | {t(A, 'under10'):.1f} / {t(B, 'under10'):.1f} % | {s(B, 'hazardous')} / {s(B, 'misleading')} |")


if __name__ == "__main__":
    if sys.argv[1] == "fly":
        shift = R.offsets(); right_heading(); R.OUT = Path(sys.argv[3]); R.offsets = lambda: shift; R.fly_all("dev", sys.argv[2], list(BLOCKS), None, 4)
    else:
        score(Path(sys.argv[2]))
