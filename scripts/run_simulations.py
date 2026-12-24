"""Profile the spiking model, fit it, and run the spiking write comparison."""

from __future__ import annotations

import json
import resource
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hbc.data.nwb_load import hippocampal_mask, load_session
from hbc.fit.stats import distance, window_stats
from hbc.limits import source_banner
from hbc.reporting import markdown_table
from hbc.sim.network import CA3Sim
from hbc.write.spiking import run_spiking_writes

OUT = ROOT / "outputs"
FIG = ROOT / "reports" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)


def recall_margin(sim: CA3Sim) -> dict:
    margins = []
    details = []
    for index, pattern in enumerate(sim.patterns):
        score = sim.recall(pattern, cue_fraction=0.5, cue_nA=0.8)
        own = score.overlaps[f"pattern_{index}"]
        other = max(value for key, value in score.overlaps.items() if key != f"pattern_{index}")
        rates = score.rates_hz[: sim.n_exc]
        mask = np.ones(sim.n_exc, dtype=bool)
        mask[pattern] = False
        details.append(
            {
                "pattern": index,
                "overlap": own,
                "best_other": other,
                "pattern_rate_hz": float(rates[pattern].mean()),
                "other_rate_hz": float(rates[mask].mean()) if mask.any() else 0.0,
            }
        )
        margins.append(own - other)
    return {"margin_mean": float(np.mean(margins)), "patterns": details, "source": "simulation"}


def profile_scale(n: int, **kwargs) -> dict:
    started = time.perf_counter()
    sim = CA3Sim(n=n, seed=0, bg_rate_hz=20, **kwargs)
    sim.store_patterns(3, seed=0)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    summary = {
        "n_neurons": n,
        "n_synapses": sim.n_synapses,
        "w_pot_nA": sim.w_pot_nA,
        "rss_mb_after_build": rss,
        "build_sec": time.perf_counter() - started,
        "source": "simulation",
    }
    if kwargs.get("recall", True):
        summary["recall"] = recall_margin(sim)
    summary["profile"] = sim.profile_run(200)
    return summary


def real_reference() -> dict:
    path = ROOT / "data" / "dandi" / "000004" / "sub-P15HMH_ses-20070901_obj-bdd49u_ecephys+image.nwb"
    session = load_session(path)
    hipp = np.flatnonzero(hippocampal_mask(session.regions))
    recog = session.trials["stim_phase"].astype(str).str.lower().str.contains("recog")
    onsets = session.trials.loc[recog, "stim_on_time"].to_numpy(dtype=float)
    spikes = [session.spike_times[int(index)] for index in hipp]
    stats = window_stats(spikes, onsets, window=0.5)
    stats["source"] = "real_recording"
    stats["session"] = session.session_id
    stats["subject"] = session.subject
    return stats


def fit_grid(real: dict) -> dict:
    rows = []
    best = None
    for depol in (18.0, 28.0, 35.0):
        for bg in (10.0, 40.0, 120.0):
            for inhib in (0.5, 1.0, 2.0):
                sim = CA3Sim(
                    n=400,
                    seed=0,
                    p_ee=0.4,
                    p_ei=0.4,
                    p_ie=0.4,
                    p_ii=0.4,
                    depol_mV=depol,
                    inhib_scale=inhib,
                    bg_rate_hz=bg,
                    pattern_frac=0.15,
                )
                sim.store_patterns(2, seed=0)
                sim.reset()
                sim.run_ms(400)
                times, neurons = sim.spikes_in(0, 400)
                lists = [times[neurons == unit] / 1000.0 for unit in range(sim.n_exc)]
                # One count per 100 ms chunk stands in for a trial, so the same
                # sparsity and correlation definitions can be applied.
                chunks = np.arange(0, 0.4, 0.1)
                model = window_stats(lists, chunks, window=0.1)
                model["source"] = "simulation"
                # Recall selectivity at this point, on a fresh network state.
                margin = recall_margin(sim)["margin_mean"]
                row = {
                    "depol_mV": depol,
                    "bg_rate_hz": bg,
                    "inhib_scale": inhib,
                    "distance": distance(model, real),
                    "median_rate_hz": model["median_rate_hz"],
                    "mean_isi_cv": model["mean_isi_cv"],
                    "mean_pairwise_corr": model["mean_pairwise_corr"],
                    "mean_sparsity": model["mean_sparsity"],
                    "recall_margin": margin,
                    "source": "simulation",
                }
                rows.append(row)
                if best is None or row["distance"] < best["distance"]:
                    best = row
                print("fit", row["depol_mV"], row["bg_rate_hz"], row["inhib_scale"], f"d={row['distance']:.3f}", flush=True)
    return {"rows": rows, "best": best, "real": real}


