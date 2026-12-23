"""Checks for sequence matching on synthetic ground. Run: python test_seq.py"""
import cv2
import numpy as np

from matcher_struct import edge_channels
from matcher_v2 import lcn, match_v2
from seq_ground import usable
from seq_match import Look, SeqConfig, SequenceMatcher, rank_evidence
from seq_surfaces import CELL_M, LCN_M, REACH_M, ncc_surface, to_offsets
from world import spectral_noise

RES, N = 0.6, 134                                  # 0.6 m map, 80.4 m patch
REACH = int(np.ceil(REACH_M / RES))
CFG = SeqConfig(length_m=400.0, scale_sigma=0.01, turn_sigma=0.0175)


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def rows_map(rng, size=1700, period_m=9.0):
    """Crop rows with a constant period, plus a faint field boundary every so often: only those break the repetition."""
    x = np.arange(size) * RES
    m = np.tile(128 + 40 * np.sin(2 * np.pi * x / period_m)[None], (size, 1)).astype(np.float32)
    for _ in range(110):                           # irregular short tracks and hedges, a few per patch at most
        r, c = rng.integers(0, size, 2); ln = int(rng.integers(40, 160))
        end = (int(c), int(r + ln)) if rng.random() < 0.5 else (int(c + ln), int(r))
        cv2.line(m, (int(c), int(r)), end, float(rng.uniform(100, 156)), 2)
    return m


def fly(world, onboard, rng, true_off=(7.0, -11.0), odo_err=None, jump_m=None, steps=48, noise=10.0, moved=(0.0, 0.0)):
    """Straight flight north-east, 10 m per look. Returns the looks. odo_err: (scale, turn) of the VIO.
    jump_m: the VIO's position is wrong by a fresh random jump of up to this size at every look."""
    fv, fs = lcn(onboard, LCN_M / RES)[..., None], edge_channels(onboard, RES)
    p0, d = np.array([330.0, 330.0]), 10.0 * np.array([0.8, 0.6])
    a, b = odo_err or (0.0, 0.0)
    looks = []
    for i in range(steps):
        p = p0 + i * d
        odo = p0 + i * np.array([(1 + a) * d[0] - b * d[1], b * d[0] + (1 + a) * d[1]]) - np.asarray(true_off)
        if jump_m:
            odo = odo + rng.uniform(-jump_m, jump_m, 2)
        prior = p + np.array([20 * np.sin(i / 9.0), 15 * np.cos(i / 7.0)])     # drifting prior, as in the gauntlet
        r0, c0 = (int(round(v / RES)) - N // 2 for v in (p[1], p[0]))
        q = world[r0:r0 + N, c0:c0 + N] + rng.normal(0, noise, (N, N)).astype(np.float32)
        # the patch is labelled with the prior: it shows ground at p but claims to be at the prior
        pr, pc = (int(round(v / RES)) - N // 2 for v in (prior[1], prior[0]))
        ev = []
        for kind, feat, t in (("v2", fv, lcn(q, LCN_M / RES)), ("struct", fs, edge_channels(q, RES))):
            s = ncc_surface(t, feat, None, pr, pc, REACH, kind)
            o, org = to_offsets(s, RES, (0.0, 0.0), None, prior, odo)
            ev.append(rank_evidence(o))
        looks.append(Look(i, 10.0 * i, odo, prior - odo, prior, N * RES / 2, (ev[0] + ev[1]) / 2, org))
        looks[-1].truth, looks[-1].query = p - odo, q                          # for the checks only
        looks[-1].window = onboard[pr - 100:pr + N + 100, pc - 100:pc + N + 100]
    return looks


def run(looks, cfg=CFG, stable=None):
    m, out = SequenceMatcher(cfg, stable), []
    for q in looks:
        m.add(q); r = m.decide()
        out.append(None if r is None else (r["score"], float(np.hypot(*(r["offset"] - q.truth)))))
    return out


def main():
    cv2.setNumThreads(1)
    rng = np.random.default_rng(12)
    field = rows_map(rng)

    e = rank_evidence(rng.normal(size=(200, 200)).astype(np.float32))
    check(abs(e.mean() - 1) < 0.01 and abs(np.mean(e > 3) - np.exp(-3)) < 0.002, "evidence of a wrong place is Exp(1), whatever the surface")

    looks = fly(field, field, rng)
    single = [match_v2(q.query, q.window, RES)["ncc_margin"] for q in looks]
    r = run(looks); last = [x for x in r if x][-10:]
    print(f"     repeating rows: single-frame margins median {np.median(single):.3f}, {100 * np.mean(np.array(single) > 0.15):.0f}% pass 0.15; "
          f"sequence scores {min(x[0] for x in last):.1f}..{max(x[0] for x in last):.1f}, errors up to {max(x[1] for x in last):.1f} m")
    check(np.mean(np.array(single) > 0.15) < 0.1, "a single patch of repeating rows is not distinct")
    check(all(x[0] > 1 and x[1] < 2.0 for x in last), "the sequence resolves it, within 2 m")

    pure = np.tile(128 + 40 * np.sin(2 * np.pi * np.arange(1700) * RES / 9.0)[None], (1700, 1)).astype(np.float32)
    check(not any(x and x[0] > 1 for x in run(fly(pure, pure, rng))), "rows and nothing else: no sequence, however long, gives a fix")

    # VIO scale and heading error. Accepted strips must be right, but only to 6 m: along the rows the present
    # position hangs on the drift estimate, and no margin can see an error inside the 6 m rival exclusion.
    acc = [x for oe in ((0.01, -0.02), (-0.01, 0.015), (0.0, 0.03)) for s in range(2)
           for x in run(fly(field, field, np.random.default_rng(20 + s), odo_err=oe)) if x and x[0] > 1]
    print(f"     VIO 1% / 1.7 deg off: {len(acc)} strips accepted, error median {np.median([x[1] for x in acc]):.1f}, max {max(x[1] for x in acc):.1f} m")
    check(len(acc) >= 20 and max(x[1] for x in acc) < 6.0, "VIO scale and heading errors are absorbed; KNOWN LIMIT: up to 6 m along the rows")

    r = run(fly(field, field, rng, jump_m=25.0))
    check(not any(x and x[0] > 1 for x in r), "odometry that does not fit together gives no fix")

    other = rows_map(np.random.default_rng(99))
    check(not any(x and x[0] > 1 for x in run(fly(other, field, rng))), "different ground than the map gives no fix")

    # Moved ground: everything lies 12 m further east than on the map. The strip agrees with itself, 12 m off.
    shifted = np.roll(field, 20, axis=1)
    looks = fly(shifted, field, rng); r = [x for x in run(looks) if x]
    check(r[-1][0] > 1 and abs(r[-1][1] - 12) < 2, f"KNOWN LIMIT: ground that moved as one gives a confident wrong fix ({r[-1][1]:.1f} m off)")
    check(not any(run(looks, stable=lambda x, y, h: False)), "so only ground certified as unmoved may vote")
    held, moved = np.array([[[True, True, False, False]], [[True, False, True, False]]]), np.array([[[False, False, False, False]], [[False, False, False, True]]])
    check(usable(held, moved, "any").tolist() == [[True, True, True, False]] and usable(held[:1], moved[:1], "any").sum() == 0,
          "ground rule: held still in one archive year, moved in none, two years needed")

    a = run(fly(field, field, np.random.default_rng(5), steps=48)); b = run(fly(field, field, np.random.default_rng(5), steps=40))
    check(a[:40] == b, "causal: later frames change nothing earlier")
    print("SEQUENCE CHECKS PASSED")


if __name__ == "__main__":
    main()
