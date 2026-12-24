"""Summary figure from the JSON files written by run_v2.py. SIMULATION results only."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RESULTS = Path(__file__).resolve().parent.parent / "results"


def load(name):
    return json.loads((RESULTS / f"{name}.json").read_text())["settings"]


def bars(ax, rows, title, short):
    labels = [short(r["label"]) for r in rows]
    new = [r["result"]["new"] for r in rows]
    se = [r["result"]["new_se"] for r in rows]
    old = [r["result"]["old"] for r in rows]
    x = np.arange(len(rows))
    ax.bar(x - 0.2, new, 0.4, yerr=se, label="new memory recalled", color="#3b6ea5")
    ax.bar(x + 0.2, old, 0.4, label="old memories kept", color="#b5b5b5")
    ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title(title, fontsize=10)


def main():
    fig, axs = plt.subplots(2, 2, figsize=(13, 9))

    bars(axs[0, 0], load("repro"), "Plan's closed loop: realism knobs",
         lambda s: s.replace(" (ideal loop)", "").replace(" cycles", ""))
    handles, labels = axs[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", fontsize=9, ncol=2)

    art = load("artifact")
    for a, color in ((1.0, "#c0504d"), (2.0, "#8b1a1a")):
        rows = [r for r in art if r["loop"]["artifact"] == a]
        c = [r["loop"]["artifact_cancel"] * 100 for r in rows]
        axs[0, 1].errorbar(c, [r["result"]["new"] for r in rows],
                           yerr=[r["result"]["new_se"] for r in rows],
                           marker="o", color=color, label=f"artifact {a}")
    axs[0, 1].set_xlabel("% of stimulation artifact cancelled")
    axs[0, 1].set_ylabel("new memory recalled")
    axs[0, 1].set_ylim(0, 1.05)
    axs[0, 1].set_title("Artifact cancellation needed", fontsize=10)
    axs[0, 1].legend(fontsize=8)

    def short_rule(s):
        return (s.replace(", observed gate", ", obs gate").replace(", oracle gate", ", oracle gate")
                .replace(" [realistic]", "").replace("plan: ", "plan: "))

    bars(axs[1, 0], load("rules"), "Plasticity rules, ideal loop", short_rule)
    bars(axs[1, 1], load("rules_realistic"), "Plasticity rules, realistic loop", short_rule)

    fig.suptitle("Hippocampal write test (SIMULATION, toy attractor network, 100 trials/setting)")
    fig.tight_layout()
    fig.savefig(RESULTS / "summary.png", dpi=130)
    print(RESULTS / "summary.png")


if __name__ == "__main__":
    main()
