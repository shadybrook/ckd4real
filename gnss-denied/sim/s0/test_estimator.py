"""Checks for estimator.py on synthetic frames (no rendering, runs in a second).

The stuck-match cases are the ones the S0 batch showed the stage-2 gate cannot reject.
Run: python test_estimator.py   (exits non-zero on the first failure)
"""

import math

import numpy as np

from estimator import FilterConfig, run_filter
from gates import GateConfig, apply_gates

GATES = GateConfig(ncc_best_min=0.2, ncc_margin_min=0.15, agree_max_m=math.inf)   # frozen s0_v2 values
RATE, SPEED, RADIUS = 2.0, 10.0, 250.0


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok:", msg)


def flight(seconds=190.0, seed=3, fix_every=1, fix_sigma=1.2):
    """Circle at 10 m/s, VIO with run_s0's error model, a good map fix on every fix_every-th frame."""
    from attitude import FIELDS, sensitivity
    from frames import attitude_from_thrust
    rng = np.random.default_rng(seed)
    w = SPEED / RADIUS
    level = dict(zip(FIELDS, sensitivity(attitude_from_thrust([0, 0, 9.81], 0.0), 100.0).ravel().tolist()))
    frames, odo, prev = [], None, None
    for i in range(int(seconds * RATE)):
        t = i / RATE
        p = np.array([500 + RADIUS * math.cos(w * t), 500 + RADIUS * math.sin(w * t)])
        if odo is None:
            odo = p.copy()
        else:
            ang = math.radians(0.5) / 60.0 * t
            c, s = math.cos(ang), math.sin(ang)
            d = (p - prev) * 1.01
            odo = odo + np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]]) + rng.normal(0, 0.05, 2)
        prev = p
        f = dict(level, t=t, true_x=p[0], true_y=p[1], odo_x=float(odo[0]), odo_y=float(odo[1]), v2_reason="no_fix",
                 v2_est_x=None, v2_est_y=None, v2_raw_std=0.0, v2_ncc_best=0.0, v2_ncc_second=0.0,
                 v2_ncc_margin=0.0, v2_agree_m=0.0)
        if i % fix_every == 0:
            z = p + rng.normal(0, fix_sigma, 2)
            f.update(v2_reason="", v2_est_x=float(z[0]), v2_est_y=float(z[1]), v2_raw_std=20.0,
                     v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        frames.append(f)
    return frames


def wrong(frames, i0, n, offset):
    """A confident wrong match stuck on the same wrong place (truth + constant offset) for n frames."""
    for j in range(i0, i0 + n):
        f = frames[j]
        f.update(v2_reason="", v2_est_x=f["true_x"] + offset[0], v2_est_y=f["true_y"] + offset[1],
                 v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
    return frames


def err(frames, out, i):
    return math.hypot(out[i]["est_x"] - frames[i]["true_x"], out[i]["est_y"] - frames[i]["true_y"])


def run(frames, init_err=(18.0, -12.0), init_sigma=20.0):
    init = (frames[0]["true_x"] + init_err[0], frames[0]["true_y"] + init_err[1])
    return run_filter(frames, init, init_sigma, FilterConfig(), GATES)


def main():
    print("estimator:")
    fr = flight()
    out = run(fr)
    e = [err(fr, out, i) for i in range(40, len(fr))]
    check(max(e) < 3.0, f"converges from a 22 m initial error; error after 20 s max {max(e):.2f} m")
    check(all(err(fr, out, i) < out[i]["pl"] for i in range(len(fr))), "error stays inside the protection level")

    fr = wrong(flight(), 100, 3, (30.0, 0.0))
    out = run(fr)
    check(not any(out[j]["used"] for j in range(100, 103)) and all(out[j]["reason"] == "innovation_gate"
                                                                   for j in range(100, 103)),
          "a 3-frame stuck 30 m wrong match is rejected on every frame")
    check(apply_gates(fr, GATES)[101]["accepted"], "(the stage-2 gate alone accepts the same burst: the bug fixed)")

    fr = wrong(flight(), 100, 40, (0.0, -15.0))
    out = run(fr)
    check(not any(out[j]["used"] for j in range(100, 140)), "a 20 s stuck 15 m wrong match is rejected throughout")
    check(all(out[j]["used"] for j in range(141, 150)), "real fixes are accepted again right after it")
    check(max(err(fr, out, i) for i in range(100, 150)) < 3.0, "the estimate is not pulled toward it (< 3 m)")

    fr = wrong(flight(), 100, 1, (25.0, 0.0))
    out = run(fr)
    check(not out[100]["used"], "a lone 25 m outlier is rejected")

    fr = flight()
    for f in fr:
        if f["v2_est_x"] is not None:
            f["v2_est_x"] += 3.5
    out = run(fr)
    used = sum(o["used"] for o in out[40:])
    check(used == len(fr) - 40, f"a constant 3.5 m map bias passes the gate ({used} of {len(fr) - 40} used): "
                                "no gate can see map bias")

    fr = flight()
    for f in fr[120:240]:
        f.update(v2_reason="no_fix", v2_est_x=None, v2_est_y=None)
    out = run(fr)
    e60 = err(fr, out, 239)
    check(out[239]["pl"] > out[119]["pl"] and e60 < out[239]["pl"],
          f"60 s without fixes: PL grows {out[119]['pl']:.1f} -> {out[239]['pl']:.1f} m and covers the "
          f"error ({e60:.1f} m)")

    fr = flight(fix_every=1)
    a = run(fr)
    fr2 = wrong(flight(fix_every=1), 200, 30, (40.0, 40.0))
    b = run(fr2)
    check(all(a[i] == b[i] for i in range(200)), "causal: changing frames after k changes nothing before k")
    from dataclasses import replace
    c160 = replace(FilterConfig(), confirm_step_m=80.0, confirm_steps=2)

    def sparse(burst):
        """No good fixes at all, 25 m initial sigma, then a wrong match stuck for `burst` frames."""
        g = flight(fix_every=10 ** 6)
        g[0].update(v2_reason="no_fix")
        return wrong(g, 60, burst, (30.0, 0.0))

    init = (fr[0]["true_x"] + 5.0, fr[0]["true_y"])
    g = sparse(20)
    check(any(o["used"] for o in run_filter(g, init, 25.0, FilterConfig(), GATES)),
          "(uncertain filter, no confirmation: a 10 s stuck match gets in, the known hole)")
    check(not any(o["used"] for o in run_filter(g, init, 25.0, c160, GATES)),
          "with 160 m confirmation the same 10 s stuck match is refused")
    check(any(o["used"] for o in run_filter(sparse(60), init, 25.0, c160, GATES)),
          "KNOWN LIMIT: a 30 s stuck match still outlasts 160 m confirmation")
    import nav_system as nr
    o = nr.navigate(g, init, 25.0, map_info=dict(map_bias_bound_m=6.0, status="uncertified (NAIP spec)"))
    check(not any(x["used"] for x in o), "an uncertified map gives no fixes, however confident the match")
    o = nr.navigate(flight(), init, 25.0, map_info=dict(map_bias_bound_m=2.0, status="certified"))
    check(sum(x["used"] for x in o) > 300, "a certified map is used as before")
    conf = replace(nr.FILTER, conflict=True, skeptic=0.0, map_bias_bound_m=2.0)
    plain = replace(conf, conflict=False)
    start = lambda g: (g[0]["true_x"] + 5.0, g[0]["true_y"])
    e = lambda g, o: np.array([err(g, o, i) for i in range(len(g))])
    pl = lambda o: np.array([x["pl"] for x in o])
    hazards = lambda g, o: int(((e(g, o) > 15) & (pl(o) < 15)).sum())
    g = wrong(flight(seconds=260, fix_sigma=0.8), 160, 120, (0.0, 16.0))
    a, b = run_filter(g, start(g), 25.0, plain, GATES), run_filter(g, start(g), 25.0, conf, GATES)
    check(a[160]["reason"] == "innovation_gate" and any(x["used"] for x in a[161:280]) and hazards(g, a) > 0,
          f"(60 s stuck match on good terrain, no conflict memory: rejected, then let in, {hazards(g, a)} hazardous outputs)")
    check(not any(b[j]["used"] for j in range(160, 280)) and hazards(g, b) == 0, "with conflict memory it is never let in")
    check((pl(b)[160:280] >= 15).all(), "and the system is not healthy while the conflict lasts")
    check((pl(b)[300:] < 15).all() and e(g, b)[300:].max() < 3, "10 s after it ends the system is healthy and right again")
    g = wrong(flight(seconds=260, fix_sigma=0.8), 50, 180, (0.0, 25.0))
    check(hazards(g, run_filter(g, start(g), 25.0, conf, GATES)) > 0,
          "KNOWN LIMIT: starting 25 s in and lasting 90 s, it outweighs the good evidence 3 to 1 and takes over")
    g = flight(seconds=400, fix_sigma=0.8)
    for f in g[:60]:
        f["v2_est_x"] += 40.0                             # wrong from the very start: the filter believes it
    o = run_filter(g, start(g), 25.0, conf, GATES)
    hz = (e(g, o) > 15) & (pl(o) < 15)
    check(hz[:60].any(), "KNOWN LIMIT: a wrong match that is the first evidence ever is believed")
    check(not hz[61:].any() and e(g, o)[-60:].max() < 3 and (pl(o)[-60:] < 15).all(),
          "the first contradiction ends the false health at once, and enough new ground lets the filter recover")
    g = wrong(flight(fix_sigma=0.8), 200, 1, (25.0, 0.0))
    o = run_filter(g, start(g), 25.0, conf, GATES)
    check(pl(o)[200] >= 25 and pl(o)[201] < 15, "one outlier costs one unhealthy output, not more")
    doubt = replace(conf, skeptic=0.5)

    def barren(seconds, burst, offset):
        """Nothing matches for a while, then a confident match (wrong by `offset`) for `burst` frames."""
        g = flight(seconds=300, fix_every=10 ** 6)
        g[0].update(v2_reason="no_fix")
        return wrong(g, int(seconds * RATE), burst, (offset, 0.0))
    first = lambda g, c: next((i for i, o in enumerate(run_filter(g, start(g), 25.0, c, GATES)) if o["used"]), None)
    g = barren(60, 60, 30.0)
    check(first(g, conf) is not None and first(g, doubt) is None,
          "after 600 m where nothing matched, a 30 s wrong match is no longer believed (without doubt it is)")
    g = barren(60, 200, 0.0)
    check(first(g, conf) < first(g, doubt) < 60 * RATE + 200,
          f"a right match there is still accepted, later: after {first(g, doubt) / RATE - 60:.0f} s instead of {first(g, conf) / RATE - 60:.0f} s")
    g = flight(fix_sigma=0.8)
    check(first(g, conf) == first(g, doubt), "where everything matches, doubt changes nothing")
    mem = replace(nr.FILTER, remember=True, map_bias_bound_m=2.0, anchor_gate=0.0)            # memory alone; the anchors have their own checks below
    forget = replace(mem, remember=False)

    def hover_then(burst):
        """A 60 s hover with correct matches, then motion with a wrong match 30 m away for `burst` frames (closed loop, attack_lost)."""
        g = flight(seconds=300, fix_sigma=0.8)
        pre = [dict(g[0], t=g[0]["t"] - (120 - i) * 0.5, v2_est_x=g[0]["true_x"] + 0.4 * (-1) ** i, v2_est_y=g[0]["true_y"]) for i in range(120)]
        return pre + wrong(g, 0, burst, (30.0, 0.0))
    haz = lambda g, c: hazards(g, run_filter(g, start(g), 25.0, c, GATES))
    g = hover_then(28)
    check(haz(g, forget) > 0 and haz(g, mem) == 0, f"hover, then a 14 s wrong match: captured without memory of the hover ({haz(g, forget)} hazardous), not with it")
    three = replace(mem, unproven_ratio=0.0)
    check(haz(hover_then(40), three) > 0 and haz(hover_then(100), mem) == 0, "a 20 s wrong match beats one hover spot at 3 to 1; at 8 to 1 even 50 s (500 m) does not")
    check(haz(hover_then(160), mem) > 0, "KNOWN LIMIT: one hover spot is outvoted once the wrong match covers 8 separate patches (560 m)")
    g = hover_then(0)
    check(first(g, mem) == first(g, forget), "without a wrong match, memory changes nothing")
    import nav_system as champ
    g = flight(fix_sigma=0.8); info = lambda b: dict(map_bias_bound_m=b, status="certified")
    pl_at = lambda b: min(o["pl"] for o in champ.navigate(g, start(g), 25.0, map_info=info(b)))
    check(champ.map_bound(info(2.0)) == 4.0 and champ.map_bound(info(9.0)) == 9.0, "no map is assumed better than 4 m; a worse certificate is kept")
    check(pl_at(2.0) == pl_at(4.0) >= 4.0 and pl_at(9.0) > pl_at(4.0) + 4.9, "and the protection level carries it")
    print("anchors (creeping wrong matches):")
    anc = replace(mem, anchor_gate=6.0, anchor_vio_mps=0.05, anchor_patches=5)      # the champion since round 11

    def creep(frames, i0, n, rate, ang=0.7):
        for j in range(i0, i0 + n):
            wrong(frames, j, 1, (rate * (j - i0) / 2 * math.cos(ang), rate * (j - i0) / 2 * math.sin(ang)))
        return frames
    check(replace(anc, map_bias_bound_m=6.0) == replace(nr.FILTER, map_bias_bound_m=6.0), "the filter checked here is the champion's")
    check(haz(hover_then(28), anc) == 0 and haz(hover_then(100), anc) == 0, "hover, then a 14 s or 50 s wrong match: still nothing hazardous with anchors")
    g = flight(seconds=400, fix_sigma=0.8); a, b = run_filter(g, start(g), 25.0, mem, GATES), run_filter(g, start(g), 25.0, anc, GATES)
    check(all(x[k] == y[k] for x, y in zip(a, b) for k in x), "without a creep the anchors change nothing, bit for bit")
    four = lambda c: replace(c, map_bias_bound_m=4.0)                                    # the champion's own minimum
    for rate, n in ((0.3, 120), (0.3, 240), (1.0, 60)):
        g = creep(flight(seconds=400, fix_sigma=0.8), 160, n, rate); o = run_filter(g, start(g), 25.0, four(anc), GATES)
        al = [i for i, x in enumerate(o) if x["reason"] == "anchor_alarm"]
        check(al and haz(g, four(mem)) > 0 and hazards(g, o) == 0 and o[-1]["pl"] < 15 and err(g, o, -1) < 3,
              f"creep {rate} m/s for {n // 2} s: hazardous outputs {haz(g, four(mem))} -> {hazards(g, o)}; alarm after {(al[0] - 160) / 2:.0f} s, healthy on the right place at the end")

    def drifting(v, hover=600):
        """Correct fixes throughout; the VIO has a constant velocity error v (m/s). 100 s of motion, a 5 min hover, motion again."""
        g = flight(seconds=400, fix_sigma=0.8); a, b = g[:200], g[200:]
        still = [dict(a[-1], t=a[-1]["t"] + (i + 1) / 2, v2_est_x=a[-1]["true_x"] + 0.8 * math.sin(7 * i), v2_est_y=a[-1]["true_y"] + 0.8 * math.cos(5 * i)) for i in range(hover)]
        g = a + still + [dict(f, t=f["t"] + hover / 2) for f in b]
        return [dict(f, odo_x=f["odo_x"] + v * f["t"]) for f in g]

    def count(g, c):
        o = run_filter(g, start(g), 25.0, four(c), GATES); e = [err(g, o, i) for i in range(len(g))]
        return sum(x > y["pl"] for x, y in zip(e, o)), hazards(g, o), sum(y["pl"] < 15 for y in o) / len(g), sum(y["reason"] == "anchor_alarm" for y in o)
    m, h, share, al = count(drifting(0.05), anc)
    check(al == 0 and m == 0, f"a VIO velocity error of 0.05 m/s (S1's spec): no false alarm, healthy {share:.0%}")
    m, h, share, al = count(drifting(0.2), mem); m2, h2, share2, al2 = count(drifting(0.2), anc)
    check(m > 0 and al2 > 0 and m2 == 0 and h2 == 0, f"0.2 m/s, four times the spec, correct fixes: KNOWN LIMIT of the filter, {m} misleading and {h} hazardous outputs; with anchors 0 and 0, but healthy only {share2:.0%}")
    g = creep(flight(seconds=400, fix_sigma=0.8), 0, 240, 0.3); o = run_filter(g, start(g), 25.0, anc, GATES)
    print(f"  note: a creep from the very first frame gives {hazards(g, o)} hazardous outputs with anchors, {haz(g, mem)} without (nothing trusted to compare with)")
    print("ALL ESTIMATOR CHECKS PASSED")


if __name__ == "__main__":
    main()
