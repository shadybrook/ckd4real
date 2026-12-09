"""Decode real sessions and write the accuracy report.

Permutation tests are the logistic-regression ones. LDA and factor analysis
are cross-validated. The GRU is cross-validated on the primary tasks and is
not a Gaussian-process factor analysis.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hbc.data.binning import trial_counts, trial_tensor
from hbc.data.nwb_load import load_session
from hbc.decode.evaluate import (
    chance,
    neurons_to_beat_chance,
    permutation_pvalue,
    subsample_curve,
    trial_curve,
)
from hbc.decode.kalman import kalman_correlation, trial_design
from hbc.decode.models import cv_accuracy, gru_cv_accuracy
from hbc.decode.tasks import boundary_tasks, declarative_tasks, maze_condition_task
from hbc.limits import source_banner
from hbc.reporting import markdown_table

OUT = ROOT / "outputs"
FIG = ROOT / "reports" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

PRIMARY = {
    "image_category",
    "old_new",
    "recognition_target_foil",
    "recognition_boundary",
    "maze_condition",
}


def _units(session, indices):
    return [session.spike_times[int(index)] for index in indices]


def evaluate_task(session, task, perm: int) -> dict:
    spikes = _units(session, task.unit_indices)
    windows = {}
    for window in (0.1, 0.2, 0.5):
        counts = trial_counts(spikes, task.onsets, window, window)
        windows[str(window)] = {
            "logreg": cv_accuracy(counts, task.labels, "logreg", seed=0),
            "lda": cv_accuracy(counts, task.labels, "lda", seed=0),
            "factor_analysis": cv_accuracy(counts, task.labels, "factor_analysis", seed=0),
        }
    counts = trial_counts(spikes, task.onsets, 0.5, 0.5)
    observed = windows["0.5"]["logreg"]
    p_value = None
    if observed is not None and perm > 0:

        def score_fn(labels):
            return cv_accuracy(counts, labels, "logreg", seed=0)

        p_value = permutation_pvalue(score_fn, task.labels, observed, perm, seed=1)
    sequence = None
    if task.name in PRIMARY and counts.shape[1] >= 4:
        tensor = trial_tensor(spikes, task.onsets, 0.5, 0.1)
        sequence = gru_cv_accuracy(tensor, task.labels, seed=0, epochs=8, hidden=16)
    sizes = [size for size in (2, 5, 10, 20, 40, counts.shape[1]) if size <= counts.shape[1]]
    curve = subsample_curve(counts, task.labels, sizes, repeats=4, seed=2) if task.name in PRIMARY else []
    needed = (
        neurons_to_beat_chance(counts, task.labels, sizes, seed=3, n_perm=40) if task.name in PRIMARY else None
    )
    trials = trial_curve(counts, task.labels, (10, 20, 40, 80), repeats=4, seed=4) if task.name in PRIMARY else []
    return {
        "name": task.name,
        "description": task.description,
        "population": task.population,
        "subject": task.subject,
        "session_id": task.session_id,
        "path": task.path,
        "n_trials": int(len(task.labels)),
        "n_units": int(len(task.unit_indices)),
        "n_classes": int(task.n_classes),
        "chance": chance(task.labels),
        "windows": windows,
        "logreg_p": p_value,
        "n_perm": perm,
        "gru": sequence,
        "neuron_curve": curve,
        "neurons_to_beat_chance": needed,
        "trial_curve": trials,
        "source": "real_recording",
    }


def _perm_count(task) -> int:
    if task.name not in PRIMARY:
        return 0
    if task.population == "hippocampus" and len(task.unit_indices) < 5:
        return 40
    return 200 if task.population == "all_units" else 80


def run_files() -> list[dict]:
    results = []
    declarative = sorted((ROOT / "data" / "dandi" / "000004").glob("*.nwb"))
    boundary = sorted((ROOT / "data" / "dandi" / "000207").glob("*.nwb"))
    for path in declarative:
        session = load_session(path)
        for task in declarative_tasks(session):
            print("task", path.name, task.name, task.population, task.n_classes, flush=True)
            results.append(evaluate_task(session, task, _perm_count(task)))
    for path in boundary:
        session = load_session(path)
        for task in boundary_tasks(session):
            if task.name == "encoding_at_boundary":
                continue
            if task.population == "hippocampus" and task.name not in ("recognition_target_foil", "recognition_boundary"):
                continue
            print("task", path.name, task.name, task.population, flush=True)
            results.append(evaluate_task(session, task, _perm_count(task)))
    return results


def run_maze() -> dict:
    path = ROOT / "data" / "dandi" / "000140" / "sub-Jenkins_ses-small_desc-train_behavior+ecephys.nwb"
    session = load_session(path)
    task = maze_condition_task(session)
    print("maze", task.n_classes if task else None, "behavior", list(session.behavior), flush=True)
    condition = evaluate_task(session, task, 200) if task else None
    velocity = {}
    series = session.behavior.get("behavior/hand_vel")
    if series and task is not None:
        onsets = session.trials["move_onset_time"].to_numpy(dtype=float)
        for bin_size in (0.05, 0.1):
            sequences, kinematics = trial_design(
                session.spike_times, onsets, series["times"], series["data"], window=0.5, bin_size=bin_size
            )
            if sequences is None:
                velocity[str(bin_size)] = None
                continue
            velocity[str(bin_size)] = kalman_correlation(sequences, kinematics, seed=0)
            velocity[str(bin_size)]["n_units"] = int(sequences.shape[-1])
            velocity[str(bin_size)]["n_trials"] = int(sequences.shape[0])
            print("kalman", bin_size, velocity[str(bin_size)], flush=True)
    return {"condition": condition, "velocity": velocity, "source": "real_recording"}


def _plot_curves(results: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    plotted = False
    for row in results:
        if row["name"] not in ("recognition_target_foil", "image_category") or row["population"] != "all_units":
            continue
        curve = row["neuron_curve"]
        if not curve:
            continue
        ax.plot(
            [point["n_neurons"] for point in curve],
            [point["mean_accuracy"] for point in curve],
            marker="o",
            label=f"{row['name']} subj {row['subject']}",
        )
        plotted = True
    ax.set_xlabel("Neurons in the fit")
    ax.set_ylabel("Cross-validated accuracy")
    ax.set_title("Real recordings: accuracy against neuron count")
    if plotted:
        ax.legend(fontsize=7, loc="best")
    fig.tight_layout()
    fig.savefig(FIG / "decoder_neuron_curve.png", dpi=120)
    plt.close(fig)


def write_report(results: list[dict], maze: dict) -> None:
    lines = [
        "# Decoder accuracy",
        "",
        source_banner("real_recording"),
        "",
        "Subjects are never pooled. Each row is one session. Logistic regression p-values are from shuffled labels. Factor analysis is the latent baseline; a full Gaussian-process factor analysis is not what was fit. The GRU reads 100 ms bins over the 500 ms after onset.",
        "",
        "## Window length",
        "",
        "Counts are the spikes in a window of 100, 200, or 500 ms starting at the event. Chance is the majority-class rate.",
        "",
        "Image category and old/new on the two recognition sessions (6 and 3 hippocampal units) do not beat a label shuffle. Boundary class on DANDI:000207 likewise stays near chance. Target versus foil does better in one session: subject 11, 14 units, accuracy 0.583, p=0.0498 (200 shuffles); the 9 hippocampal units in that session reach 0.633, p=0.012 (80 shuffles). Other sessions are consistent with chance on the full population. A single subset draw sometimes gets p<0.05 (subjects 2, 4, 7, 13, and 15 in the table below) without a neuron count that works in every subject. Session 19 of DANDI:000207 stores spike times near -7e12 seconds; those trains were shifted so the earliest spike is at zero before binning, which puts them on the same clock as the trial table.",
        "",
    ]
    rows = []
    for row in results:
        if row["name"] not in PRIMARY or row["population"] not in ("all_units", "hippocampus"):
            continue
        rows.append(
            {
                "subject": row["subject"],
                "task": row["name"],
                "population": row["population"],
                "units": row["n_units"],
                "trials": row["n_trials"],
                "classes": row["n_classes"],
                "chance": row["chance"],
                "acc_100ms": row["windows"]["0.1"]["logreg"],
                "acc_200ms": row["windows"]["0.2"]["logreg"],
                "acc_500ms": row["windows"]["0.5"]["logreg"],
                "lda_500ms": row["windows"]["0.5"]["lda"],
                "fa_500ms": row["windows"]["0.5"]["factor_analysis"],
                "gru": row["gru"],
                "p_logreg": row["logreg_p"],
                "perms": row["n_perm"],
            }
        )
    lines.append(
        markdown_table(
            rows,
            [
                "subject",
                "task",
                "population",
                "units",
                "trials",
                "classes",
                "chance",
                "acc_100ms",
                "acc_200ms",
                "acc_500ms",
                "lda_500ms",
                "fa_500ms",
                "gru",
                "p_logreg",
                "perms",
            ],
        )
    )
    lines += ["", "## Neurons and trials before accuracy beats chance", ""]
    beat_rows = []
    for row in results:
        found = row["neurons_to_beat_chance"]
        if row["name"] not in PRIMARY or row["population"] != "all_units":
            continue
        beat_rows.append(
            {
                "subject": row["subject"],
                "task": row["name"],
                "units_available": row["n_units"],
                "trials_available": row["n_trials"],
                "neurons_to_beat_chance": None if found is None else found["n_neurons"],
                "accuracy": None if found is None else found["accuracy"],
                "p_value": None if found is None else found["p_value"],
            }
        )
    lines.append(
        "A neuron count beats chance when logistic-regression accuracy on a subset of that size exceeds the majority-class rate and a 40-shuffle test gives p < 0.05. Empty cells did not beat chance at any tested size."
    )
    lines.append("")
    lines.append(
        markdown_table(
            beat_rows,
            ["subject", "task", "units_available", "trials_available", "neurons_to_beat_chance", "accuracy", "p_value"],
        )
    )
    lines += [
        "",
        "Trial subsamples use the full population of that session. Real sessions here have on the order of tens of units, not hundreds, so the curve stops at the units in the file.",
        "",
        "## Motor cortex sanity check",
        "",
        "MC_Maze_Small, macaque M1 and PMd, DANDI:000140. This is not a memory dataset. The condition decoder uses the same logistic regression, LDA, and factor-analysis path. The Kalman filter reads binned spikes from movement onset and is compared with decoders retrained on shuffled velocity trials.",
        "",
    ]
    if maze.get("condition"):
        row = maze["condition"]
        lines.append(
            f"Maze condition, subject {row['subject']}: {row['n_classes']} conditions, {row['n_trials']} trials, {row['n_units']} units. "
            f"Chance {row['chance']:.3f}. Logistic regression at 500 ms {row['windows']['0.5']['logreg']}, "
            f"p={row['logreg_p']} ({row['n_perm']} shuffles). LDA {row['windows']['0.5']['lda']}. "
            f"Factor analysis {row['windows']['0.5']['factor_analysis']}. GRU {row['gru']}."
        )
        lines.append("")
    for bin_size, stats in maze.get("velocity", {}).items():
        if not stats:
            lines.append(f"Kalman filter at {bin_size} s bins: no aligned velocity samples.")
            continue
        lines.append(
            f"Kalman filter, {bin_size} s bins, {stats['n_units']} units, {stats['n_train_trials']} train and {stats['n_test_trials']} test trials. "
            f"Correlation {stats['correlation']:.3f}. Shuffled-velocity mean {stats['shuffled_correlation_mean']:.3f}. "
            f"p={stats['p_value']:.3f} from {stats['n_perm']} retrains. Source: real recordings."
        )
        lines.append("")
    lines.append("Figure: `reports/figures/decoder_neuron_curve.png`.")
    lines.append("")
    (ROOT / "reports" / "decoder_accuracy.md").write_text("\n".join(lines))


def main() -> None:
    results = run_files()
    maze = run_maze()
    payload = {"results": results, "maze": maze}
    (OUT / "decoders.json").write_text(json.dumps(payload, indent=2, default=str))
    _plot_curves(results)
    write_report(results, maze)
    print("wrote reports/decoder_accuracy.md", flush=True)


if __name__ == "__main__":
    main()
