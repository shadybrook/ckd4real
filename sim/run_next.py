"""Follow-up experiments: write verification, verify-then-stop writing, device rehearsal.

All results are SIMULATION results.

    python run_next.py                 # all three
    python run_next.py verify -t 200
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

from hippowrite import (LoopConfig, ProbeConfig, TrialConfig, World, WriteConfig,
                        adaptive_write, make_R, probe, proj_W, recall_ok, smooth_pattern,
                        sorted_units, write)
import run_v2
from run_v2 import REALISTIC, RESULTS, run_setting

_world: World | None = None
LOCAL = WriteConfig(rule="local_delta", lr=0.1, gate="observed", gate_thresh=0.5)
UNIT_KS = (1, 2, 4)


def _init():
    global _world
    _world = World()
    run_v2._init()


def _setup(rng, tc):
    R = make_R(_world, tc, rng)
    pats = np.array([smooth_pattern(_world, rng, tc.ls) for _ in range(tc.p_old)])
    return R, pats, proj_W(pats)


def verify_trial(seed):
    """One write of random strength, sometimes of the wrong pattern, then probe."""
    rng = np.random.default_rng(seed)
    tc = TrialConfig()
    R, pats, W0 = _setup(rng, tc)
    tgt = smooth_pattern(_world, rng, tc.ls)
    written = tgt if rng.random() < 0.7 else smooth_pattern(_world, rng, tc.ls)
    n_pair = int(rng.choice([2, 4, 8, 12, 16, 24]))
    W, _, fid_seen, _ = write(W0, pats, R, written, rng, REALISTIC, replace(LOCAL, n_pairings=n_pair))
    out = {"success": float(recall_ok(W, tgt, rng)), "fid_seen": fid_seen, "n_pair": n_pair}
    pc = ProbeConfig()
    for k in UNIT_KS:
        p = probe(W, R, tgt, sorted_units(R, rng, k=k), rng, pc)
        out[f"unit{k}"] = p["unit"]
        if k == UNIT_KS[0]:
            out["avg"], out["true"] = p["avg"], p["true"]
    return out


def auc(score, label):
    score, label = np.asarray(score), np.asarray(label).astype(bool)
    pos, neg = score[label], score[~label]
    if not len(pos) or not len(neg):
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


def best_threshold(score, label):
    score, label = np.asarray(score), np.asarray(label).astype(bool)
    cands = np.unique(score)
    acc = [((score > t) == label).mean() for t in cands]
    i = int(np.argmax(acc))
    return float(cands[i]), float(acc[i])


def precise_threshold(score, label, precision=0.95, min_pass=10):
    """Lowest threshold at which at least `precision` of passing writes truly succeeded."""
    score, label = np.asarray(score), np.asarray(label).astype(bool)
    for t in np.unique(score):
        passing = score > t
        if passing.sum() >= min_pass and label[passing].mean() >= precision:
            return float(t)
    return float(score.max())


def exp_verify(pool, trials, seed):
    seeds = np.random.SeedSequence(seed).spawn(trials)
    rows = list(pool.map(verify_trial, seeds, chunksize=4))
    y = [r["success"] for r in rows]
    readouts = [("fid_seen", "electrode average, during write (v2 gate)"),
                ("avg", "probe, electrode average"),
                ] + [(f"unit{k}", f"probe, {k} sorted unit(s) per electrode") for k in UNIT_KS] + [
                ("true", "probe, every neuron (oracle ceiling)")]
    lines = ["### verify", "",
             f"{trials} writes of random strength (2-24 pairings, 30% wrong-pattern writes), "
             f"realistic loop, 64 electrodes. Success rate {np.mean(y):.2f}.", "",
             "| readout | AUC for predicting true recall | best threshold | accuracy at it | "
             "threshold for 95% precision | mean score: success / failure |",
             "|---|---|---|---|---|---|"]
    thresholds = {}
    for key, label in readouts:
        s = [r[key] for r in rows]
        th, acc = best_threshold(s, y)
        thresholds[key] = precise_threshold(s, y)
        ms = np.mean([v for v, l in zip(s, y) if l]); mf = np.mean([v for v, l in zip(s, y) if not l])
        lines.append(f"| {label} | {auc(s, y):.2f} | {th:.2f} | {acc:.2f} | "
                     f"{thresholds[key]:.2f} | {ms:.2f} / {mf:.2f} |")
    lines.append(f"\nAlways answering the majority class would score {max(np.mean(y), 1 - np.mean(y)):.2f}.")
    table = "\n".join(lines)
    (RESULTS / "verify.md").write_text(table + "\n")
    (RESULTS / "verify.json").write_text(json.dumps({"rows": rows, "thresholds": thresholds}))
    print(table, flush=True)
    return thresholds


def adaptive_trial(args):
    seed, dead, mode, readout, thresh = args
    rng = np.random.default_rng(seed)
    tc = TrialConfig(dead_frac=dead)
    R, pats, W0 = _setup(rng, tc)
    tgt = smooth_pattern(_world, rng, tc.ls)
    units = sorted_units(R, rng, k=2)
    if mode == "fixed":
        W, *_ = write(W0, pats, R, tgt, rng, REALISTIC, replace(LOCAL, n_pairings=thresh))
        used = thresh
    else:
        key = "unit" if readout.startswith("unit") else readout
        W, used = adaptive_write(W0, R, tgt, rng, REALISTIC, LOCAL, units, ProbeConfig(),
                                 key, thresh)
    return {"new": float(recall_ok(W, tgt, rng)),
            "old": float(np.mean([recall_ok(W, p, rng) for p in pats])),
            "pairings": float(used)}


def exp_adaptive(pool, trials, seed, thresholds):
    settings = []
    for dead in (0.0, 0.25):
        settings += [(dead, "fixed 20 pairings", "fixed", None, 20),
                     (dead, "fixed 40 pairings", "fixed", None, 40),
                     (dead, "stop when electrode-average probe passes", "adaptive", "avg",
                      thresholds["avg"]),
                     (dead, "stop when 2-unit probe passes", "adaptive", "unit2",
                      thresholds["unit2"])]
    lines = ["### adaptive", "",
             "Realistic loop, 64 electrodes, local delta rule. Adaptive writes pair 2 at a time, "
             "probe, and stop after two consecutive passes at the 95%-precision threshold "
             "from the verify experiment (at most 40 pairings).", "",
             "| dead electrodes | procedure | new | old | mean pairings |", "|---|---|---|---|---|"]
    seeds = np.random.SeedSequence(seed).spawn(trials)
    for dead, label, mode, readout, th in settings:
        rows = list(pool.map(adaptive_trial, [(s, dead, mode, readout, th) for s in seeds], chunksize=4))
        m = {k: np.mean([r[k] for r in rows]) for k in rows[0]}
        se = np.std([r["new"] for r in rows]) / np.sqrt(trials)
        lines.append(f"| {int(dead * 100)}% | {label} | {m['new']:.2f} ± {se:.2f} | "
                     f"{m['old']:.2f} | {m['pairings']:.1f} |")
        print(lines[-1], flush=True)
    table = "\n".join(lines) + f"\n\n{trials} trials per setting, seed {seed}.\n"
    (RESULTS / "adaptive.md").write_text(table)
    print(table, flush=True)


def exp_rehearsal(pool, trials, seed):
    methods = [
        ("plan rule (oracle)", WriteConfig()),
        ("local, no protection", LOCAL),
        ("local + spontaneous replay 2", replace(LOCAL, replay=2, lr_replay=0.1)),
        ("local + device rehearsal 1", replace(LOCAL, rehearse=1)),
        ("local + device rehearsal 2", replace(LOCAL, rehearse=2)),
        ("local + rehearsal 2 + replay 2", replace(LOCAL, rehearse=2, replay=2, lr_replay=0.1)),
    ]
    ks = (1, 3, 6, 10)
    lines = ["### rehearsal", "",
             "Realistic loop, 64 electrodes, 20 pairings per new memory, written one after another. "
             "Cells: mean recall of all written memories / first written / old memories.", "",
             "| method | " + " | ".join(f"{k} writes" for k in ks) + " |",
             "|---|" + "---|" * len(ks)]
    per_position = {}
    for label, wc in methods:
        cells = []
        for k in ks:
            tc = TrialConfig(n_writes=k, control=False)
            m = run_setting(pool, tc, REALISTIC, wc, trials, seed)
            cells.append(f"{m['new']:.2f} / {m['first']:.2f} / {m['old']:.2f}")
            if k == ks[-1]:
                per_position[label] = [m[f"w{i}"] for i in range(k)]
            print(f"[rehearsal] {label} {k} writes: {cells[-1]}", flush=True)
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += ["", f"Recall of each memory after {ks[-1]} writes, oldest first:", "",
              "| method | " + " | ".join(f"#{i + 1}" for i in range(ks[-1])) + " |",
              "|---|" + "---|" * ks[-1]]
    for label, v in per_position.items():
        lines.append(f"| {label} | " + " | ".join(f"{x:.2f}" for x in v) + " |")
    table = "\n".join(lines) + f"\n\n{trials} trials per setting, seed {seed}.\n"
    (RESULTS / "rehearsal.md").write_text(table)
    (RESULTS / "rehearsal.json").write_text(json.dumps(per_position))
    print(table, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiments", nargs="*", default=["verify", "adaptive", "rehearsal"])
    ap.add_argument("-t", "--trials", type=int, default=100)
    ap.add_argument("--verify-trials", type=int, default=400)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    with ProcessPoolExecutor(os.cpu_count(), initializer=_init) as pool:
        thresholds = None
        for name in args.experiments:
            t0 = time.time()
            if name == "verify":
                thresholds = exp_verify(pool, args.verify_trials, args.seed)
            elif name == "adaptive":
                if thresholds is None:
                    thresholds = json.loads((RESULTS / "verify.json").read_text())["thresholds"]
                exp_adaptive(pool, args.trials, args.seed, thresholds)
            elif name == "rehearsal":
                exp_rehearsal(pool, args.trials, args.seed)
            print(f"({name}: {time.time() - t0:.0f}s)\n", flush=True)


if __name__ == "__main__":
    main()
