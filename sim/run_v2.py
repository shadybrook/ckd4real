"""Experiments for the version 2 write simulator. All results are SIMULATION results.

Usage:
    python run_v2.py                    # every experiment, 100 trials per setting
    python run_v2.py rules artifact -t 40

Each experiment prints a table and writes it to ../results/<name>.md and .json.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from hippowrite import LoopConfig, TrialConfig, World, WriteConfig, trial

RESULTS = Path(__file__).resolve().parent.parent / "results"
_world: World | None = None


def _init():
    global _world
    _world = World()


def _run(args):
    seed, tc, loop, wc = args
    return trial(_world, seed, tc, loop, wc)


def run_setting(pool, tc, loop, wc, trials, seed):
    seeds = np.random.SeedSequence(seed).spawn(trials)
    rows = list(pool.map(_run, [(s, tc, loop, wc) for s in seeds], chunksize=4))
    keys = rows[0].keys()
    mean = {k: float(np.mean([r[k] for r in rows])) for k in keys}
    mean["new_se"] = float(np.std([r["new"] for r in rows]) / np.sqrt(trials))
    return mean


IDEAL = LoopConfig()
REALISTIC = LoopConfig(read_noise=0.3, delay=1, blank_prob=0.3, artifact=1.0, artifact_cancel=0.8)
PLAN = WriteConfig()  # the plan's rule: oracle gate + oracle orthogonal write
OBS_GATE = 0.5


def exp_repro():
    """The section 11 realism sweep, rerun with independent seeds."""
    out = [("baseline (ideal loop)", {}, {})]
    out += [(f"readout noise {v}", dict(read_noise=v), {}) for v in (0.3, 0.6, 1.0)]
    out += [(f"delay {v} cycles", dict(delay=v), {}) for v in (1, 2, 4)]
    out += [(f"blanking prob {v}", dict(blank_prob=v), {}) for v in (0.3, 0.6)]
    out += [(f"stim artifact {v}", dict(artifact=v), {}) for v in (0.5, 1.0, 2.0)]
    return [(lbl, TrialConfig(), replace(IDEAL, **lk), PLAN) for lbl, lk, _ in out]


def exp_loop():
    """Open versus closed loop at several electrode counts and pattern smoothness."""
    rows = []
    for ne in (16, 64, 256):
        for ls in (0.15, 0.30):
            for cl in (False, True):
                rows.append((f"{ne} elec, ls {ls}, {'closed' if cl else 'open'} loop",
                             TrialConfig(n_elec=ne, radius=0.8 / np.sqrt(ne), ls=ls),
                             replace(IDEAL, closed_loop=cl), PLAN))
    return rows


def exp_gate():
    """Replace the oracle gate with a gate on what the electrodes record."""
    rows = [("oracle gate |overlap|>0.3", TrialConfig(), IDEAL, PLAN)]
    for th in (0.3, 0.5, 0.7, 0.8):
        rows.append((f"observed gate r>{th}", TrialConfig(), IDEAL,
                     replace(PLAN, gate="observed", gate_thresh=th)))
    rows.append(("no gate", TrialConfig(), IDEAL, replace(PLAN, gate="none")))
    return rows


def _ladder(loop, suffix):
    obs = dict(gate="observed", gate_thresh=OBS_GATE)
    return [
        (f"plan: oracle orth rule lr 0.5, oracle gate{suffix}", TrialConfig(), loop, PLAN),
        (f"oracle orth rule lr 0.2, oracle gate{suffix}", TrialConfig(), loop, replace(PLAN, lr=0.2)),
        (f"oracle orth rule lr 0.2, observed gate{suffix}", TrialConfig(), loop,
         replace(PLAN, lr=0.2, **obs)),
        (f"local delta lr 0.1, observed gate{suffix}", TrialConfig(), loop,
         WriteConfig(rule="local_delta", lr=0.1, **obs)),
        (f"local delta lr 0.05, observed gate{suffix}", TrialConfig(), loop,
         WriteConfig(rule="local_delta", lr=0.05, **obs)),
        (f"local delta + replay 2, observed gate{suffix}", TrialConfig(), loop,
         WriteConfig(rule="local_delta", lr=0.1, replay=2, lr_replay=0.1, **obs)),
        (f"local delta + replay 5, observed gate{suffix}", TrialConfig(), loop,
         WriteConfig(rule="local_delta", lr=0.1, replay=5, lr_replay=0.1, **obs)),
        (f"hebbian, observed gate{suffix}", TrialConfig(), loop,
         WriteConfig(rule="hebb", lr=0.1, **obs)),
        (f"local delta, always on (no gate){suffix}", TrialConfig(), loop,
         WriteConfig(rule="local_delta", lr=0.02, always_on=True)),
    ]


def exp_rules():
    """Ladder from the plan's oracle write rule to synapse-local plasticity, ideal loop."""
    return _ladder(IDEAL, "")


def exp_rules_realistic():
    """The same ladder through the realistic loop (noise, delay, blanking, residual artifact)."""
    return _ladder(REALISTIC, " [realistic]")


def exp_artifact():
    """How much of a 1.0 or 2.0 artifact must be cancelled to keep the write working."""
    rows = []
    for a in (1.0, 2.0):
        for c in (0.0, 0.5, 0.8, 0.9, 0.95):
            rows.append((f"artifact {a}, {int(c * 100)}% cancelled", TrialConfig(),
                         replace(IDEAL, artifact=a, artifact_cancel=c), PLAN))
    return rows


def exp_dropout():
    """Remove electrodes at random (both read and stimulate)."""
    return [(f"{int(d * 100)}% of 64 electrodes dead", TrialConfig(dead_frac=d), IDEAL, PLAN)
            for d in (0.0, 0.25, 0.5, 0.75)]


