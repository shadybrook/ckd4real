"""Score the S0 batch with v2's FROZEN gates, and test the odometry gate with injected outliers.

1. Natural results: v1 and v2 per scenario, pooled over loops, with 95% intervals.
   Intervals are a bootstrap over loops (loops are independent; frames within a loop are not).
   When no fix is over 10 m, the bound is the one-sided 95% "rule of three" on fixes.
2. Injected outliers (synthetic, decision layer only). In each loop, events are placed at
   least window_s + 2 s apart so they cannot support one another. Each event replaces the
   v2 candidate of real frames with truth + a 10-60 m offset, with features that PASS stage 1
   (ncc_best 0.5, margin 0.3, agree 0): the worst case, a confident wrong match.
     single         one frame
     burst_random   3 consecutive frames, a new random offset each frame
     burst_sticky   3 consecutive frames, the same offset (a stuck match on the wrong place:
                    the frames agree with each other once odometry is removed)
   Reported: fraction of injected frames accepted, and how many real fixes were lost.
   This tests stage 2 only. Whether real wrong matches pass stage 1 is what part 1 measures.

Gate thresholds are read from results/s0_v2/evaluation.json and not re-tuned.

Usage: python evaluate_batch.py [--batch ../../results/s0_batch]
"""

import argparse
import csv
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from evaluate_v2 import load, score
from gates import GateConfig, apply_gates

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent.parent / "results"
INJ_SEED = 20261220
KINDS = ("single", "burst_random", "burst_sticky")


def frozen_config():
    g = json.loads((RESULTS / "s0_v2" / "evaluation.json").read_text())["gate_config"]
    g = {k: (math.inf if v in (None, "inf", "Infinity") else v) for k, v in g.items()}
    return GateConfig(**g)


def boot_ci(per_loop_num, per_loop_den, rng, n=4000):
    num, den = np.asarray(per_loop_num, float), np.asarray(per_loop_den, float)
    if den.sum() == 0:
        return None
    idx = rng.integers(0, len(num), (n, len(num)))
    s = num[idx].sum(1) / np.maximum(den[idx].sum(1), 1)
    return [float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))]


def summarise(loops, errs_key, rng):
    """loops: list of (n_frames, [accepted errors])"""
    frames = [n for n, _ in loops]
    acc = [len(e) for _, e in loops]
    all_e = [x for _, e in loops for x in e]
    s = score(all_e)
    over5 = [sum(1 for x in e if x > 5) for _, e in loops]
    over10 = [sum(1 for x in e if x > 10) for _, e in loops]
    s["rate"] = sum(acc) / sum(frames)
    s["rate_ci"] = boot_ci(acc, frames, rng)
    s["over5_rate"] = sum(over5) / max(sum(acc), 1)
    s["over5_rate_ci"] = boot_ci(over5, acc, rng)
    s["over10_rate"] = sum(over10) / max(sum(acc), 1)
    s["over10_upper95"] = (3.0 / sum(acc) if sum(over10) == 0 and sum(acc) else None)
    s["over10_rate_ci"] = boot_ci(over10, acc, rng) if sum(over10) else None
    s["loops_with_over10"] = int(sum(1 for x in over10 if x))
    s["per_loop_rate"] = [a / f for a, f in zip(acc, frames)]
    s["per_loop_max"] = [max(e) if e else None for _, e in loops]
    return s


