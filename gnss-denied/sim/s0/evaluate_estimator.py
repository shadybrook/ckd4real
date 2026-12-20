"""Score estimator.py (filter + innovation gate) on the S0 batch, against the stage-2 gate.

Uses the logged batch frames (results/s0_batch); nothing is re-rendered. The filter starts from
the frame-0 prior with the prior's sigma (gps 3 m, drift 25 m) and then uses only VIO odometry
and map fixes. Every frame is scored, not only fix frames:
  nav error        |estimate - truth| on every frame after the first used fix
  misleading (MI)  error > protection level
  hazardous (HMI)  error > 10 m alert limit while PL < 10 m (the system says "fine" and is not)
  available        PL < 15 m
Injected confident wrong fixes are the evaluate_batch.py kinds plus a long stuck match
(20 frames = 10 s on the same wrong place).

Usage: python evaluate_estimator.py [--batch ../../results/s0_batch]
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

import run_s0
from estimator import FilterConfig, run_filter
from evaluate_batch import frozen_config
from evaluate_v2 import load
from gates import apply_gates

HERE = Path(__file__).resolve().parent
ALERT_M = 15.0   # S1 alert limit, locked 2026-12-20 (README "S1 requirements")
INIT_SIGMA = {"gps": 3.0, "drift": 25.0}
KINDS = {"single": (1, False), "burst_random": (3, True), "burst_sticky": (3, False), "sticky_10s": (20, False)}
INJ_SEED = 20261221


def inject(rows, span, new_offset_each_frame, window_s, rng):
    rows = [dict(r) for r in rows]
    dt = rows[1]["t"] - rows[0]["t"]
    T = rows[-1]["t"]
    gap = window_s + 2.0 + span * dt
    t = rng.uniform(window_s + 10.0, window_s + 10.0 + gap)    # after acquisition
    idx = []
    while t + span * dt < T:
        i0 = int(round(t / dt))
        ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
        for j in range(i0, min(i0 + span, len(rows))):
            if new_offset_each_frame and j > i0:
                ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
            r = rows[j]
            r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang),
                     v2_est_y=r["true_y"] + mag * math.sin(ang), v2_err_m=mag,
                     v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0), v2_ncc_best=0.5, v2_ncc_second=0.2,
                     v2_ncc_margin=0.3, v2_agree_m=0.0)
            idx.append(j)
        t += gap + rng.uniform(0, 4.0)
    return rows, set(idx)


def nav_stats(rows, out):
    first = next((i for i, o in enumerate(out) if o["used"]), None)
    if first is None:
        return dict(acquired=False, frames=0, errs=[], mi=0, hmi=0, avail=0, acq_t=None)
    errs, mi, hmi, avail = [], 0, 0, 0
    for r, o in zip(rows[first:], out[first:]):
        e = math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"])
        errs.append(e)
        mi += e > o["pl"]
        hmi += e > ALERT_M and o["pl"] < ALERT_M
        avail += o["pl"] < ALERT_M
    return dict(acquired=True, frames=len(errs), errs=errs, mi=mi, hmi=hmi, avail=avail, acq_t=rows[first]["t"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default=str(HERE.parent.parent / "results" / "s0_batch"))
    args = ap.parse_args()
    batch = Path(args.batch)
    gcfg, fcfg = frozen_config(), FilterConfig()
    res = dict(filter_config=fcfg.as_dict(), gate_config=gcfg.as_dict(), alert_m=ALERT_M, scenarios={})
    for sd in sorted(p for p in batch.iterdir() if p.is_dir()):
        prior_kind = run_s0.SCENARIOS[sd.name]["prior"]
        agg = dict(loops=0, acquired=0, frames=0, errs=[], mi=0, hmi=0, avail=0, acq_t=[], used=0, gate_acc=0,
                   all_frames=0, loops_max_err=[])
        inj = {k: dict(frames=0, used=0, stage2_accepted=0, max_err_during_after=0.0, real_used_base=0,
                       real_used_lost=0, hmi=0) for k in KINDS}
        for ld in sorted(p for p in sd.glob("loop*") if (p / "metrics.json").exists()):
            rows = load(ld / "frames.csv")
            init = (rows[0]["prior_x"], rows[0]["prior_y"])
            out = run_filter(rows, init, INIT_SIGMA[prior_kind], fcfg, gcfg)
            st = nav_stats(rows, out)
            agg["loops"] += 1
            agg["all_frames"] += len(rows)
            agg["used"] += sum(o["used"] for o in out)
            agg["gate_acc"] += sum(d["accepted"] for d in apply_gates(rows, gcfg))
            if st["acquired"]:
                agg["acquired"] += 1
                agg["acq_t"].append(st["acq_t"])
                for k in ("frames", "mi", "hmi", "avail"):
                    agg[k] += st[k]
                agg["errs"] += st["errs"]
                agg["loops_max_err"].append(max(st["errs"]))
            rng = np.random.default_rng([INJ_SEED, int(ld.name[4:]), len(sd.name)])
            for kind, (span, new_each) in KINDS.items():
                irows, idx = inject(rows, span, new_each, gcfg.window_s, rng)
                io = run_filter(irows, init, INIT_SIGMA[prior_kind], fcfg, gcfg)
                d2 = apply_gates(irows, gcfg)
                s = inj[kind]
                s["frames"] += len(idx)
                s["used"] += sum(io[j]["used"] for j in idx)
                s["stage2_accepted"] += sum(d2[j]["accepted"] for j in idx)
                lo = min(idx) if idx else len(rows)
                errs = [math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"])
                        for r, o in zip(irows[lo:], io[lo:])]
                s["max_err_during_after"] = max([s["max_err_during_after"]] + errs)
                s["hmi"] += sum(1 for r, o in zip(irows[lo:], io[lo:])
                                if math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"]) > ALERT_M
                                and o["pl"] < ALERT_M)
                others = [j for j in range(len(rows)) if j not in idx]
                s["real_used_base"] += sum(out[j]["used"] for j in others)
                s["real_used_lost"] += sum(1 for j in others if out[j]["used"] and not io[j]["used"])
        e = np.array(agg["errs"]) if agg["errs"] else np.array([np.nan])
        res["scenarios"][sd.name] = dict(
            loops=agg["loops"], acquired_loops=agg["acquired"],
            acquire_time_s=dict(median=float(np.median(agg["acq_t"])) if agg["acq_t"] else None,
                                max=float(max(agg["acq_t"])) if agg["acq_t"] else None),
            fixes_used_rate=agg["used"] / agg["all_frames"], stage2_accept_rate=agg["gate_acc"] / agg["all_frames"],
            nav_error_m=dict(median=float(np.median(e)), p95=float(np.percentile(e, 95)), max=float(np.max(e))),
            frames_scored=agg["frames"], frames_over_alert=int((e > ALERT_M).sum()),
            loops_over_alert=int(sum(1 for m in agg["loops_max_err"] if m > ALERT_M)),
            mi_frames=agg["mi"], hmi_frames=agg["hmi"], availability=agg["avail"] / max(agg["frames"], 1),
            injected=inj)

    def f1(x):
        return "-" if x is None else f"{x:.1f}"

    L = [f"Filter: `{json.dumps(fcfg.as_dict())}`", "",
         "## Natural (every frame after the first used fix; alert limit 15 m)", "",
         "| Scenario | Acquired | Acquire time med / max (s) | Fixes used (stage-2 gate) | Nav error med / p95 / max (m) | Frames > 15 m | MI (err > PL) | HMI | Available (PL < 15 m) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for n, s in res["scenarios"].items():
        a, ne = s["acquire_time_s"], s["nav_error_m"]
        L.append(f"| `{n}` | {s['acquired_loops']}/{s['loops']} | {f1(a['median'])} / {f1(a['max'])} | "
                 f"{100 * s['fixes_used_rate']:.1f}% ({100 * s['stage2_accept_rate']:.1f}%) | "
                 f"{f1(ne['median'])} / {f1(ne['p95'])} / {f1(ne['max'])} | {s['frames_over_alert']} "
                 f"({s['loops_over_alert']} loops) | {s['mi_frames']} | {s['hmi_frames']} | "
                 f"{100 * s['availability']:.1f}% |")
    L += ["", "## Injected confident wrong fixes (10–60 m): filter vs stage-2 gate", "",
          "| Scenario | single used (gate) | burst_random used (gate) | burst_sticky used (gate) | sticky 10 s used (gate) | worst nav error after injection (m) | HMI frames | real fixes lost |",
          "|---|---|---|---|---|---|---|---|"]
    for n, s in res["scenarios"].items():
        i = s["injected"]
        lost = max(i[k]["real_used_lost"] / max(i[k]["real_used_base"], 1) for k in KINDS)
        worst = max(i[k]["max_err_during_after"] for k in KINDS)
        hm = sum(i[k]["hmi"] for k in KINDS)
        L.append(f"| `{n}` | " + " | ".join(f"{i[k]['used']}/{i[k]['frames']} ({i[k]['stage2_accepted']})" for k in KINDS)
                 + f" | {worst:.1f} | {hm} | ≤{100 * lost:.1f}% |")
    md = "\n".join(L) + "\n"
    print(md)
    (batch / "evaluation_estimator.json").write_text(json.dumps(res, indent=2))
    (batch / "evaluation_estimator.md").write_text(md)


if __name__ == "__main__":
    main()
