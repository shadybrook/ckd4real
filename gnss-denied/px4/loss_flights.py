"""Flights in PX4 in which the odometry fails under way. Marks: results/vio_loss/FLIGHT_MARKS.md

The whole chain: pictures, matcher, the filter in use with its input odo_lost, PX4 v1.18 with the settings for a loss (EKF2_NOAID_TOUT 2 s, EKF2_EV_QMIN 1). At 100 m; approach, 20 s of hover, then the survey; the odometry
fails 20 s into the survey for 1.5, 5 or 15 s, PX4 hears no velocity then. told: the filter hears it too. 15u: it does not (as before 2026-12-25). When the odometry is back for 2 s our side asks for OFFBOARD again.
Usage: python loss_flights.py fly [--workers 3] [--only NAME ...]      python loss_flights.py score"""
import argparse
import json
import math
import os
import shutil
import sys
import time
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "sim" / "s0")); sys.path.insert(0, str(Path(__file__).resolve().parent))
import india_height as H                                                         # noqa: E402  first: work folders
import numpy as np                                                               # noqa: E402

OUT, PARAMS, AFTER_S, SEEDS, WAIT = ROOT / "results" / "vio_loss" / "flights", dict(EKF2_NOAID_TOUT=2000000, EKF2_EV_QMIN=1), 20.0, (1, 2), {}
TRY2 = dict(OUT=ROOT / "results" / "vio_loss" / "flights_try2", PARAMS=dict(EKF2_NOAID_TOUT=2500000, EKF2_EV_QMIN=1, COM_POS_FS_EPH=-1.0), SEEDS=(3, 4), WAIT=dict(wait=True, reset=True))     # the second try, see the marks
if os.environ.get("LOSS_TRY") == "2":                                             # by the environment, so that the workers get it too
    globals().update(TRY2)
ROUND17 = os.environ.get("LOSS_NAV") == "17"                                        # with round 17 instead of the version in use, into a folder of its own
if ROUND17:
    OUT = ROOT / "results" / "vio_loss" / "flights_round17"
PLACES = [("veraval", "VER-2", "1023", "1101", "b"), ("ver2", "VER-5", "1023", "1101", "a"), ("ver2", "VER-5", "1101", "1124", "d"), ("ver2", "VER-7", "1101", "1124", "c")]     # Indian development ground: easy to difficult by accepted matches
CASES = {"1.5": (1.5, True), "5": (5.0, True), "15": (15.0, True), "15u": (15.0, False)}
name = lambda p: f"{p[1]}_{p[2]}_{p[3]}_H100{p[4]}"


def one(a):
    place, case, seed, inst = a; q = OUT / f"{place}_{case}_{seed}.npz"
    if q.exists():
        return
    import flight, geo
    geo.SITES = H.WORK / "sites"
    sec, told = CASES[case]; r = flight.Flight(place, seed, hold_s=20.0, instance=inst, params=PARAMS, confirm=False, r17=ROUND17, vio_loss=dict(phase="survey", after_s=AFTER_S, seconds=sec, told=told, **WAIT)).fly(); out = flight.summarise(*r)
    if out["outcome"].startswith("error"):
        print(place, case, seed, out["outcome"][:300], flush=True); return
    flight.save(q, out, r[1], r[2]); print(place, case, seed, out["outcome"], f"{out['wall_s']:.0f} s", flush=True)


def lane(i, jobs):
    for j in jobs:
        try:
            one((*j, i))
        except Exception as e:
            print(j, "failed:", type(e).__name__, str(e)[:300], flush=True)


def fly(workers, only):
    H.india.SITES.update(H.SETS["dev"]); t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True)
    for site, block in dict.fromkeys(p[:2] for p in PLACES):
        H.link(site) if site != "veraval" else None
        H.build(site, block, 100)
    J = [(name(p), c, s) for s in SEEDS for c in CASES for p in PLACES if not only or f"{name(p)}_{c}_{s}" in only]; ctx = get_context("spawn"); P = [ctx.Process(target=lane, args=(i, J[i::workers])) for i in range(workers)]
    [p.start() for p in P]; [p.join() for p in P]; print(f"{len(J)} flights, {time.time() - t0:.0f} s")
    for b in {p[1] for p in PLACES}:
        for d in (H.WORK / "sites").glob(f"{b}_*_H100?"):
            shutil.rmtree(d, ignore_errors=True)


def score():
    print("| Case | Flights | Hazardous | Misleading | Trusted while lost | Trusted when it began | Trusted again after, s | PX4 left OFFBOARD after, s | back in it, s | Farthest from the path, m | Height lost, m | Height at the end against before, m |\n|" + "---|" * 12)
    for case in CASES:
        R = []
        for q in sorted(OUT.glob(f"*_{case}_?.json")):
            m = json.loads(q.read_text()); z = np.load(q.with_suffix(".npz")); t, pl = z["t"].astype(float), z["pl"]; e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]); L = np.flatnonzero(z["lost"])
            if not len(L):
                print(q.stem, "no loss flown:", m["outcome"]); continue
            i, j = L[0], L[-1] + 1; back = np.flatnonzero(pl[j:] < 15); off = np.flatnonzero(z["mode"][i:] != 6); on = np.flatnonzero(z["mode"][i + off[0]:] == 6) if len(off) else []
            R.append(dict(h=int(((pl < 15) & (e > 15)).sum()), m=int((e > pl).sum()), tl=int((pl[i:j] < 15).sum()), before=bool(pl[i - 1] < 15), back=float(t[j + back[0]] - t[j - 1]) if len(back) else None, off=float(t[i + off[0]] - t[i]) if len(off) else None,
                          on=float(t[i + off[0] + on[0]] - t[i]) if len(on) else None, far=m.get("survey", {}).get("max_dist", math.nan), low=float((h := z["track"][:, 3])[k := np.searchsorted(z["track"][:, 0], t[i])] - h[k:].min()), end=float(h[-1] - h[k]), out=m["outcome"], q=q.stem))
        if R:
            f = lambda k: ", ".join("-" if r[k] is None else f"{r[k]:.0f}" for r in R); S = lambda k: sum(r[k] for r in R)
            print(f"| {case} | {len(R)} | {S('h')} | {S('m')} | {S('tl')} | {S('before')} | {f('back')} | {f('off')} | {f('on')} | {f('far')} | {f('low')} | {f('end')} |"); [print("  ", r["q"], r["out"]) for r in R if r["out"] != "flown"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly", "score")); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--only", nargs="+"); ap.add_argument("--try2", action="store_true"); ap.add_argument("--seeds", type=int, nargs="+"); a = ap.parse_args()
    if a.try2:
        os.environ["LOSS_TRY"] = "2"; keep = OUT; globals().update(TRY2); OUT = keep if ROUND17 else OUT
    SEEDS = tuple(a.seeds) if a.seeds else SEEDS; fly(a.workers, a.only) if a.what == "fly" else score()
