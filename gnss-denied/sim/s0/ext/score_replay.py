"""Score a replayed flight. The integrity counts come from the locked scorer's own functions, imported and never edited; the rest is added beside them.

Definitions are fixed in MARKS.md. In short: "accepted" = passes the front end's gates; "wrong" = the match lies more than 10 m from where a perfect match
would land (attitude and height error taken out, as swarm.py), counted over independent ground patches; every number carries the label of the flight and
the truth's stated accuracy.
"""
import json
import math
from pathlib import Path

import numpy as np

import replay_flight as rf                                                       # first: sets the paths
import attitude
import evaluate_gauntlet as eg
from frontend import V2
from gates import stage1

WRONG_M, SHIFT_M = 10.0, 8.0                                                     # SHIFT_M: as swarm_maps.py, "explained by one constant shift"
SIM_RATE_PLACE, SIM_RATE_ALL, UPPER_MAX = 0.0019, 0.0099, 0.005


class Replayed:
    """What score_loop calls: hands back the outputs the filter gave during the replay."""

    def __init__(self, rows):
        self.rows = rows

    def navigate(self, frames, init_xy, init_sigma_m):
        return [dict(est_x=r["est_x"], est_y=r["est_y"], pl=r["pl"], used=r["used"]) for r in self.rows]


def upper95(wrong, n):
    """One-sided exact (Clopper-Pearson) 95 % upper limit of a rate."""
    if n == 0:
        return None
    if wrong >= n:
        return 1.0

    def at_most(p):                                                             # P(X <= wrong)
        return sum(math.exp(math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * math.log(p) + (n - j) * math.log1p(-p)) for j in range(wrong + 1))
    lo, hi = 1e-12, 1 - 1e-12
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if at_most(mid) > 0.05 else (lo, mid)
    return hi


def patches(xy, width_m):
    """Independent ground: a centre counts if it is at least one patch width from every centre counted before. Returns each point's patch number and the count."""
    centres, which = np.zeros((0, 2)), []
    for p in np.asarray(xy, float).reshape(-1, 2):
        d = np.hypot(*(centres - p).T) if len(centres) else np.zeros(0)
        if not len(d) or d.min() >= width_m:
            which.append(len(centres)); centres = np.vstack([centres, p])
        else:
            which.append(int(d.argmin()))
    return np.array(which, int), len(centres)


def perfect_match(fl, m, i, prior_xy):
    """Where the fix would land if the picture were matched without error: only attitude and height error are left in it (swarm.py)."""
    c = fl.a["true_xyz"][i]
    c_est = np.array([prior_xy[0], prior_xy[1], fl.a["z_meas"][i]])
    dem = m.truth_dem if hasattr(m, "truth_dem") else m.map_dem
    return c_est[:2] + attitude.ground(c, rf.body_from_camera(fl.a["true_r_wc"][i]), dem)[0] - attitude.ground(c_est, rf.body_from_camera(fl.a["r_wc_meas"][i]), m.map_dem)[0]


def stats(e):
    e = np.asarray(e, float)
    if not len(e):
        return None
    return dict(n=len(e), median=float(np.median(e)), p90=float(np.percentile(e, 90)), p95=float(np.percentile(e, 95)), worst=float(e.max()), mean=float(e.mean()),
                rmse=float(np.sqrt((e ** 2).mean())), **{f"within_{d}m": float((e <= d).mean()) for d in (5, 10, 20, 25)})


