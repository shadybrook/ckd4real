"""The plot for the report: true error against the system's own error limit, every frame of the final Indian flights at the frozen bound.
Usage: python india_plot.py OUT.png [--sites porbandar visakhapatnam]"""
import argparse
import json
from multiprocessing import Pool

import numpy as np

import india                                                                     # first: sets the paths
from india import eg, nav_system

INK, INK2, BLUES = "#191919", "#666666", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def outputs(a):
    name, rows, bound = a
    o = nav_system.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=dict(map_bias_bound_m=bound, status="certified"))
    return name, [np.hypot(q["est_x"] - r["true_x"], q["est_y"] - r["true_y"]) for q, r in zip(o, rows)], [q["pl"] for q in o]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--sites", nargs="+", default=["porbandar", "visakhapatnam"]); a = ap.parse_args()
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, LogNorm
    bound = json.loads((india.OUT / "FREEZE.json").read_text())["map_bound_m"]
    with Pool(4) as p:
        R = p.map(outputs, [(n, r, bound) for s in a.sites for n, _, r in india.flights(s, 100)], chunksize=1)
    bad = lambda n: ("porbandar", n.split("_")[2]) in india.BAD_MAP and n.startswith("POR")
    groups = [("Normal photos", [r for r in R if not bad(r[0])]), ("The bad photo of December 27, not checked beforehand", [r for r in R if bad(r[0])])]
    plt.rcParams.update({"font.family": "Inter", "font.size": 11, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 6.1), sharey=True); L = 20; cm = LinearSegmentedColormap.from_list("b", BLUES)
    for x, (title, q) in zip(ax, groups):
        e, pl = np.concatenate([r[1] for r in q]), np.concatenate([r[2] for r in q]); mis, haz, av = e > pl, (e > 15) & (pl < 15), pl < 15
        print(title, len(q), "flights", len(e), "frames; available", round(100 * av.mean(), 1), "%; misleading", mis.sum(), "hazardous", haz.sum(), "| error while available: median", np.median(e[av]).round(2), "95 %", np.percentile(e[av], 95).round(2), "largest", e[av].max().round(2))
        x.fill_between([0, L], [0, L], 0, color="#f3f3f3", lw=0, zorder=0); x.plot([0, L], [0, L], color=INK2, lw=1.2, zorder=3); x.axhline(15, color="#c2c2c2", lw=1.2, zorder=1)
        h = x.hist2d(e, pl, bins=np.arange(0, L + 0.01, 0.4), cmap=cm, norm=LogNorm(1, 1000), zorder=2)
        if x is ax[0]:
            x.text(L - 0.4, 14.7, "Above this line:\nno usable position", ha="right", va="top", fontsize=9.5, color=INK2, zorder=4)
        x.text(L - 0.4, 0.5, f"Misleading: error larger than its limit\n{mis.sum():,} of {len(e):,} moments", ha="right", va="bottom", fontsize=11, color=INK, zorder=4)
        x.set(xlim=(0, L), ylim=(0, L), xlabel="True error, m", aspect="equal", xticks=range(0, 21, 5), yticks=range(0, 21, 5)); x.set_title(title, loc="left", fontsize=12.5, fontweight="semibold", color=INK, pad=10)
        x.spines[["top", "right"]].set_visible(False); x.spines[["left", "bottom"]].set_color("#c2c2c2"); x.tick_params(length=0)
    ax[0].set_ylabel("Error limit the system reported, m"); fig.subplots_adjust(left=0.06, right=0.9, top=0.84, bottom=0.14, wspace=0.08)
    c = fig.colorbar(h[3], cax=fig.add_axes([0.92, 0.2, 0.012, 0.56])); c.outline.set_visible(False); c.ax.tick_params(length=0); c.set_ticks([1, 10, 100, 1000], labels=["1", "10", "100", "1,000"]); c.ax.minorticks_off(); c.set_label("Moments per cell", color=INK2)
    fig.text(0.06, 0.945, "Does the system know how wrong it can be?", fontsize=16, fontweight="semibold"); names = " and ".join(s.capitalize() for s in a.sites)
    fig.text(0.06, 0.03, f"Simulated flights at 100 m over real satellite photos, {names}. Errors above {L} m or limits above {L} m lie outside the frame. Contains Satellogic EarthView data, CC BY 4.0.", fontsize=8.5, color=INK2)
    fig.savefig(a.out, dpi=200, facecolor="white")


if __name__ == "__main__":
    main()
