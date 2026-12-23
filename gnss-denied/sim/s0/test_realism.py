"""Checks for realism.py. Run: python test_realism.py"""
import json
import numpy as np
import evaluate_gauntlet as eg
import realism
from evaluate_v2 import load


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def main():
    rows = load(eg.GAUNTLET / "amboy" / "loop003" / "frames.csv"); zero = dict(offset_ms=0.0, jitter_ms=0.0, drift_ms_per_min=0.0)
    z = realism.apply_timing(rows, 3, zero)
    check(all(a[q] == b[q] for a, b in zip(rows, z) for q in a), "zero timing error returns the flight unchanged")
    a = realism.apply_timing(rows, 3, dict(zero, offset_ms=50.0)); v = [np.hypot(p["true_x"] - q["true_x"], p["true_y"] - q["true_y"]) for p, q in zip(a, rows)]
    check(0.35 < np.median(v) < 0.65, f"50 ms at 10 m/s moves truth by {np.median(v):.2f} m")
    loop, S = realism.loop_of(3), []
    import attitude
    for i in range(0, 300, 7):
        r0, rd = loop.state(rows[i]["t"])[2], loop.state(rows[i]["t"] + 0.05)[2]; h = 100.0
        exact = lambda r: attitude.boresight(r)[:2] * h / -attitude.boresight(r)[2]
        w = realism._rotvec(r0.T @ rd); y = w[2] / r0[2, 2]; e = np.array([w[0] - r0[2, 0] * y, w[1] - r0[2, 1] * y, y])
        S.append(np.linalg.norm((exact(r0) - exact(rd)) - attitude.sensitivity(rd, h)[:, :3] @ e))
    check(max(S) < 0.01, f"attitude change as fix shift: linear equals exact geometry within {max(S):.4f} m")
    d = [realism.draw("R2", k) for k in range(2000)]
    check(all(0 <= x["offset_ms"] <= 60 for x in d) and abs(np.mean([x["offset_ms"] for x in d]) - 30) < 1.5 and realism.draw("R2", 5) == realism.draw("R2", 5), "draws are in range and repeatable")
    print("REALISM CHECKS PASSED")


if __name__ == "__main__":
    main()
