"""The anchors' exact allowance for a constant VIO velocity error (estimator.Drift, Anchors.check). Run: python test_anchors.py"""
import math
from dataclasses import replace

import numpy as np

import nav_system
from estimator import Anchors, bounded_chi2
from test_drift import G, flight, go, holes, pushed, wrong

V = 0.05
CFG = replace(nav_system.FILTER, map_bias_bound_m=4.0, anchor_exact="")


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def seen(F, cfg):
    """Per frame with copies: filter minus copies, and M."""
    D, M, was = [], [], Anchors.check

    def spy(self, t, s, P, drift=None):
        i = was(self, t, s, P, drift)
        if self.t:
            D.append(s[0:2] - self.s[:, 0:2]); M.append(np.array([drift.B[0:2] - drift.copies[q][0][0:2] for q in self.t]))
        return i
    Anchors.check = spy
    try:
        go(F, cfg)
    finally:
        Anchors.check = was
    return D, M


def main():
    rng = np.random.default_rng(1); worst = 0.0                                   # against a brute-force search
    a = np.linspace(0, 2 * math.pi, 721); grid = np.concatenate([[[0, 0]]] + [r * np.stack([np.cos(a), np.sin(a)], 1) for r in np.linspace(0.01, 1, 100)])
    for _ in range(300):
        A = rng.normal(0, 1, (2, 2)); C = A @ A.T + np.eye(2) * rng.uniform(0.05, 3); M = rng.normal(0, rng.uniform(0, 6), (2, 2)) @ np.diag([1, rng.choice([1, 0.01, 0])]); d = rng.normal(0, 8, 2)
        r = d - grid @ M.T; brute = float(np.einsum("ij,jk,ik->i", r, np.linalg.inv(C), r).min()); q = bounded_chi2(d, M, C)
        assert q <= brute + 1e-6 * (1 + brute), (q, brute); worst = max(worst, (brute - q) / (1 + brute))
    check(worst < 0.02, f"bounded chi-square: never above a search over 72,101 errors, below it by at most {100 * worst:.2f} % (grid)")
    check(abs(bounded_chi2(np.array([3.0, 4.0]), np.zeros((2, 2)), np.eye(2)) - 25) < 1e-9, "no VIO error possible: the plain chi-square")
    # M v is the shift between filter and copy that a real VIO error makes: same fixes, odometry with and without the error, alarms never (gate 1e9), no yes/no rules (see test_drift)
    fixed = replace(CFG, adapt_window=0, anchor_gate=1e9, anchor_exact="spread", confirm_step_m=0.0, skeptic=0.0, conflict=False, remember=False)
    F = holes(flight(seed=5), [(60, 80)]); (d0, m0), top = seen(F, fixed), 0.0
    for a in np.arange(8) * math.pi / 4:
        d1, _ = seen(pushed(F, a), fixed)
        top = max(top, max(float(np.abs(y - x - m @ [math.cos(a), math.sin(a)]).max()) for x, y, m in zip(d0, d1, m0)))
    big = max(float(np.linalg.norm(m, 2, axis=(1, 2)).max()) for m in m0)
    check(top < 0.05 * big + 0.02, f"M v is what a real VIO error of {V} m/s does between filter and copy, {len(m0)} frames x 8 directions: at most {top:.3f} m off, M up to {big:.2f} m (today's allowance: at most {V * CFG.anchor_max_s:.1f} m)")
    for name, F in (("natural", flight(seed=7)), ("wrong match for 30 s", wrong(flight(seed=8), 160, 60, (40.0, 25.0)))):
        a, b = go(F, CFG), go(F, replace(CFG, anchor_exact="", pl_vio_mps=0.0))
        check(a == b, f"{name}: off is off")
    F = flight(seed=9)
    for f in F:
        if f["t"] > 80:
            k = 0.3 * (f["t"] - 80); f.update(v2_est_x=f["true_x"] + k, v2_est_y=f["true_y"])
    first = lambda o: next((F[i]["t"] - 80 for i, q in enumerate(o) if q["reason"] == "anchor_alarm"), None)
    for form in ("spread", "bounded"):
        for lock in (False, True):
            t0, t1 = (first(go([dict(f, odo_locked=lock) for f in F], replace(CFG, anchor_exact=e))) for e in ("", form))
            check(t1 is not None, f"{form}{', ground lock' if lock else ''}: a creep of 0.3 m/s is caught after {t1:.1f} s (today {t0:.1f} s)")
    print("ANCHOR CHECKS PASSED")


if __name__ == "__main__":
    main()