def score(rows, fl, m, k=1.0, first=0):
    """rows: from replay_flight.replay, starting at frame `first`. m: the map the replay used, unscaled is fine (only its terrain is read)."""
    part = eg.score_loop(Replayed(rows), rows)
    agg = eg.aggregate([part])
    err = np.array([math.hypot(r["est_x"] - r["true_x"], r["est_y"] - r["true_y"]) for r in rows])
    used = np.array([bool(r["used"]) for r in rows])
    acc = [i for i, r in enumerate(rows) if stage1(r, V2)[0]]
    fix = np.array([math.hypot(rows[i]["v2_est_x"] - rows[i]["true_x"], rows[i]["v2_est_y"] - rows[i]["true_y"]) for i in acc])
    off = np.array([np.array([rows[i]["match_x"], rows[i]["match_y"]]) - perfect_match(fl, m, first + i, (rows[i]["prior_x"], rows[i]["prior_y"])) for i in acc]).reshape(-1, 2)
    match = np.hypot(*off.T)
    wrong = match > WRONG_M
    shift = np.median(off, 0) if len(off) else np.zeros(2)
    place = wrong & (np.hypot(*(off - shift).T) >= SHIFT_M)
    width = k * rf.PATCH_SIZES[0]
    which, n = patches([(rows[i]["true_x"], rows[i]["true_y"]) for i in acc], width)
    n_all = patches([(r["true_x"], r["true_y"]) for r in rows], width)[1]
    bad, bad_place = len(set(which[wrong])), len(set(which[place]))
    rate, up = (float(wrong.mean()) if len(acc) else None), upper95(bad, n)
    xy = np.array([(r["true_x"], r["true_y"]) for r in rows])
    km = float(np.hypot(*np.diff(xy, axis=0).T).sum() / 1000)
    a3 = "not shown" if rate is None else "failed" if rate > SIM_RATE_PLACE else "met" if up < UPPER_MAX else "not shown"
    a1 = "failed" if part["hmi"] else "met" if part["available"] else "not shown"
    return dict(label=fl.meta["label"], flight=fl.meta["name"], dataset=fl.meta["dataset"], images=fl.meta["images"], truth=fl.meta["truth"], odometry=fl.meta["odometry"],
                attitude_error=fl.meta["attitude_error"], map=m.info["name"], map_info=m.info["map_info"], scale_k=k, patch_m=width, scorer_sha256=eg.sha_file(eg.__file__),
                frames=len(rows), km=km, hazardous=part["hmi"], misleading=part["mi"], available=part["available"], availability=agg["availability"],
                output_error_available=agg["err_available_m"], output_error_all=stats(err), output_error_coasting=stats(err[~used]), accepted=len(acc), used=int(used.sum()),
                fix_error=stats(fix), match_error=stats(match), wrong=int(wrong.sum()), wrong_place=int(place.sum()), wrong_rate=rate,
                wrong_place_rate=float(place.mean()) if len(acc) else None, map_shift=shift.tolist(),
                patches=dict(flown=n_all, accepted=n, wrong=bad, wrong_place=bad_place, wrong_upper95=up, wrong_place_upper95=upper95(bad_place, n)),
                verdict=dict(A1=a1, A2="met" if not part["mi"] else "to be explained", A3=a3,
                             A4=None if rate is None else "proved wrong" if rate > 3 * SIM_RATE_ALL or place.mean() > 3 * SIM_RATE_PLACE else "not proved wrong"))


def metres(x, acc):
    """A number with the truth's limit beside it (MARKS.md A7)."""
    if x is None:
        return "-"
    return f"{x:.2f} m" + (" (truth accuracy not stated)" if acc is None else f" (truth ± {acc:g} m" + (", below truth" if x < 3 * acc else "") + ")" if acc > 0 else "")


def table(s):
    a, pct = s["truth"]["accuracy_m"], lambda x: "-" if x is None else f"{100 * x:.2f} %"
    three = lambda e: "-" if e is None else " / ".join(metres(e[q], a) for q in ("median", "p95", "worst"))
    p = s["patches"]
    L = [f"**{s['label']}**: `{s['flight']}` ({s['dataset']}), {s['frames']} frames, {s['km']:.2f} km. Truth: {s['truth']['source']}, stated accuracy "
         f"{'none' if a is None else f'{a:g} m'}. Map `{s['map']}`, bound {s['map_info']['map_bias_bound_m']:.2f} m ({s['map_info']['status']}). Scale k = {s['scale_k']:.2f}, patch {s['patch_m']:.0f} m.",
         "", "| Measure | Value | Mark |", "|---|---|---|",
         f"| Hazardous outputs | {s['hazardous']} (of {s['available']} available) | A1 {s['verdict']['A1']} |",
         f"| Misleading outputs | {s['misleading']} | A2 {s['verdict']['A2']} |",
         f"| Available (protection level under {eg.ALERT_M:.0f} m) | {pct(s['availability'])} | reported |",
         f"| Accepted fixes / used by the filter | {s['accepted']} / {s['used']} | |",
         f"| Independent ground patches: flown / with an accepted fix / per km | {p['flown']} / {p['accepted']} / {p['accepted'] / max(s['km'], 1e-9):.1f} | |",
         f"| Accepted fixes with the match over {WRONG_M:.0f} m wrong | {s['wrong']} ({pct(s['wrong_rate'])}); patches {p['wrong']} of {p['accepted']}, 95 % upper limit {pct(p['wrong_upper95'])} | A3 {s['verdict']['A3']} |",
         f"| ... of these not explained by one map shift ({math.hypot(*s['map_shift']):.1f} m) | {s['wrong_place']} ({pct(s['wrong_place_rate'])}), 95 % upper limit {pct(p['wrong_place_upper95'])} | A4 {s['verdict']['A4']} |",
         f"| Accepted fix error against the truth, median / 95 % / worst | {three(s['fix_error'])} | reported |",
         f"| Matching error (attitude and height error taken out), same | {three(s['match_error'])} | |",
         f"| Output error, all {s['frames']} frames, same | {three(s['output_error_all'])} | reported |",
         f"| Output error, frames without a used fix (coasting), same | {three(s['output_error_coasting'])} | reported |"]
    e = s["output_error_all"]
    L.append(f"| Papers' metrics, all frames: mean / RMSE; share within 5 / 10 / 20 / 25 m | {metres(e['mean'], a)} / {metres(e['rmse'], a)}; " + " / ".join(pct(e[f"within_{d}m"]) for d in (5, 10, 20, 25)) + " | |")
    return "\n".join(L) + "\n"


def write(s, folder, name):
    d = Path(folder); d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps(s, indent=2)); (d / f"{name}.md").write_text(table(s))