def exp_controls():
    """Plan controls: wrong pattern, no stimulation, unstructured (random) targets."""
    local = WriteConfig(rule="local_delta", lr=0.1, replay=2, lr_replay=0.1,
                        gate="observed", gate_thresh=OBS_GATE)
    return [
        ("plan rule, smooth target", TrialConfig(nostim=True), IDEAL, PLAN),
        ("plan rule, random target", TrialConfig(nostim=True, target="random"), IDEAL, PLAN),
        ("local+replay, smooth target", TrialConfig(nostim=True), IDEAL, local),
        ("local+replay, random target", TrialConfig(nostim=True, target="random"), IDEAL, local),
    ]


def exp_sequential():
    """Write several new memories one after another."""
    local = WriteConfig(rule="local_delta", lr=0.1, replay=2, lr_replay=0.1,
                        gate="observed", gate_thresh=OBS_GATE)
    rows = []
    for k in (1, 3, 6):
        rows.append((f"plan rule, {k} writes", TrialConfig(n_writes=k, control=False), IDEAL, PLAN))
        rows.append((f"local+replay, {k} writes", TrialConfig(n_writes=k, control=False), IDEAL, local))
    return rows


def exp_recipe():
    """Best local recipe through the realistic loop: does a denser array buy robustness?"""
    local = WriteConfig(rule="local_delta", lr=0.1, replay=2, lr_replay=0.1,
                        gate="observed", gate_thresh=OBS_GATE)
    rows = []
    for ne in (64, 256):
        for dead in (0.0, 0.25):
            tc = TrialConfig(n_elec=ne, radius=0.8 / np.sqrt(ne), dead_frac=dead)
            rows.append((f"{ne} elec, {int(dead * 100)}% dead, plan rule", tc, REALISTIC, PLAN))
            rows.append((f"{ne} elec, {int(dead * 100)}% dead, local+replay", tc, REALISTIC, local))
    return rows


def exp_datamatched():
    """Best recipe when memories are only as locally correlated as real MTL tuning.

    Neighbour (same-electrode) tuning correlation per weight: 1.0 -> 0.91 (the original
    simulation), 0.9 -> 0.60, 0.7 -> 0.34 (real category-selective pairs on one wire,
    about 0.30), 0.5 -> 0.16, 0.3 -> 0.05 (real pairs overall, about 0.04).
    """
    local = WriteConfig(rule="local_delta", lr=0.1, replay=2, lr_replay=0.1,
                        gate="observed", gate_thresh=OBS_GATE)
    rows = []
    for ne in (64, 256):
        for w in (1.0, 0.9, 0.7, 0.5, 0.3):
            tc = TrialConfig(n_elec=ne, radius=0.8 / np.sqrt(ne), smooth_weight=w)
            rows.append((f"{ne} elec, smooth weight {w}", tc, REALISTIC, local))
    return rows


EXPERIMENTS = {
    "repro": exp_repro,
    "loop": exp_loop,
    "gate": exp_gate,
    "rules": exp_rules,
    "rules_realistic": exp_rules_realistic,
    "artifact": exp_artifact,
    "dropout": exp_dropout,
    "controls": exp_controls,
    "sequential": exp_sequential,
    "recipe": exp_recipe,
    "datamatched": exp_datamatched,
}

COLUMNS = [("new", "new"), ("old", "old"), ("ctrl", "ctrl"), ("nostim", "no-stim"),
           ("first", "1st write"), ("fid", "fid"), ("fid_obs", "fid seen"),
           ("accept", "accepted"), ("capture", "capture")]


def fmt_table(name, results):
    present = [(k, h) for k, h in COLUMNS if any(k in m for _, m in results)]
    head = "| setting | " + " | ".join(h for _, h in present) + " |"
    sep = "|---|" + "---|" * len(present)
    lines = [f"### {name}", "", head, sep]
    for label, m in results:
        cells = []
        for k, _ in present:
            if k not in m:
                cells.append("")
            elif k == "new":
                cells.append(f"{m['new']:.2f} ± {m['new_se']:.2f}")
            else:
                cells.append(f"{m[k]:.2f}")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiments", nargs="*", default=list(EXPERIMENTS))
    ap.add_argument("-t", "--trials", type=int, default=100)
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    with ProcessPoolExecutor(args.jobs, initializer=_init) as pool:
        for name in args.experiments:
            t0 = time.time()
            settings = EXPERIMENTS[name]()
            results = []
            for label, tc, loop, wc in settings:
                # Same seed for every setting: paired comparisons on identical memories,
                # targets and electrode layouts (common random numbers).
                m = run_setting(pool, tc, loop, wc, args.trials, args.seed)
                results.append((label, m))
                print(f"[{name}] {label:52s} new {m['new']:.2f}±{m['new_se']:.2f} "
                      f"old {m['old']:.2f} fid {m['fid']:.2f}", flush=True)
            table = fmt_table(name, results)
            doc = (EXPERIMENTS[name].__doc__ or "").strip()
            (RESULTS / f"{name}.md").write_text(f"{table}\n\n{doc}\n\n"
                                                f"{args.trials} trials per setting, seed {args.seed}.\n")
            (RESULTS / f"{name}.json").write_text(json.dumps({
                "trials": args.trials, "seed": args.seed,
                "settings": [{"label": l, "trial": asdict(tc), "loop": asdict(lp),
                              "write": asdict(wc), "result": m}
                             for (l, tc, lp, wc), (_, m) in zip(settings, results)],
            }, indent=1))
            print(f"\n{table}\n({time.time() - t0:.0f}s)\n", flush=True)


if __name__ == "__main__":
    main()
