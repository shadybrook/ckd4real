"""Figure for the follow-up experiments (verification, rehearsal, data-matched patterns)."""
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from plot_v2 import RESULTS
from run_next import auc

NEIGHBOUR_CORR = {1.0: 0.91, 0.9: 0.60, 0.7: 0.34, 0.5: 0.16, 0.3: 0.05}


def main():
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))

    rows = json.loads((RESULTS / "verify.json").read_text())["rows"]
    y = [r["success"] for r in rows]
    keys = [("fid_seen", "during write\n(v2 gate)"), ("avg", "probe:\nelectrode avg"),
            ("unit1", "probe:\n1 unit/elec"), ("unit2", "probe:\n2 units/elec"),
            ("unit4", "probe:\n4 units/elec"), ("true", "probe:\nall neurons")]
    axs[0].bar(range(len(keys)), [auc([r[k] for r in rows], y) for k, _ in keys], color="#3b6ea5")
    axs[0].axhline(0.5, ls="--", color="k", lw=0.8)
    axs[0].set_xticks(range(len(keys)), [l for _, l in keys], fontsize=8)
    axs[0].set_ylim(0.4, 1.02)
    axs[0].set_ylabel("AUC for predicting true recall")
    axs[0].set_title("Can the device verify its write?", fontsize=10)

    per = json.loads((RESULTS / "rehearsal.json").read_text())
    for label, v in per.items():
        axs[1].plot(range(1, len(v) + 1), v, marker="o", label=label)
    axs[1].set_xlabel("memory (1 = written first, 10 = written last)")
    axs[1].set_ylabel("recalled after all 10 writes")
    axs[1].set_ylim(0, 1.02)
    axs[1].set_title("Sequential writes: device rehearsal", fontsize=10)
    axs[1].legend(fontsize=7)

    dm = json.loads((RESULTS / "datamatched.json").read_text())["settings"]
    for ne, color in ((64, "#c0504d"), (256, "#3b6ea5")):
        pts = [(NEIGHBOUR_CORR[s["trial"]["smooth_weight"]], s["result"]["new"])
               for s in dm if s["trial"]["n_elec"] == ne]
        xs, ys = zip(*sorted(pts))
        axs[2].plot(xs, ys, marker="o", color=color, label=f"{ne} electrodes")
    cell = (RESULTS / "cellular_resolution.log").read_text()
    pts = [(NEIGHBOUR_CORR[float(w)], float(v)) for w, v in
           re.findall(r"^1024 ([\d.]+) realistic new ([\d.]+)", cell, re.M)]
    xs, ys = zip(*sorted(pts))
    axs[2].plot(xs, ys, marker="s", color="#6b8e23", label="1024 electrodes (cellular)")
    axs[2].axvspan(0.04, 0.30, color="#f2d16b", alpha=0.4, label="real MTL tuning\n(all pairs to selective pairs)")
    axs[2].set_xlabel("tuning correlation of neurons on the same electrode")
    axs[2].set_ylabel("new memory recalled (realistic loop)")
    axs[2].set_ylim(-0.02, 1.05)
    axs[2].set_title("Write success vs how smooth memories are", fontsize=10)
    axs[2].legend(fontsize=7, loc="center right")

    fig.suptitle("Follow-up experiments (SIMULATION; shaded band from REAL DATA, DANDI 000004)")
    fig.tight_layout()
    fig.savefig(RESULTS / "followup.png", dpi=130)
    print(RESULTS / "followup.png")


if __name__ == "__main__":
    main()
