"""Marks B1 to B3 and B6 of results/vio_drift/PASS_MARKS.md: logged closed-loop flights again through the champion and through candidates that only change the protection level.

The path was flown on the champion's outputs; a candidate that is healthy less often would have sent PX4 fewer positions. So this shows honesty and availability on given inputs, not the flight itself.
Flights with the ground lock are navigated again as in flight.renavigate: outputs before it from the odometry of that moment, later ones from the odometry with VIO's error taken off.
The champion's protection level must then equal the logged one (printed), or the comparison means nothing.
Usage: python drift_study.py SET [SET ...] [--only NAMES.txt] [--workers 1]      SET: folder below results/closed_loop"""
import argparse
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import replay
import flight
import nav_system
from estimator import run_filter

ROOT = Path(__file__).resolve().parents[1] / "results" / "closed_loop"
V = 0.05                                                                        # S1's spec, not tuned
FORMS = {"champion": dict(pl_vio_age_mps=0.0), "exact": dict(pl_vio_mps=V, pl_vio_age_mps=0.0), "simple": dict(pl_vio_age_mps=V)}      # "champion": of round 11, when this was judged


def navigate(m, rows, z, cfg):
    if not m.get("lock"):
        return run_filter([dict(r) for r in rows], m["init_xy"], m["init_sigma_m"], cfg, nav_system.GATES)
    t, odo, vio = z["t"].astype(float), np.stack([z["odo_x"], z["odo_y"]], 1).astype(float), np.stack([z["vio_x"], z["vio_y"]], 1).astype(float)
    hover, out, at = np.isin(z["phase"], (flight.PHASES.index("wait"), flight.PHASES.index("hold"))), [], 0
    for q in m.get("renavigated", []) + [None]:
        end = len(t) if q is None else int(np.searchsorted(t, q["t"] - 1e-3))                  # this frame already runs on the new filter
        o = run_filter([dict(r, odo_x=a, odo_y=b, odo_locked=bool(k)) for r, (a, b), k in zip(rows[:end], odo, z["locked"])], m["init_xy"], m["init_sigma_m"], cfg, nav_system.GATES)
        out += o[at:]; at = end
        if q is not None:
            d = np.where(hover[1:, None], np.diff(odo, axis=0), np.diff(vio, axis=0) - np.outer(np.diff(t), q["vio_error"]))[:end - 1]
            odo[1:end] = odo[0] + np.cumsum(d, axis=0)
    return out


def job(p):
    m, rows, z = replay.rows(p)
    if np.diff(z["t"].astype(float)).max() > 2.5 or str(m["outcome"]).startswith("error"):
        return p, None
    if m["map_info"]["status"] != "certified":
        rows = [dict(r, v2_reason="map_uncertified") for r in rows]
    T, out, ref = np.stack([z["true_x"], z["true_y"]], 1).astype(float), {}, None
    t, wrong = z["t"].astype(float), np.hypot(z["fix_x"] - z["true_x"], z["fix_y"] - z["true_y"])
    for name, form in FORMS.items():
        o = navigate(m, rows, z, replay.config(m, **form))
        e = np.array([np.hypot(q["est_x"] - a, q["est_y"] - b) for q, (a, b) in zip(o, T)]); pl = np.array([q["pl"] for q in o]); h = pl < 15
        if ref is None:
            ref = o; dp = np.abs(pl - z["pl"]); out["log"] = dict(same=100 * (h == (z["pl"] < 15)).mean(), p99=float(np.percentile(dp, 99)), pos=float(np.percentile(np.hypot([q["est_x"] for q in o] - z["est_x"], [q["est_y"] for q in o] - z["est_y"]), 99)))
        assert all(a[k] == b[k] for a, b in zip(ref, o) for k in a if k != "pl") and all(b["pl"] >= a["pl"] for a, b in zip(ref, o)), f"{p}: mark B1 broken"
        bad = h & (e > 15); used = np.array([q["used"] for q in o])
        near = [float(np.median(wrong[max(0, i - 60):i + 1][used[max(0, i - 60):i + 1]])) for i in np.flatnonzero(bad) if used[max(0, i - 60):i + 1].any()]
        out[name] = dict(hold=100 * h[z["phase"] == 5].mean() if (z["phase"] == 5).any() else np.nan, survey=100 * h[z["phase"] == 6].mean() if (z["phase"] == 6).any() else np.nan,
                         all=100 * h.mean(), haz=int(bad.sum()), mis=int((e > pl).sum()), wrong=max(near) if near else np.nan, frames=len(o))
    return p, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sets", nargs="+"); ap.add_argument("--only"); ap.add_argument("--workers", type=int, default=1); a = ap.parse_args()
    P = [str(p) for s in a.sets for p in sorted((ROOT / s).glob("*.json"))]
    if a.only:
        names = Path(a.only).read_text().split(); P = [p for p in P if Path(p).stem.split("_")[0] in names]
    with Pool(a.workers) as pool:
        R = pool.map(job, P, chunksize=1)
    print(f"{len(P)} flights, not valid: {[Path(p).stem for p, o in R if o is None]}"); R = [(p, o) for p, o in R if o]
    print(f"champion against the log: healthy or not the same in {min(o['log']['same'] for _, o in R):.1f} % of the frames or more; 99 % of the protection levels within {max(o['log']['p99'] for _, o in R):.3f} m, positions {max(o['log']['pos'] for _, o in R):.3f} m (worst flight)")
    print("B1: position, used matches and reasons bit-identical, protection level never lower, in all of them\n")
    print("| Form | Healthy, hover / survey / all % | Hazardous (flights) | Misleading (flights) |\n|---|---|---|---|")
    for n in FORMS:
        g = lambda k: np.array([o[n][k] for _, o in R], float)
        print(f"| {n} | {np.nanmean(g('hold')):.1f} / {np.nanmean(g('survey')):.1f} / {g('all').mean():.1f} | {g('haz').sum():.0f} ({(g('haz') > 0).sum()}) | {g('mis').sum():.0f} ({(g('mis') > 0).sum()}) |")
    print("\nFlights with hazardous or misleading outputs (hazardous/misleading; how wrong the matches used just before a hazardous one were, m):")
    for p, o in R:
        if any(o[n]["haz"] or o[n]["mis"] for n in FORMS):
            print(f"  {Path(p).stem}: " + ", ".join(f"{n} {o[n]['haz']}/{o[n]['mis']}" + ("" if np.isnan(o[n]["wrong"]) else f" ({o[n]['wrong']:.1f} m)") for n in FORMS))


if __name__ == "__main__":
    sys.exit(main())
