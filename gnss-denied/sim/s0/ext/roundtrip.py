"""One simulator flight, written in the replay format by export_sim.py, read back and replayed, against the simulator's own logs (MARKS.md, B1 to B5).

Usage: python roundtrip.py --dir DIR replay [--window prior|prediction] [--attitude logged|persistent] [--from 0 --to 120]     (rows are kept in DIR)
       python roundtrip.py --dir DIR compare                                     (writes results/ext/roundtrip/)
"""
import argparse
import csv
import json
import math
import pickle
from pathlib import Path

import numpy as np

import replay_flight as rf                                                       # first: sets the paths
import attitude
import evaluate_gauntlet as eg
import nav_system
import score_replay
from evaluate_v2 import load
from export_sim import LOGS, ROOT
from sites import GauntletSite

OUT = ROOT / "results" / "ext" / "roundtrip"
FEATURES = ["v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m"]


def persistent_attitude(fl):
    """The exam's own persistent error of this flight (attitude.rederive, seed 0), put on the recorded attitude before matching."""
    e = attitude.persistent_errors(list(fl.a["t"]), np.random.default_rng([2718, fl.meta["loop"], len(fl.meta["site"]), 0]))
    fl.a["r_wc_meas"] = np.stack([rf.camera_from_body(rf.rot_z(q[2]) @ rf.body_from_camera(r) @ rf.rot_x(q[0]) @ rf.rot_y(q[1])) for q, r in zip(e, fl.a["true_r_wc"])])
    fl.meta["attitude_error"] = "persistent, 0.5 / 2 deg, as the exam's"
    return fl


def run(d, window, att, i0, i1):
    fl, m = rf.Flight.load(d / "flight"), rf.ReplayMap.load(d / "map")
    fl = persistent_attitude(fl) if att == "persistent" else fl
    path, rows, flt = d / f"rows_{window}_{att}.pkl", [], None
    if i0:
        rows, flt = pickle.loads(path.read_bytes())
        assert len(rows) == i0, f"{len(rows)} frames done so far"
    new, flt = rf.replay(fl, m, window=window, frames=range(i0, min(i1 or len(fl), len(fl))), flt=flt, say=40)
    path.write_bytes(pickle.dumps((rows + new, flt)))
    print(f"{window}, attitude {att}: {i0 + len(new)} of {len(fl)} frames replayed")


def worst(a, b):
    a, b = np.array([[np.nan if v is None else v for v in r] for r in a], float), np.array([[np.nan if v is None else v for v in r] for r in b], float)
    assert (np.isnan(a) == np.isnan(b)).all(), "a fix on one side only"
    d = np.abs(a - b)
    return float(np.nanmax(d)) if np.isfinite(d).any() else 0.0


def cols(rows, *names):
    return [[r[q] for q in names] for r in rows]