def inject(rows, kind, cfg, rng):
    rows = [dict(r) for r in rows]
    T = rows[-1]["t"]
    dt = rows[1]["t"] - rows[0]["t"]
    span = 3 if kind != "single" else 1
    gap = cfg.window_s + 2.0 + span * dt
    t = rng.uniform(cfg.window_s, cfg.window_s + gap)      # leave the start for real fixes to build support
    injected = set()
    while t + span * dt < T:
        i0 = int(round(t / dt))
        ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
        for j in range(i0, min(i0 + span, len(rows))):
            if kind == "burst_random" and j > i0:
                ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
            r = rows[j]
            r["v2_reason"] = ""
            r["v2_est_x"] = r["true_x"] + mag * math.cos(ang)
            r["v2_est_y"] = r["true_y"] + mag * math.sin(ang)
            r["v2_err_m"] = mag
            r["v2_raw_std"] = max(r["v2_raw_std"] or 0.0, 20.0)
            r["v2_ncc_best"], r["v2_ncc_second"], r["v2_ncc_margin"], r["v2_agree_m"] = 0.5, 0.2, 0.3, 0.0
            injected.add(j)
        t += gap + rng.uniform(0, 4.0)
    return rows, injected


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default=str(RESULTS / "s0_batch"))
    args = ap.parse_args()
    batch = Path(args.batch)
    cfg = frozen_config()
    support2 = replace(cfg, min_support=2)
    rng = np.random.default_rng(0)
    out = dict(gate_config=cfg.as_dict(), scenarios={})
    scen_dirs = sorted(p for p in batch.iterdir() if p.is_dir())
    for sd in scen_dirs:
        loop_dirs = sorted(p for p in sd.glob("loop*") if (p / "metrics.json").exists())
        if not loop_dirs:
            continue
        v1, v2, v2s2 = [], [], []
        inj = {k: dict(frames=0, accepted=0, events=0, events_any_accepted=0, real_lost=0, real_base=0)
               for k in KINDS}
        inj_s2 = {k: dict(frames=0, accepted=0) for k in KINDS}
        tilt, wall = [], []
        for ld in loop_dirs:
            rows = load(ld / "frames.csv")
            m = json.loads((ld / "metrics.json").read_text())
            tilt.append(m["max_tilt_deg"]); wall.append(m["wall_time_s"])
            n = len(rows)
            v1.append((n, [r["err_m"] for r in rows if r["accepted"]]))
            d = apply_gates(rows, cfg)
            v2.append((n, [r["v2_err_m"] for r, x in zip(rows, d) if x["accepted"]]))
            d2 = apply_gates(rows, support2)
            v2s2.append((n, [r["v2_err_m"] for r, x in zip(rows, d2) if x["accepted"]]))
            loop_rng = np.random.default_rng([INJ_SEED, int(ld.name[4:]), len(sd.name)])
            for kind in KINDS:
                irows, idx = inject(rows, kind, cfg, loop_rng)
                di = apply_gates(irows, cfg)
                di2 = apply_gates(irows, support2)
                st = inj[kind]
                st["frames"] += len(idx)
                st["accepted"] += sum(1 for j in idx if di[j]["accepted"])
                inj_s2[kind]["frames"] += len(idx)
                inj_s2[kind]["accepted"] += sum(1 for j in idx if di2[j]["accepted"])
                events = sorted(idx)
                groups, cur = [], []
                for j in events:
                    if cur and j != cur[-1] + 1:
                        groups.append(cur); cur = []
                    cur.append(j)
                if cur:
                    groups.append(cur)
                st["events"] += len(groups)
                st["events_any_accepted"] += sum(1 for g in groups if any(di[j]["accepted"] for j in g))
                others = [j for j in range(n) if j not in idx]
                st["real_base"] += sum(1 for j in others if d[j]["accepted"])
                st["real_lost"] += sum(1 for j in others if d[j]["accepted"] and not di[j]["accepted"])
        for kind in KINDS:
            st = inj[kind]
            st["frame_accept_rate"] = st["accepted"] / max(st["frames"], 1)
            st["event_accept_rate"] = st["events_any_accepted"] / max(st["events"], 1)
            st["real_lost_rate"] = st["real_lost"] / max(st["real_base"], 1)
            inj_s2[kind]["frame_accept_rate"] = inj_s2[kind]["accepted"] / max(inj_s2[kind]["frames"], 1)
        out["scenarios"][sd.name] = dict(
            loops=len(loop_dirs), v1=summarise(v1, "err_m", rng), v2=summarise(v2, "v2_err_m", rng),
            v2_min_support_2=summarise(v2s2, "v2_err_m", rng), injected=inj, injected_min_support_2=inj_s2,
            max_tilt_deg=max(tilt), wall_time_s=dict(median=float(np.median(wall)), total=float(sum(wall))))

    def f(x, nd=1):
        return "-" if x is None else f"{x:.{nd}f}"

    def pct(x):
        return "-" if x is None else f"{100 * x:.1f}%"

    def ci(c):
        return "" if c is None else f" [{100 * c[0]:.1f}–{100 * c[1]:.1f}]"

    L = [f"Gates frozen from s0_v2: `{json.dumps(cfg.as_dict())}`", "",
         "## Natural results (pooled over loops; [95% bootstrap over loops])", "",
         "| Scenario | Loops | v1 accepted | v1 med / p95 / max (m) | v1 >10 m | v2 accepted | v2 med / p95 / max (m) | v2 >5 m | v2 >10 m |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, s in out["scenarios"].items():
        a, b = s["v1"], s["v2"]
        b10 = (f"0 (≤{pct(b['over10_upper95'])})" if b["over10"] == 0 and b["over10_upper95"] is not None
               else f"{b['over10']} in {b['loops_with_over10']} loops")
        L.append(f"| `{name}` | {s['loops']} | {pct(a['rate'])}{ci(a['rate_ci'])} | {f(a['median'])} / {f(a['p95'])} / "
                 f"{f(a['max'])} | {a['over10']} in {a['loops_with_over10']} loops | {pct(b['rate'])}{ci(b['rate_ci'])} | "
                 f"{f(b['median'])} / {f(b['p95'])} / {f(b['max'])} | {b['over5']} ({pct(b['over5_rate'])}) | {b10} |")
    L += ["", "## Injected confident wrong fixes (10–60 m), stage 2 = odometry gate", "",
          "| Scenario | single: accepted | burst_random: accepted | burst_sticky: frames accepted | burst_sticky: events with any accepted | real fixes lost | min_support=2: sticky frames accepted |",
          "|---|---|---|---|---|---|---|"]
    for name, s in out["scenarios"].items():
        i, i2 = s["injected"], s["injected_min_support_2"]
        lost = max(i[k]["real_lost_rate"] for k in KINDS)
        L.append(f"| `{name}` | {i['single']['accepted']}/{i['single']['frames']} | "
                 f"{i['burst_random']['accepted']}/{i['burst_random']['frames']} | "
                 f"{i['burst_sticky']['accepted']}/{i['burst_sticky']['frames']} | "
                 f"{i['burst_sticky']['events_any_accepted']}/{i['burst_sticky']['events']} | ≤{pct(lost)} | "
                 f"{i2['burst_sticky']['accepted']}/{i2['burst_sticky']['frames']} |")
    md = "\n".join(L) + "\n"
    print(md)
    (batch / "evaluation_batch.json").write_text(json.dumps(out, indent=2))
    (batch / "evaluation_batch.md").write_text(md)


if __name__ == "__main__":
    main()