def smoke_100k() -> dict:
    code = r"""
import json, resource, time
from hbc.sim.network import CA3Sim
n_exc, n_inh = 80000, 20000
p_ee = 6_000_000 / (n_exc * n_exc)
p_ei = 1_500_000 / (n_exc * n_inh)
p_ie = 1_500_000 / (n_inh * n_exc)
p_ii = 400_000 / (n_inh * n_inh)
started = time.perf_counter()
sim = CA3Sim(
    n=100000, seed=0, p_ee=p_ee, p_ei=p_ei, p_ie=p_ie, p_ii=p_ii,
    record_spikes=False, use_background=False, bg_rate_hz=0, pattern_frac=0.05,
)
sim.net.store("base")
profile = sim.profile_run(50)
profile["build_sec"] = time.perf_counter() - started
profile["rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
profile["status"] = "completed"
print(json.dumps(profile))
"""
    try:
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(ROOT),
            env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": "src"},
            capture_output=True,
            text=True,
            timeout=240,
        )
    except subprocess.TimeoutExpired as exc:
        return {"status": "timeout", "source": "simulation", "stdout": (exc.stdout or "")[-500:], "stderr": (exc.stderr or "")[-500:]}
    if completed.returncode != 0:
        return {
            "status": "failed",
            "returncode": completed.returncode,
            "stderr": completed.stderr[-1500:],
            "source": "simulation",
        }
    line = completed.stdout.strip().splitlines()[-1]
    return json.loads(line)


def virtual_curve(real_curve_chance: float = 0.5) -> dict:
    """Decoder accuracy on virtual electrodes while subsampling recorded neurons."""
    from hbc.data.binning import trial_counts
    from hbc.decode.models import cv_accuracy
    from hbc.sim.virtual import build_recording, counts_from_spikes

    sim = CA3Sim(n=1000, seed=5, p_ee=0.1, depol_mV=28, bg_rate_hz=20, pattern_frac=0.15)
    sim.store_patterns(3, seed=5)
    recording = build_recording(sim.n, seed=6)
    rng = np.random.default_rng(7)
    per_pattern = []
    labels = []
    for index, pattern in enumerate(sim.patterns):
        for _ in range(24):
            sim.recall(pattern, cue_fraction=0.5, cue_nA=0.8)
            t0, t1 = sim.last_window_ms
            times, neurons = sim.spikes_in(t0, t1)
            counts = counts_from_spikes(
                times,
                neurons,
                recording["neighbors"],
                len(recording["electrodes"]),
                t0,
                t1,
                t1 - t0,
                rng,
                recording["miss_probability"],
                recording["count_noise_std"],
            )
            per_pattern.append(counts.sum(axis=0))
            labels.append(str(index))
    samples = np.vstack(per_pattern)
    labels = np.asarray(labels)
    # Treat electrodes that saw any spike as the recorded set, then subsample.
    active = np.flatnonzero(samples.sum(axis=0) > 0)
    if len(active) < 2:
        active = np.arange(samples.shape[1])
    sizes = [size for size in (2, 5, 10, 20, 40, len(active)) if size <= len(active)]
    curve = []
    for size in sizes:
        scores = []
        for _ in range(6):
            columns = rng.choice(active, size=size, replace=False)
            score = cv_accuracy(samples[:, columns], labels, "logreg", seed=0)
            if score is not None:
                scores.append(score)
        if scores:
            curve.append({"n_neurons": int(size), "mean_accuracy": float(np.mean(scores)), "chance": 1 / 3})
    return {"curve": curve, "coverage": recording["summary"], "chance_note": real_curve_chance, "source": "simulation"}


def main() -> None:
    print("scales", flush=True)
    scales = [
        profile_scale(1000, p_ee=0.1, p_ei=0.1, p_ie=0.1, p_ii=0.1, depol_mV=28, pattern_frac=0.15),
        profile_scale(
            10000,
            p_ee=1000 / 8000,
            p_ei=200 / 2000,
            p_ie=400 / 8000,
            p_ii=100 / 2000,
            depol_mV=28,
            pattern_frac=0.1,
        ),
    ]
    (OUT / "scales.json").write_text(json.dumps(scales, indent=2, default=str))
    print("100k", flush=True)
    smoke = smoke_100k()
    (OUT / "scale_100k.json").write_text(json.dumps(smoke, indent=2))
    print("fit", flush=True)
    real = real_reference()
    fitted = fit_grid(real)
    (OUT / "fit.json").write_text(json.dumps(fitted, indent=2, default=str))
    print("writes 1000", flush=True)
    writes = run_spiking_writes(n=1000, seed=2, repeats=2)
    (OUT / "spiking_writes_1k.json").write_text(json.dumps(writes, indent=2, default=str))
    print("virtual curve", flush=True)
    virtual = virtual_curve()
    (OUT / "virtual_curve.json").write_text(json.dumps(virtual, indent=2, default=str))
    _plot(virtual)
    _reports(scales, smoke, fitted, writes, virtual)
    print("sim reports written", flush=True)


