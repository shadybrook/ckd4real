"""Calibrate v2's gates on ONE run, then score v1 vs v2 on every run.

1. Reproducibility: v1 columns in results/s0_v2 must equal the original
   results/s0 run exactly (same seeds, same code path, rebuilt environment).
2. Calibration on CALIBRATION only: grid over the stage-1 thresholds, choose the
   most fixes with zero accepted fixes over 5 m; ties go to the stricter margin.
3. The chosen thresholds are frozen and applied to the other runs (held out).

Usage: python evaluate_v2.py [--results ../../results]
"""

import argparse
import csv
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from gates import GateConfig, apply_gates

HERE = Path(__file__).resolve().parent
CALIBRATION = "drift"
ORDER = ["gps", "drift", "drift_hard", "kelso_mixed_2020_gps", "kelso_mixed_2020", "kelso_mixed_2018",
         "kelso_dunes_2020", "kelso_dunes_2018"]
V1_COLS = ["t", "true_x", "true_y", "est_x", "est_y", "accepted", "reason", "correlation"]
NUM = {"t", "true_x", "true_y", "prior_x", "prior_y", "est_x", "est_y", "err_m", "odo_x", "odo_y", "v2_est_x",
       "v2_est_y", "v2_err_m", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m"}


def load(path: Path):
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        for k in NUM:
            if k in r:
                r[k] = float(r[k]) if r[k] not in ("", "None") else None
        r["accepted"] = r["accepted"] == "True"
    return rows


def score(errs):
    e = np.array(errs, float)
    if len(e) == 0:
        return dict(n=0, median=None, p95=None, max=None, over5=0, over10=0)
    return dict(n=int(len(e)), median=float(np.median(e)), p95=float(np.percentile(e, 95)), max=float(e.max()),
                over5=int((e > 5).sum()), over10=int((e > 10).sum()))


def v2_decisions(rows, cfg):
    return apply_gates(rows, cfg)


def evaluate(rows, cfg):
    d = v2_decisions(rows, cfg)
    acc = [r["v2_err_m"] for r, x in zip(rows, d) if x["accepted"]]
    reasons = {}
    for x in d:
        if not x["accepted"]:
            reasons[x["reason"]] = reasons.get(x["reason"], 0) + 1
    out = score(acc)
    out["rate"] = len(acc) / len(rows)
    out["rejected_by_reason"] = reasons
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(HERE.parent.parent / "results"))
    args = ap.parse_args()
    res = Path(args.results)
    runs = {name: load(res / "s0_v2" / name / "frames.csv") for name in ORDER if (res / "s0_v2" / name).exists()}

    repro = {}
    for name, rows in runs.items():
        old = list(csv.DictReader(open(res / "s0" / name / "frames.csv")))
        new = list(csv.DictReader(open(res / "s0_v2" / name / "frames.csv")))
        same = len(old) == len(new) and all(o[c] == n[c] for o, n in zip(old, new) for c in V1_COLS)
        repro[name] = same
        print(f"reproducible v1 {name}: {'identical' if same else 'DIFFERENT'}")

    base = GateConfig()
    grid = []
    cal = runs[CALIBRATION]
    for best, margin, agree in itertools.product([0.2, 0.3, 0.4, 0.5], [0.02, 0.05, 0.1, 0.15, 0.2],
                                                 [2.0, 5.0, math.inf]):
        cfg = replace(base, ncc_best_min=best, ncc_margin_min=margin, agree_max_m=agree)
        m = evaluate(cal, cfg)
        grid.append((m["over5"] == 0, m["n"], margin, best, -agree if math.isfinite(agree) else -1e9, cfg, m))
    feasible = [g for g in grid if g[0]]
    if not feasible:
        raise SystemExit("no threshold set gives zero >5 m fixes on the calibration run")
    chosen = max(feasible, key=lambda g: (g[1], g[2], g[3], g[4]))
    cfg = chosen[5]
    print(f"calibrated on '{CALIBRATION}': {cfg.as_dict()} -> {chosen[6]['n']} fixes, 0 over 5 m")
    stage1_only = replace(cfg, min_support=0)

    table = {}
    for name, rows in runs.items():
        v1 = score([r["err_m"] for r in rows if r["accepted"]])
        v1["rate"] = v1["n"] / len(rows)
        table[name] = dict(held_out=name != CALIBRATION, frames=len(rows), v1=v1,
                           v2_stage1_only=evaluate(rows, stage1_only), v2=evaluate(rows, cfg))

    def f(x):
        return "-" if x is None else f"{x:.1f}"

    lines = ["| Run | | v1 accepted | v1 med / p95 / max | v1 >5 m | v2 accepted | v2 med / p95 / max | v2 >5 m | v2 >10 m |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, t in table.items():
        a, b = t["v1"], t["v2"]
        lines.append(f"| `{name}` | {'held out' if t['held_out'] else 'calibration'} | {100 * a['rate']:.0f}% | "
                     f"{f(a['median'])} / {f(a['p95'])} / {f(a['max'])} | {a['over5']} | {100 * b['rate']:.0f}% | "
                     f"{f(b['median'])} / {f(b['p95'])} / {f(b['max'])} | {b['over5']} | {b['over10']} |")
    md = "\n".join(lines)
    print(md)
    out = dict(calibration_run=CALIBRATION, gate_config=cfg.as_dict(), v1_reproducible=repro, table=table,
               odometry_model="scale +1 %, yaw drift 0.5 deg/min, 0.05 m per-frame noise (run_s0.py)")
    (res / "s0_v2" / "evaluation.json").write_text(json.dumps(out, indent=2))
    (res / "s0_v2" / "evaluation.md").write_text(md + "\n")


if __name__ == "__main__":
    main()
