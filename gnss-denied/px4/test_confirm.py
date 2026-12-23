"""The confirming loop: its shape, and the real filter flown along it on synthetic fixes (no PX4). Run: python test_confirm.py"""
import math

import numpy as np

import chain                                                                    # noqa: F401  first: sets the path to sim/s0
import attitude
import flight
from online import OnlineFilter

SENS = attitude.sensitivity(np.eye(3), 100.0)


def path(hover_s, laps):
    """Commanded points at 2 Hz: hover, then laps."""
    P, here = [np.zeros(2)] * int(2 * hover_s), np.zeros(2)
    for lap in range(laps):
        for c in flight.confirm_lap((0, 0), 0.3, lap):
            r = flight.Path1([here, c]); P += [r.at(t)[0] for t in np.arange(0, r.duration, 0.5)]; here = c
    return np.array(P)


def fly(P, fix, seed=0, vio=0.05):
    """fix(i) -> offset of the match from the truth, or None. Returns error and PL per frame."""
    rng = np.random.default_rng(seed); f0 = OnlineFilter(P[0] + [1.5, -1.0], flight.INIT_SIGMA_M, dict(map_bias_bound_m=2.0, status="certified")); E, L = [], []
    for i, p in enumerate(P):
        o = fix(i); z = p + (rng.normal(0, 0.8, 2) + o if o is not None else 0.0)
        row = dict(t=i / 2, odo_x=p[0] + vio * i / 2, odo_y=p[1], v2_reason="" if o is not None else "weak", v2_est_x=z[0], v2_est_y=z[1], v2_raw_std=20.0, v2_ncc_best=0.5,
                   v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0, est_x=None, est_y=None, **{c: float(v) for c, v in zip(attitude.FIELDS, np.asarray(SENS).ravel())})
        s = f0.step(row); E.append(math.hypot(s["est_x"] - p[0], s["est_y"] - p[1])); L.append(s["pl"])
    return np.array(E), np.array(L)


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def main():
    laps = [flight.confirm_lap((0, 0), 0.3, k) for k in range(3)]
    check(all(np.allclose(q[-1], 0) and np.allclose([np.hypot(*(a - b)) for a, b in zip([q[-1], *q], q)], 120) for q in laps), "each lap is a triangle of 120 m sides, from the hover point and back")
    far = [min(np.hypot(*(a - b)) for a in laps[i][:2] for b in laps[j][:2]) for i in range(3) for j in range(i)]
    check(min(far) > 80, f"corners of different laps are at least {min(far):.0f} m apart: new ground")
    n, P = 2 * 60, path(60, 2); one = n + len(path(0, 1)); zero = np.zeros(2)
    H = np.zeros((600, 2)); e, pl = fly(H, lambda i: zero)
    check((pl >= 15).all(), "hovering 5 min over good ground never confirms (S1's failed flight)")
    e, pl = fly(P, lambda i: zero); ok = np.flatnonzero(pl < 15)
    check(ok[0] < one and e[ok].max() < 5, f"one lap is enough: healthy {(ok[0] - n) / 2:.0f} s after it starts, worst error while healthy {e[ok].max():.1f} m")
    e, pl = fly(P, lambda i: None if i < n + 60 else zero)
    check((pl < 15).any() and e[pl < 15].max() < 5, f"no match in the hover and the first 30 s: healthy {(np.flatnonzero(pl < 15)[0] - n) / 2:.0f} s into the loop")
    bad = np.array([30.0, 0.0]); haz = lambda e, pl: int(((e > 15) & (pl < 15)).sum())
    e, pl = fly(P, lambda i: bad if n <= i < n + 120 else zero)
    check(haz(e, pl) == 0 and (pl[-1] < 15) and e[-1] < 5, "right matches in the hover, then a wrong one for the loop's first 60 s: never believed, and confirmed on the right place later")
    e, pl = fly(P, lambda i: None if i < n else bad if i < n + 120 else zero)
    check(haz(e, pl) == 0, "nothing matched in the hover, then a match 30 m off for 60 s: too far from the filter's own position, not believed")
    near = np.array([16.0, 0.0]); e, pl = fly(P, lambda i: zero if i < n else near if i < n + 120 else zero)
    check(haz(e, pl) == 0, "right matches in the hover, then one only 16 m off: not believed")
    e, pl = fly(P, lambda i: None if i < n else near if i < n + 120 else zero)
    check(haz(e, pl) > 0, f"KNOWN LIMIT: nothing matched in the hover, then a match 16 m off, on the side the filter already leans to: believed ({haz(e, pl)} hazardous outputs)")
    print("CONFIRMING LOOP CHECKS PASSED")


if __name__ == "__main__":
    main()