def compare(d):
    fl, m = rf.Flight.load(d / "flight"), rf.ReplayMap.load(d / "map")
    site, name = fl.meta["site"], f"loop{fl.meta['loop']:03d}"
    fused, exam = load(LOGS / site / name / "frames.csv"), load(eg.GAUNTLET / site / name / "frames.csv")
    raw = csv.DictReader(open(LOGS / site / name / "frames.csv")); source = [r["fix_source"] for r in raw]
    rows, flt = pickle.loads((d / "rows_prior_logged.pkl").read_bytes())
    n = len(fl); assert len(rows) == len(fused) == n
    R = dict(flight=fl.meta["name"], frames=n, label=fl.meta["label"])
    # B1: the exported flight is the logged one
    a = fl.a
    R["B1"] = dict(truth_mm=1000 * worst(a["true_xyz"][:, :2], cols(fused, "true_x", "true_y")), prior_mm=1000 * worst(a["prior_xy"], cols(fused, "prior_x", "prior_y")),
                   odometry_mm=1000 * worst(a["odo_xy"], cols(fused, "odo_x", "odo_y")), time_s=worst(a["t"][:, None], cols(fused, "t")))
    # B2: fixes before levelling against the log, after levelling against the exam's chain on the logged attitude
    z = dict(c_est=np.column_stack([a["prior_xy"], a["z_meas"]]), r_est=np.stack([rf.body_from_camera(r) for r in a["r_wc_meas"]]), n=np.array([r["patch_n"] for r in rows]))
    chain = attitude.rederive(site, LOGS / site / name, fused, z, False, relevel_fixes=True)
    R["B2"] = dict(match_mm=1000 * worst(cols(rows, "match_x", "match_y"), cols(fused, "v2_est_x", "v2_est_y")), fix_mm=1000 * worst(cols(rows, "v2_est_x", "v2_est_y"), cols(chain, "v2_est_x", "v2_est_y")),
                   features=worst(cols(rows, *FEATURES), cols(fused, *FEATURES)), sensitivity=worst(cols(rows, *attitude.FIELDS), cols(chain, *attitude.FIELDS)),
                   other_source=sum(r["fix_source"] != q for r, q in zip(rows, source)), other_reason=sum(r["v2_reason"] != q["v2_reason"] for r, q in zip(rows, fused)),
                   fixes={q: source.count(q) for q in sorted(set(source))})
    # B3: outputs against the champion on the exam chain's rows
    init, info = tuple(fl.meta["init_xy"]), eg.map_info(site)
    want = nav_system.navigate(eg.hide_truth(chain), init, eg.INIT_SIGMA_M, map_info=info)
    mine, sim = eg.score_loop(score_replay.Replayed(rows), rows), eg.score_loop(nav_system, chain, site)
    R["B3"] = dict(position_mm=1000 * worst(cols(rows, "est_x", "est_y"), cols(want, "est_x", "est_y")), protection_level_mm=1000 * worst(cols(rows, "pl"), cols(want, "pl")),
                   other_used=sum(bool(r["used"]) != bool(q["used"]) for r, q in zip(rows, want)), used=sum(bool(r["used"]) for r in rows),
                   replay={q: mine[q] for q in ("frames", "hmi", "mi", "available")}, simulator={q: sim[q] for q in ("frames", "hmi", "mi", "available")})
    # B4: the replay's fixes through the exam's persistent attitude error, against the committed exam flight
    back = [dict(f, v2_est_x=r["match_x"], v2_est_y=r["match_y"], **{q: r[q] for q in FEATURES}) for f, r in zip(fused, rows)]
    re = attitude.rederive(site, LOGS / site / name, back, z, True, seed=0, relevel_fixes=True)
    o1, o2 = (nav_system.navigate(eg.hide_truth(q), init, eg.INIT_SIGMA_M, map_info=info) for q in (re, exam))
    R["B4"] = dict(fix_mm=1000 * worst(cols(re, "v2_est_x", "v2_est_y"), cols(exam, "v2_est_x", "v2_est_y")), position_mm=1000 * worst(cols(o1, "est_x", "est_y"), cols(o2, "est_x", "est_y")),
                   protection_level_mm=1000 * worst(cols(o1, "pl"), cols(o2, "pl")), exam={q: v for q, v in eg.score_loop(nav_system, exam, site).items() if q != "errs_available"})
    ok = (all(v <= 1 for q, v in R["B1"].items() if q.endswith("mm")), max(R["B2"]["match_mm"], R["B2"]["fix_mm"]) <= 1 and not R["B2"]["other_source"] + R["B2"]["other_reason"],
          max(R["B3"]["position_mm"], R["B3"]["protection_level_mm"]) <= 1 and not R["B3"]["other_used"] and R["B3"]["replay"] == R["B3"]["simulator"],
          max(R["B4"][q] for q in ("fix_mm", "position_mm", "protection_level_mm")) <= 1)
    R["met"] = dict(zip(("B1", "B2", "B3", "B4"), map(bool, ok)))
    # B5: what differs on purpose
    m.truth_dem = GauntletSite(site).world_dem
    scores = {}
    for window, att in (("prior", "logged"), ("prediction", "logged"), ("prior", "persistent"), ("prediction", "persistent")):
        p = d / f"rows_{window}_{att}.pkl"
        if p.exists():
            r2 = pickle.loads(p.read_bytes())[0]
            f2 = persistent_attitude(rf.Flight.load(d / "flight")) if att == "persistent" else fl
            scores[f"{window}_{att}"] = s = score_replay.score(r2, f2, m)
            score_replay.write(s, OUT, f"{fl.meta['name']}_window_{window}_attitude_{att}")
    R["B5"] = {}
    ref = {q: pickle.loads((d / f"rows_{q}.pkl").read_bytes())[0] for q in scores}
    ref["exam, attitude moved afterwards"] = [dict(e, est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], used=o["used"]) for e, o in zip(exam, o2)]
    for a_, b_ in (("prediction_logged", "prior_logged"), ("prediction_persistent", "prior_persistent"), ("prior_persistent", "exam, attitude moved afterwards")):
        if a_ in ref and b_ in ref:
            both = [(p, q) for p, q in zip(ref[a_], ref[b_]) if p["v2_est_x"] is not None and q["v2_est_x"] is not None]
            f = [math.hypot(p["v2_est_x"] - q["v2_est_x"], p["v2_est_y"] - q["v2_est_y"]) for p, q in both]
            e = [math.hypot(p["est_x"] - q["est_x"], p["est_y"] - q["est_y"]) for p, q in zip(ref[a_], ref[b_])]
            R["B5"][f"{a_} against {b_}"] = dict(fix_median_m=float(np.median(f)), fix_worst_m=max(f), output_median_m=float(np.median(e)), output_worst_m=max(e),
                                               protection_level_worst_m=max(abs(p["pl"] - q["pl"]) for p, q in zip(ref[a_], ref[b_])),
                                               other_used=sum(bool(p["used"]) != bool(q["used"]) for p, q in zip(ref[a_], ref[b_])))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{fl.meta['name']}.json").write_text(json.dumps(R, indent=2))
    print(json.dumps(R, indent=1))
    print("ROUND TRIP " + ("PASSED" if all(ok) else "FAILED: " + ", ".join(q for q, v in R["met"].items() if not v)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, type=Path); ap.add_argument("what", choices=["replay", "compare"])
    ap.add_argument("--window", default="prior"); ap.add_argument("--attitude", default="logged", choices=["logged", "persistent"])
    ap.add_argument("--from", dest="i0", type=int, default=0); ap.add_argument("--to", dest="i1", type=int)
    q = ap.parse_args()
    run(q.dir, q.window, q.attitude, q.i0, q.i1) if q.what == "replay" else compare(q.dir)
