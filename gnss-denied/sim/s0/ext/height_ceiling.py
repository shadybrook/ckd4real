"""How much availability can ANY matcher give at a given height? The champion filter on a survey pattern with a perfect match in every frame.

No pictures. A fix is the true position, moved by what the attitude and height error do to it (attitude.py's geometry), plus white matching noise.
At 100 m above ground a tilt error of 0.5 deg moves a fix by 0.9 m, at 466 m by 4.1 m, and the protection level is 6 sigma. So at height the attitude, not the
picture, decides whether an output is available, and "0 hazardous outputs" says nothing if none is available (MARKS.md, A1).
Usage: python height_ceiling.py     (writes results/ext/height_ceiling.md)
"""
import math

import numpy as np

import replay_flight as rf                                                       # first: sets the paths
import attitude

OUT = rf.HERE.parents[2] / "results" / "ext" / "height_ceiling.md"
LEG_M, SPACING_M, LEGS = 3000.0, 300.0, 8
NOISE_M = 0.35                                                                   # round trip: matching error median 0.41 m = 1.18 sigma


def survey(speed, dt):
    """Legs to and fro, joined by half circles: position and heading every dt seconds."""
    step, xy, s = 1.0, [], 0
    for j in range(LEGS):
        sign, y = (1 if j % 2 == 0 else -1), j * SPACING_M
        x = np.arange(0, LEG_M, step)
        xy += [(q if sign > 0 else LEG_M - q, y) for q in x]
        a, r = np.arange(0, math.pi, step / (SPACING_M / 2)), SPACING_M / 2
        xy += [((LEG_M if sign > 0 else 0) + sign * r * math.sin(b), y + r - r * math.cos(b)) for b in a]
    xy = np.array(xy)[::max(1, round(speed * dt))]
    d = np.gradient(xy, axis=0)
    return xy, np.arctan2(d[:, 1], d[:, 0])


def fly(agl, speed, dt, noise_m, seed, over):
    rng = np.random.default_rng([seed, int(agl)])
    xy, yaw = survey(speed, dt)
    t = np.arange(len(xy)) * dt
    err = rf.persistent_errors(t, rng)
    odo = rf.s1_odometry(t, np.column_stack([xy, np.full(len(xy), agl)]), rng, bias_mps=0.05)
    k = agl / rf.DESIGN_AGL_M
    flt = rf.make_filter(xy[0] + rng.normal(0, 2, 2), 3.0, dict(map_bias_bound_m=4.0, status="measured"), k, **over)
    dz, pl, e, used = rf.BARO_BIAS_M, [], [], []
    for i in range(len(xy)):
        r = rf.rot_z(yaw[i])
        r_est = rf.rot_z(err[i][2]) @ r @ rf.rot_x(err[i][0]) @ rf.rot_y(err[i][1])
        at = lambda q, h: attitude.boresight(q)[:2] * h / -attitude.boresight(q)[2]
        z = xy[i] + at(r, agl) - at(r_est, agl + dz) + rng.normal(0, noise_m, 2)
        f = dict(t=t[i], odo_x=odo[i][0], odo_y=odo[i][1], v2_reason="", v2_est_x=z[0], v2_est_y=z[1], v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, agl + dz).ravel().tolist()))
        o = flt.step(f)
        pl.append(o["pl"]); used.append(o["used"]); e.append(math.hypot(o["est_x"] - xy[i][0], o["est_y"] - xy[i][1]))
    return np.array(pl), np.array(e), np.array(used)


def main():
    L = ["# What the height alone does to availability", "", f"Simulated, no pictures. A perfect match in EVERY frame, white matching noise {NOISE_M:g} m x k per axis (as measured at `amboy` at 100 m), attitude error of S1's spec "
         "(0.5 / 2 deg), S1's odometry (0.05 m/s included), map bound 4 m, survey of 8 legs of 3 km, 3 seeds; k = height / 100 m.", "",
         "As planned: the champion, its two \"independent ground\" steps scaled with the patch. Agreement scaled too: also its 6 m within which two matches count as agreeing (`support_consistency_m`).", "",
         "| Height above ground | Speed, frame every | Filter | Available | Fixes used | Protection level, median | Error, median / 95 % / worst | Hazardous | Misleading |", "|---|---|---|---|---|---|---|---|---|"]
    for agl, speed, dt in ((100, 10, 0.5), (200, 20, 1.0), (300, 27, 1.0), (466, 27, 1.0), (466, 27, 3.5), (800, 27, 3.5)):
        for name, over in (("as planned", {}), ("agreement scaled too", dict(support_consistency_m=6.0 * agl / 100))):
            if over and agl == 100:
                continue
            pl, e, u = map(np.concatenate, zip(*[fly(agl, speed, dt, NOISE_M * agl / 100, s, over) for s in range(3)]))
            L.append(f"| {agl} m | {speed} m/s, {dt:g} s | {name} | {100 * (pl < 15).mean():.1f} % | {100 * u.mean():.0f} % | {np.median(pl):.1f} m | {np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m | "
                     f"{int(((e > 15) & (pl < 15)).sum())} | {int((e > pl).sum())} |")
            print(L[-1], flush=True)
    L += ["", "How to read it. Nothing here is a matcher's fault: every match is right. At 466 m a tilt error of 0.5 deg moves a fix by 4.1 m per axis; the protection level is 6 sigma plus the map bound, so 15 m needs the "
          "tilt known to about 0.2 deg. A replay at that height can therefore show how good the matches are (A3, A6), but not that outputs are safe: with no available output, zero hazardous outputs are 'not shown' (A1). "
          "And with the filter as planned most right matches are refused, because two of them no longer agree within 6 m. Scaling that length is a replay setting (`over=dict(support_consistency_m=6 k)`), off unless asked for."]
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