def _plot(virtual: dict) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4))
    curve = virtual["curve"]
    if curve:
        ax.plot([row["n_neurons"] for row in curve], [row["mean_accuracy"] for row in curve], marker="o")
        ax.axhline(curve[0]["chance"], color="gray", ls="--", label="chance")
    ax.set_xlabel("Virtual electrodes kept")
    ax.set_ylabel("Accuracy")
    ax.set_title("Simulation: pattern identity from virtual electrodes")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "virtual_decoder_curve.png", dpi=120)
    plt.close(fig)


def _reports(scales, smoke, fitted, writes, virtual) -> None:
    sim_lines = [
        "# Spiking simulator",
        "",
        source_banner("simulation"),
        "",
        "The network is a leaky integrate-and-fire CA3 circuit in Brian2. Excitatory cells are 80% of the population. Memories are binary patterns whose existing excitatory synapses are raised together (a clamped Hebbian imprint). Recall is a 0.8 nA model current into half of one pattern for 80 ms, then a free run. Currents are model nanoamperes, not clinical stimulation.",
        "",
        "A 400-neuron weight sweep fixed the potentiated-drive product near 1.5 nA (about 80 pA per spike when a cell has about 19 potentiated inputs). `depol_mV` scales that product. At 1,000 neurons the selective regime used here is `depol_mV` 28 and 10% connection probability.",
        "",
        "## Scale profile",
        "",
        markdown_table(
            [
                {
                    "neurons": row["n_neurons"],
                    "synapses": row["n_synapses"],
                    "build_sec": row["build_sec"],
                    "rss_mb": row["rss_mb_after_build"],
                    "recall_margin": None if "recall" not in row else row["recall"]["margin_mean"],
                    "profile_elapsed_sec": row["profile"]["elapsed_sec"],
                    "profile_spikes": row["profile"]["spike_count"],
                }
                for row in scales
            ],
            ["neurons", "synapses", "build_sec", "rss_mb", "recall_margin", "profile_elapsed_sec", "profile_spikes"],
        ),
        "",
        "Recall margin is target-pattern overlap minus the best other pattern. Positive means the cued pattern won.",
        "",
        "## 100,000-neuron smoke",
        "",
        "This run is a short integration with spike monitors and Poisson background off, and a synapse cap near 10 million rather than 1,000 synapses per neuron. One thousand synapses per neuron at this size is about 100 million synapses, which is not attempted on this 16 GB machine.",
        "",
        "```",
        json.dumps(smoke, indent=2)[:2000],
        "```",
        "",
        "## Three-stage side note",
        "",
        "Dentate and CA1 are not a second copy of the Blue Brain reconstruction. Romani et al., PLOS Biology 2024 (doi:10.1371/journal.pbio.3002861) describe a full rat CA1 of about 456,000 cells. That model was not downloaded or simulated. The paper states that an isolated CA1 does not have substantial background activity without external drive, and discusses theta at 4 to 12 Hz. Those statements are not a fitted firing-rate target for this CA3 attractor.",
        "",
        "The 1,000-neuron run is the CA3 stage used for write tests. A partial cue onto a stored pattern is the dentate-like index, and a virtual-electrode decoder is the readout. They are not separate biophysical DG and CA1 layers.",
        "",
    ]
    (ROOT / "reports" / "simulator.md").write_text("\n".join(sim_lines))

    real = fitted["real"]
    fit_lines = [
        "# Model-to-data fit",
        "",
        source_banner("simulation"),
        "",
        f"Real reference: subject {real['subject']} session {real['session_id'] if 'session_id' in real else real.get('session')}, hippocampal units only, 500 ms after recognition onset. Source: real recordings. Median rate {real['median_rate_hz']:.3f} Hz, mean ISI CV {real['mean_isi_cv']}, pairwise correlation {real['mean_pairwise_corr']}, Treves-Rolls sparsity {real['mean_sparsity']}.",
        "",
        "The grid is a 400-neuron CA3 at three drive levels, three background rates, and three inhibitory scales. Distance is the mean relative error on median rate, ISI CV, pairwise correlation, and sparsity. Recall margin is reported beside the distance because the best statistical match is not assumed to store memories.",
        "",
        markdown_table(
            fitted["rows"],
            ["depol_mV", "bg_rate_hz", "inhib_scale", "distance", "median_rate_hz", "mean_isi_cv", "mean_pairwise_corr", "mean_sparsity", "recall_margin"],
        ),
        "",
        f"Lowest distance: depol {fitted['best']['depol_mV']}, background {fitted['best']['bg_rate_hz']} Hz, inhib scale {fitted['best']['inhib_scale']}, distance {fitted['best']['distance']:.3f}, recall margin {fitted['best']['recall_margin']:.3f}.",
        "",
        "Mismatches to expect: the attractor that recalls runs pattern cells near 100 Hz, while these hippocampal units during recognition fire much more slowly. A quiet background that matches the median rate does not, by itself, keep three patterns selective. The table is the record of that tradeoff.",
        "",
        "## Virtual electrodes versus the real neuron curve",
        "",
        "Pattern identity was decoded from virtual-electrode counts after a cued recall. The curve subsamples electrodes. It is a simulation. The real-data curve is in the decoder report. They should not be read as the same experiment: the simulation has three known patterns and a planted attractor.",
        "",
        markdown_table(virtual["curve"], ["n_neurons", "mean_accuracy", "chance"]),
        "",
        f"Coverage: {json.dumps(virtual['coverage'])}",
        "",
        "Figure: `reports/figures/virtual_decoder_curve.png`.",
        "",
    ]
    (ROOT / "reports" / "model_fit.md").write_text("\n".join(fit_lines))

    closed = json.loads((OUT / "closed_loop.json").read_text())
    write_lines = [
        "# Write-strategy comparison",
        "",
        source_banner("simulation"),
        "",
        "Nothing in this report is evidence that a stimulation pattern would write a memory in a brain.",
        "",
        "## Binary network from the supplied closed-loop listing",
        "",
        "This section is the numpy model in the plan's code listing: 400 binary neurons, six stored smooth patterns, a projection-rule weight matrix, 64 virtual electrodes, and an orthogonal delta-rule write. The delta rule stands in for plasticity. No electrode sets a synaptic weight by itself. Replacing that update with a plasticity rule driven only by stimulation is still open.",
        "",
        "Each condition is 100 trials. `new_recall` is the fraction of trials in which the written pattern is later recalled from a 30% corrupted cue (overlap above 0.9). `old_kept` is the fraction of the six older memories that still recall. `control_recalls_new` writes a different pattern and then asks whether the new pattern appears anyway. A method that does as well on that control as on the real target is not writing. The baseline uses the function's default read noise of 0.1.",
        "",
        markdown_table(
            closed,
            ["label", "new_recall", "new_recall_se", "old_kept", "control_recalls_new", "fidelity"],
        ),
        "",
        "On the baseline, new-pattern recall is well above the control, and the control stays near zero, so this orthogonal write is specific inside the model. Old memories stay intact because the update is projected off their subspace. That protection is part of the rule, not a measurement of biological interference. Read noise, delay, and blanking lower new-pattern recall. A stimulation artifact of 2, added into the recording, drops new-pattern recall to zero in this sweep.",
        "",
        "## Brian2 CA3, model nanoamperes",
        "",
        f"1,000 neurons, {writes['n_synapses']} synapses, connection probability {writes['p_ee']}. "
        f"Direct stimulation reached {writes['n_direct_neurons']} target neurons through {writes['n_direct_electrodes']} stim-capable contacts. "
        f"Direct settle overlap beats the shuffled-target control: {writes['direct_beats_shuffled']}.",
        "",
        "Settle overlap is the match to the target after the model current ends, with no sensory cue. Retrieval is a later partial cue of the original target. Random and shuffled controls use the same current amplitude. Dropout keeps a fraction of the direct contacts. Decoder inversion is a minimum-norm electrode command from a linear map fit on cued virtual recordings. Closed loop pulses electrodes whose residual against the target template is positive.",
        "",
        markdown_table(
            writes["conditions"],
            ["strategy", "settle_overlap_mean", "best_other_mean", "margin_mean", "retrieval_mean", "other_after_mean", "mean_rate_hz", "n_stimulated_mean", "runaway_fraction"],
        ),
        "",
        f"Virtual-array coverage on this run: {json.dumps(writes['coverage'])}.",
        "",
        "Runaway is a mean excitatory rate above 80 Hz in the measurement window. Interference with the other stored pattern is `other_after_mean` after a small Hebbian step from the post-stimulation spikes, compared with a pre-write cue of that pattern "
        f"({writes['baseline_other_overlap']:.3f}).",
        "",
    ]
    (ROOT / "reports" / "write_comparison.md").write_text("\n".join(write_lines))


if __name__ == "__main__":
    main()
