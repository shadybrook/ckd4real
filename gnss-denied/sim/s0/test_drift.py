"""Checks for estimator.Drift: the protection level carries what a constant VIO velocity error does to the estimate. Run: python test_drift.py

1. The term is right: fly the same synthetic flight without and with a real VIO error, in 12 directions; the largest shift of the estimate equals the term.
2. Nothing else changes: estimate, matches used and reasons bit-identical, protection level never lower.
3. Steps measured by the ground lock add nothing; the simple form (time since the last used fix) counts seconds."""
import math
from dataclasses import replace

import numpy as np

import nav_system
from estimator import run_filter
from test_estimator import check, flight, wrong

V, G = 0.05, nav_system.GATES
CFG = replace(nav_system.FILTER, map_bias_bound_m=4.0, pl_vio_age_mps=0.0)                      # round 11, without the term


def go(frames, cfg, init_sigma=3.0):
    return run_filter(frames, (frames[0]["true_x"] + 1.0, frames[0]["true_y"] - 1.0), init_sigma, cfg, G)


def pushed(frames, a, v=V):
    """The same flight with a VIO that also reports v m/s in direction a."""
    return [dict(f, odo_x=f["odo_x"] + v * (f["t"] - frames[0]["t"]) * math.cos(a), odo_y=f["odo_y"] + v * (f["t"] - frames[0]["t"]) * math.sin(a)) for f in frames]


def holes(frames, spans):
    return [dict(f, v2_reason="no_fix") if any(a <= f["t"] < b for a, b in spans) else f for f in frames]


def main():
    # yes/no rules (confirmation after 80 m of odometry, alarms) and the learned fix noise react to the error itself, a frame earlier or later: not part of the claim
    fixed = replace(CFG, adapt_window=0, anchor_gate=0.0, confirm_step_m=0.0, skeptic=0.0, conflict=False, remember=False)
    for name, spans in (("fixes all the time", []), ("no fixes from 60 to 150 s", [(60, 150)]), ("two gaps", [(40, 90), (120, 160)])):
        F = holes(flight(seed=5), spans)
        base, term = go(F, fixed), np.array([o["pl"] for o in go(F, replace(fixed, pl_vio_mps=V))]) - np.array([o["pl"] for o in go(F, fixed)])
        shift, same = np.zeros(len(F)), True
        for a in np.arange(12) * math.pi / 6:
            o = go(pushed(F, a), fixed)
            same &= [q["used"] for q in o] == [q["used"] for q in base]
            shift = np.maximum(shift, [math.hypot(q["est_x"] - b["est_x"], q["est_y"] - b["est_y"]) for q, b in zip(o, base)])
        gap = np.abs(shift - term).max()
        check(same and gap < 0.05 * term.max() + 0.02, f"{name}: largest shift {shift.max():.2f} m, term {term.max():.2f} m, never further apart than {gap:.3f} m")
    for name, F in (("natural", holes(flight(seed=7), [(50, 130)])), ("wrong match for 30 s", wrong(flight(seed=8), 160, 60, (40.0, 25.0))), ("creep", None)):
        if F is None:                                                           # makes the anchors raise the alarm
            F = flight(seed=9)
            for f in F:
                if f["t"] > 80:
                    k = 0.3 * (f["t"] - 80); f.update(v2_est_x=f["true_x"] + k, v2_est_y=f["true_y"])
        for form in (dict(pl_vio_mps=V), dict(pl_vio_age_mps=V)):
            a, b = go(F, CFG), go(F, replace(CFG, **form))
            keys = [k for k in a[0] if k != "pl"]
            check(all(x[k] == y[k] for x, y in zip(a, b) for k in keys) and all(y["pl"] >= x["pl"] for x, y in zip(a, b)),
                  f"{name}, {next(iter(form))}: all but the protection level bit-identical, level never lower ({sum(x['reason'] == 'anchor_alarm' for x in a)} alarms, {sum(x['used'] for x in a)} fixes used)")
    F = holes(flight(seed=5), [(60, 150)])
    a, b = go(F, CFG), go([dict(f, odo_locked=True) for f in F], replace(CFG, pl_vio_mps=V, pl_vio_age_mps=V))
    check(all(y.pop("drift") == (0.0, 0.0) for y in b) and a == b, "ground lock all the time: identical to today")
    a, b = go(F, CFG), go(F, replace(CFG, pl_vio_age_mps=V)); i = next(i for i, f in enumerate(F) if f["t"] == 149.0)
    check(abs(b[i]["pl"] - a[i]["pl"] - V * 89.5) < 1e-6, "simple form: 89.5 s after the last fix it adds 4.475 m")
    print("DRIFT CHECKS PASSED")


if __name__ == "__main__":
    main()
