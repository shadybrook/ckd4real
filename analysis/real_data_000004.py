"""Phase 1 on real data: DANDI 000004 (Faraut et al. 2018, Sci Data 5:180010).

Human medial temporal lobe single units (hippocampus and amygdala, Behnke-Fried
microwires) during a new/old recognition task: 100 images from 5 categories are learned,
then 100 images (50 old, 50 new) are judged.

1. Per-session decoding of image category (5-way) and of old versus new (recognition
   phase), with 5-fold cross-validation and permutation tests.
2. Pseudo-population decoding: accuracy as a function of the number of neurons and of
   training trials, pooling units across sessions.
3. Spatial structure: is tuning more similar for units on the same microwire or the same
   bundle than for units on different bundles? This is the real-data check of the
   simulation's key assumption, that memory patterns are smooth at electrode scale.

This is REAL DATA. Download first (about 6 GB):

    python real_data_000004.py --download ~/data/000004
    python real_data_000004.py ~/data/000004
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import urllib.request
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

RESULTS = Path(__file__).resolve().parent.parent / "results"
WINDOW = (0.2, 1.0)  # seconds after stimulus onset, category analyses
MEMORY_WINDOW = (0.2, 1.7)  # old/new analyses, as in Faraut et al. 2018
BASELINE = (-0.5, 0.0)
REGIONS = ("Hippocampus", "Amygdala")
API = "https://api.dandiarchive.org/api"


def download(dest: str):
    os.makedirs(dest, exist_ok=True)
    with urllib.request.urlopen(f"{API}/dandisets/000004/versions/draft/assets/?page_size=200") as r:
        assets = json.load(r)["results"]
    for a in assets:
        out = Path(dest) / a["path"].replace("/", "__")
        if out.exists() and out.stat().st_size == a["size"]:
            continue
        print("downloading", out.name, flush=True)
        urllib.request.urlretrieve(f"{API}/assets/{a['asset_id']}/download/", out)


def load_session(path: str) -> dict:
    from pynwb import NWBHDF5IO

    with NWBHDF5IO(path, "r", load_namespaces=True) as io:
        nwb = io.read()
        trials = nwb.trials.to_dataframe()
        units = nwb.units
        spikes = [np.asarray(units["spike_times"][i]) for i in range(len(units))]
        elec = [units["electrodes"][i].iloc[0] for i in range(len(units))]
    onsets = trials["stim_on_time"].to_numpy()

    def rate(win):
        return np.array([np.searchsorted(s, onsets + win[1]) - np.searchsorted(s, onsets + win[0])
                         for s in spikes], dtype=float).T / (win[1] - win[0])  # trials x units

    counts = rate(WINDOW) * (WINDOW[1] - WINDOW[0])
    base = np.array([np.searchsorted(s, onsets + BASELINE[1]) - np.searchsorted(s, onsets + BASELINE[0])
                     for s in spikes], dtype=float).T
    location = np.array([e["location"] for e in elec])
    channel = np.array([int(e["origChannel"]) for e in elec])
    old = trials["new_old_labels_recog"].to_numpy()
    recog = trials["stim_phase"].to_numpy() == "recog"
    # Confidence 1-3 (codes 31-33) means "new", 4-6 (34-36) means "old".
    correct = recog & ((trials["response_value"].to_numpy() >= 34) == (old == "1"))
    n_old = (correct & (old == "1")).sum()
    n_new = (correct & (old == "0")).sum()
    return {
        "name": Path(path).name.split("__")[-1].replace("_ecephys+image.nwb", ""),
        "rate": counts / (WINDOW[1] - WINDOW[0]),
        "rate_mem": rate(MEMORY_WINDOW),
        "correct": correct,
        # Faraut et al. 2018 session criteria, approximated with accuracy instead of AUC.
        "memory_ok": bool(correct.sum() >= 0.6 * recog.sum() and min(n_old, n_new) >= 10),
        "base": base / (BASELINE[1] - BASELINE[0]),
        "category": trials["stimCategory"].to_numpy().astype(int),
        "phase": trials["stim_phase"].to_numpy(),
        "old": trials["new_old_labels_recog"].to_numpy(),
        "location": location,
        "region": np.array([next((r for r in REGIONS if r in l), "other") for l in location]),
        "channel": channel,
        "bundle": (channel - 1) // 8,
    }


def _clf():
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis

    return LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")


def cv_accuracy(X, y, rng, folds=5):
    from sklearn.model_selection import StratifiedKFold

    skf = StratifiedKFold(folds, shuffle=True, random_state=int(rng.integers(1 << 31)))
    correct = 0
    for tr, te in skf.split(X, y):
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
        m = _clf().fit((X[tr] - mu) / sd, y[tr])
        correct += (m.predict((X[te] - mu) / sd) == y[te]).sum()
    return correct / len(y)


def session_decoding(args):
    path, n_perm, seed = args
    s = load_session(path)
    rng = np.random.default_rng(seed)
    rows = []
    c = s["correct"]
    tasks = {"category": (s["rate"], np.ones(len(s["category"]), bool), s["category"], 0.2)}
    if s["memory_ok"]:
        tasks["old/new"] = (s["rate_mem"], c, (s["old"][c] == "1").astype(int), 0.5)
    for region in REGIONS:
        cols = s["region"] == region
        if cols.sum() < 5:
            continue
        for task, (rate, mask, y, chance) in tasks.items():
            X = rate[mask][:, cols]
            keep = X.std(0) > 0
            X = X[:, keep]
            if X.shape[1] < 3:
                continue
            acc = cv_accuracy(X, y, rng)
            null = np.array([cv_accuracy(X, rng.permutation(y), rng) for _ in range(n_perm)])
            rows.append({"session": s["name"], "region": region, "task": task,
                         "n_units": int(X.shape[1]), "acc": float(acc), "chance": chance,
                         "p": float((1 + (null >= acc).sum()) / (1 + n_perm))})
    return rows


def pseudo_population(sessions, region, task, sizes, repeats, rng, train_per_class=None):
    """Pool units across sessions by building pseudo-trials of matched label.

    For each unit, trials of each class are shuffled and the j-th trial of class c across
    units forms pseudo-trial (c, j). Train and test pseudo-trials never share trials.
    """
    blocks = []
    for s in sessions:
        cols = s["region"] == region
        if not cols.any():
            continue
        if task == "category":
            y, X = s["category"], s["rate"][:, cols]
        elif s["memory_ok"]:
            c = s["correct"]
            y, X = (s["old"][c] == "1").astype(int), s["rate_mem"][c][:, cols]
        else:
            continue
        blocks.append((X, y))
    classes = np.unique(blocks[0][1])
    # Category: seven sessions ran a shorter variant (27-28 images per category); dropping
    # them keeps 39 pseudo-trials per class. Old/new: correct trials only, at least 20 per class.
    min_per = 35 if task == "category" else 20
    blocks = [(X, y) for X, y in blocks if min((y == c).sum() for c in classes) >= min_per] or blocks
    n_per = min(min((y == c).sum() for c in classes) for _, y in blocks)
    # units x classes x n_per tensor of responses, trial order shuffled per unit and class
    tensor = []
    for X, y in blocks:
        for u in range(X.shape[1]):
            if X[:, u].std() == 0:
                continue
            tensor.append([rng.permutation(X[y == c, u])[:n_per] for c in classes])
    tensor = np.array(tensor)  # units x classes x n_per
    n_units = tensor.shape[0]
    out = {}
    n_test = max(2, n_per // 4)
    for size in sizes:
        if size > n_units:
            continue
        accs = []
        for _ in range(repeats):
            idx = rng.choice(n_units, size, replace=False)
            T = tensor[idx][:, :, rng.permutation(n_per)]
            test = T[:, :, :n_test]
            train = T[:, :, n_test:n_test + (train_per_class or n_per)]
            Xtr = train.transpose(1, 2, 0).reshape(-1, size)
            ytr = np.repeat(classes, train.shape[2])
            Xte = test.transpose(1, 2, 0).reshape(-1, size)
            yte = np.repeat(classes, n_test)
            mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-6
            m = _clf().fit((Xtr - mu) / sd, ytr)
            accs.append((m.predict((Xte - mu) / sd) == yte).mean())
        out[size] = (float(np.mean(accs)), float(np.std(accs)))
    return out, n_units, n_per


def tuning_pairs(sessions, rng):
    """Cross-validated signal correlation and noise correlation for unit pairs by distance class."""
    rows = []
    for s in sessions:
        rate, cat = s["rate"], s["category"]
        n_units = rate.shape[1]
        cats = np.unique(cat)
        idx = [np.where(cat == c)[0] for c in cats]
        halves = [(rng.permutation(i)[: len(i) // 2]) for i in idx]
        other = [np.setdiff1d(i, h) for i, h in zip(idx, halves)]
        t1 = np.array([rate[h].mean(0) for h in halves])  # categories x units
        t2 = np.array([rate[o].mean(0) for o in other])
        resid = rate - np.array([rate[cat == c].mean(0) for c in cats])[np.searchsorted(cats, cat)]
        from scipy.stats import f_oneway

        sel = np.array([f_oneway(*[rate[i, u] for i in idx]).pvalue < 0.05
                        if rate[:, u].std() > 0 else False for u in range(n_units)])
        for a in range(n_units):
            for b in range(a + 1, n_units):
                if rate[:, a].std() == 0 or rate[:, b].std() == 0:
                    continue
                same_region = s["region"][a] == s["region"][b]
                if s["channel"][a] == s["channel"][b]:
                    kind = "same wire"
                elif s["location"][a] == s["location"][b] and s["bundle"][a] == s["bundle"][b]:
                    kind = "same bundle, other wire"
                elif same_region:
                    kind = "same region, other bundle"
                else:
                    kind = "different region"

                def c(x, y):
                    return np.corrcoef(x, y)[0, 1] if x.std() > 0 and y.std() > 0 else np.nan

                sig = np.nanmean([c(t1[:, a], t2[:, b]), c(t2[:, a], t1[:, b])])
                rows.append({"kind": kind, "signal": sig, "noise": c(resid[:, a], resid[:, b]),
                             "both_selective": bool(sel[a] and sel[b]),
                             "region": s["region"][a] if same_region else "mixed"})
    return rows


def single_unit_selectivity(sessions):
    """Visually selective (category ANOVA) and memory selective (old vs new t-test) fractions."""
    from scipy.stats import f_oneway, ttest_ind

    published = {"Hippocampus": ("17%", "11%"), "Amygdala": ("20%", "8%")}
    lines = ["## 0. Single-unit selectivity (sanity check against the dataset paper)", "",
             "| region | visually selective (category ANOVA p < 0.05, recognition trials) | "
             "memory selective (old vs new t-test p < 0.05, correct trials) | published VS / MS |",
             "|---|---|---|---|"]
    for region in REGIONS:
        vs = vs_n = ms = ms_n = 0
        for s in sessions:
            r = s["phase"] == "recog"
            cats = np.unique(s["category"][r])
            for u in np.where(s["region"] == region)[0]:
                x = s["rate_mem"][r, u]
                if x.std() > 0:
                    vs_n += 1
                    vs += f_oneway(*[x[s["category"][r] == c] for c in cats]).pvalue < 0.05
                if s["memory_ok"]:
                    c = s["correct"]
                    xm, old = s["rate_mem"][c, u], s["old"][c] == "1"
                    if xm.std() > 0:
                        ms_n += 1
                        ms += ttest_ind(xm[old], xm[~old]).pvalue < 0.05
        lines.append(f"| {region} | {vs}/{vs_n} ({vs / vs_n:.1%}) | {ms}/{ms_n} ({ms / ms_n:.1%}) | "
                     f"{published[region][0]} / {published[region][1]} |")
    lines += ["", "5% of units pass either test by chance. The paper used a bootstrap test for "
              "memory selectivity and an AUC-based session filter, so fractions differ slightly."]
    return lines


def simulation_reference():
    """Same signal-correlation measure in the simulation's smooth patterns (ls 0.3, 64 electrodes)."""
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sim"))
    from hippowrite import World, smooth_pattern

    w, rng = World(), np.random.default_rng(0)
    P = np.array([smooth_pattern(w, rng, 0.3) for _ in range(400)])  # patterns x neurons
    d = np.linalg.norm(w.pos[:, None] - w.pos[None], axis=2)
    C = np.corrcoef(P.T)
    iu = np.triu_indices(w.n, 1)
    dd, cc = d[iu], C[iu]
    return {"same electrode (d < 0.05)": float(np.nanmean(cc[dd < 0.05])),
            "neighbouring electrodes (0.1 < d < 0.2)": float(np.nanmean(cc[(dd > 0.1) & (dd < 0.2)])),
            "far apart (d > 0.5)": float(np.nanmean(cc[dd > 0.5]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="?", default=os.path.expanduser("~/data/000004"))
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--perm", type=int, default=100)
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--max-sessions", type=int, default=None)
    args = ap.parse_args()
    if args.download:
        download(args.data)
    paths = sorted(glob.glob(os.path.join(args.data, "*.nwb")))[: args.max_sessions]
    RESULTS.mkdir(exist_ok=True)
    rng = np.random.default_rng(2026)
    lines = ["# Real data: DANDI 000004 (human MTL single units, new/old recognition)", "",
             "REAL DATA. Faraut et al. 2018, Sci Data 5:180010. Category analyses use firing "
             f"rates {int(WINDOW[0] * 1000)}-{int(WINDOW[1] * 1000)} ms after image onset, all "
             f"200 trials. Old/new analyses follow the dataset paper: "
             f"{int(MEMORY_WINDOW[0] * 1000)}-{int(MEMORY_WINDOW[1] * 1000)} ms, correctly "
             "answered recognition trials only, sessions with at least 60% correct and 10 "
             "correct trials per class. Decoder: shrinkage LDA on z-scored rates.", ""]

    with ProcessPoolExecutor(args.jobs) as pool:
        sessions = list(pool.map(load_session, paths))
        per = [r for rows in pool.map(session_decoding,
                                      [(p, args.perm, i) for i, p in enumerate(paths)]) for r in rows]

    n_units = {r: int(sum((s["region"] == r).sum() for s in sessions)) for r in REGIONS}
    lines += [f"{len(sessions)} sessions; {n_units['Hippocampus']} hippocampal and "
              f"{n_units['Amygdala']} amygdala units.", ""]
    lines += single_unit_selectivity(sessions)
    lines += ["",
              "## 1. Per-session decoding (sessions with at least 5 units in the region)", "",
              "| region | task | sessions | median units | mean accuracy | chance | "
              f"sessions above chance (permutation p < 0.05, {args.perm} shuffles) |",
              "|---|---|---|---|---|---|---|"]
    for region in REGIONS:
        for task in ("category", "old/new"):
            rs = [r for r in per if r["region"] == region and r["task"] == task]
            if not rs:
                continue
            sig = sum(r["p"] < 0.05 for r in rs)
            lines.append(f"| {region} | {task} | {len(rs)} | {int(np.median([r['n_units'] for r in rs]))} | "
                         f"{np.mean([r['acc'] for r in rs]):.3f} | {rs[0]['chance']} | "
                         f"{sig} ({sig / len(rs):.0%}; 5% expected by chance) |")

    sizes = (1, 2, 5, 10, 20, 50, 100, 200, 400, 800)
    curves = {}
    lines += ["", "## 2. Pseudo-population: accuracy versus number of neurons", "",
              f"Units pooled across sessions; mean ± SD over {args.repeats} random unit draws. "
              "Shuffled-label rows give the empirical chance level.", ""]
    for task in ("category", "old/new"):
        hdr = None
        for region in REGIONS:
            cur, n_avail, n_per = pseudo_population(sessions, region, task, sizes, args.repeats, rng)
            curves[f"{region} {task}"] = cur
            if hdr is None:
                hdr = [s for s in sizes if s in cur]
                lines += [f"**{task}** ({n_per} pseudo-trials per class)", "",
                          "| region | " + " | ".join(f"{s} units" for s in hdr) + " |",
                          "|---|" + "---|" * len(hdr)]
            lines.append(f"| {region} | " + " | ".join(
                f"{cur[s][0]:.2f} ± {cur[s][1]:.2f}" if s in cur else "" for s in hdr) + " |")
        shuffled = []
        for s in sessions:
            s2 = dict(s)
            s2["category"] = rng.permutation(s["category"])
            r = s["phase"] == "recog"
            o = s["old"].copy()
            o[r] = rng.permutation(o[r])
            s2["old"] = o
            shuffled.append(s2)
        cur, *_ = pseudo_population(shuffled, "Hippocampus", task, sizes, args.repeats, rng)
        curves[f"shuffled {task}"] = cur
        lines.append("| Hippocampus, shuffled labels | " + " | ".join(
            f"{cur[s][0]:.2f} ± {cur[s][1]:.2f}" if s in cur else "" for s in hdr) + " |")
        lines.append("")

    lines += ["## 3. Pseudo-population: accuracy versus training trials (all hippocampal units)", "",
              "| task | " + " | ".join(f"{t} train trials/class" for t in (2, 5, 10, 20, 30)) + " |",
              "|---|---|---|---|---|---|"]
    for task in ("category", "old/new"):
        cells = []
        for t in (2, 5, 10, 20, 30):
            cur, n_avail, _ = pseudo_population(sessions, "Hippocampus", task, (10 ** 6,), 1, rng)
            cur, *_ = pseudo_population(sessions, "Hippocampus", task, (n_avail,), args.repeats, rng,
                                        train_per_class=t)
            cells.append(f"{cur[n_avail][0]:.2f}")
        lines.append(f"| {task} | " + " | ".join(cells) + " |")

    pairs = tuning_pairs(sessions, rng)
    from scipy.stats import mannwhitneyu

    kinds = ["same wire", "same bundle, other wire", "same region, other bundle", "different region"]
    lines += ["", "## 4. Is tuning spatially smooth at electrode scale?", "",
              "Signal correlation is the cross-validated correlation of two units' category "
              "tuning (5 categories, computed on independent halves of the trials). Noise "
              "correlation is the trial-by-trial correlation after removing category means.", "",
              "| pair type | pairs | signal corr, all | signal corr, both category-selective (pairs) | noise corr |",
              "|---|---|---|---|---|"]
    ref = [p["signal"] for p in pairs if p["kind"] == "same region, other bundle" and np.isfinite(p["signal"])]
    for k in kinds:
        ps = [p for p in pairs if p["kind"] == k]
        sig = np.array([p["signal"] for p in ps if np.isfinite(p["signal"])])
        sel = np.array([p["signal"] for p in ps if p["both_selective"] and np.isfinite(p["signal"])])
        noise = np.array([p["noise"] for p in ps if np.isfinite(p["noise"])])
        pval = mannwhitneyu(sig, ref).pvalue if k != "same region, other bundle" and len(sig) else float("nan")
        lines.append(f"| {k} | {len(ps)} | {sig.mean():.3f} ± {sig.std() / np.sqrt(len(sig)):.3f}"
                     + (f" (vs other bundle p = {pval:.2g})" if np.isfinite(pval) else "")
                     + f" | {sel.mean():.3f} ({len(sel)}) | {noise.mean():.3f} |")
    simref = simulation_reference()
    lines += ["", "Same measure (correlation across 400 stored patterns) in the simulation's "
              "smooth patterns, ls 0.3:", ""]
    lines += [f"- {k}: {v:.2f}" for k, v in simref.items()]

    (RESULTS / "real_000004.md").write_text("\n".join(lines) + "\n")
    (RESULTS / "real_000004.json").write_text(json.dumps(
        {"per_session": per, "curves": {k: {str(s): v for s, v in c.items()} for k, c in curves.items()},
         "simulation_reference": simref}, indent=1))
    print("\n".join(lines))
    plot(curves, pairs)


def plot(curves, pairs):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axs = plt.subplots(1, 3, figsize=(15, 4.3))
    for ax, task, chance in ((axs[0], "category", 0.2), (axs[1], "old/new", 0.5)):
        for key, color in ((f"Hippocampus {task}", "#3b6ea5"), (f"Amygdala {task}", "#c0504d"),
                           (f"shuffled {task}", "#999999")):
            c = curves[key]
            xs = sorted(c)
            ax.errorbar(xs, [c[x][0] for x in xs], yerr=[c[x][1] for x in xs], marker="o",
                        color=color, label=key.replace(f" {task}", ""), capsize=2)
        ax.axhline(chance, ls="--", color="k", lw=0.8)
        ax.set_xscale("log")
        ax.set_xlabel("neurons in pseudo-population")
        ax.set_ylabel("decoding accuracy")
        ax.set_title(f"{task} (chance {chance})")
        ax.legend(fontsize=8)
    kinds = ["same wire", "same bundle, other wire", "same region, other bundle", "different region"]
    vals = [[p["signal"] for p in pairs if p["kind"] == k and np.isfinite(p["signal"])] for k in kinds]
    axs[2].bar(range(4), [np.mean(v) for v in vals],
               yerr=[np.std(v) / np.sqrt(len(v)) for v in vals], color="#6b8e23")
    axs[2].set_xticks(range(4), [k.replace(", ", ",\n") for k in kinds], fontsize=8)
    axs[2].set_ylabel("tuning (signal) correlation")
    axs[2].set_title("Tuning similarity by recording distance")
    fig.suptitle("REAL DATA: DANDI 000004, human hippocampus and amygdala single units")
    fig.tight_layout()
    fig.savefig(RESULTS / "real_000004.png", dpi=130)


if __name__ == "__main__":
    main()
