"""Mark M6 of results/mapcheck/PASS_MARKS.md: four closed-loop flights whose maps carry a shift, replayed through the current filter with the map check's own bound.
Usage: python mapcheck_sites.py [site ...]"""
import sys
from pathlib import Path

import numpy as np

import drift_study
import replay

DIR = Path(__file__).resolve().parents[1] / "results" / "closed_loop" / "random_sites"
print("| Site | Check | Bound used, m | Hazardous / misleading, as flown | Hazardous / misleading, current filter | Available, current | Largest error while available, m | Matches used: median vector east, north, m |\n|---|---|---|---|---|---|---|---|")
for n in sys.argv[1:] or ["r082", "r102", "r169", "r184"]:
    m, rows, z = replay.rows(DIR / f"{n}_vio05.json"); info = m["map_info"]
    if info["status"] != "certified":
        rows = [dict(r, v2_reason="map_uncertified") for r in rows]
    o = drift_study.navigate(m, rows, z, replay.config(m)); e = np.hypot([q["est_x"] for q in o] - z["true_x"], [q["est_y"] for q in o] - z["true_y"]); pl = np.array([q["pl"] for q in o]); u = np.array([bool(q["used"]) for q in o])
    f = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]); c = lambda e, p: f"{int(((e > 15) & (p < 15)).sum())} / {int((e > p).sum())}"
    print(f"| {n} | {info['status']} | {replay.nav_system.map_bound(info):.1f} | {c(f, z['pl'])} | {c(e, pl)} | {100 * (pl < 15).mean():.1f} % | {e[pl < 15].max() if (pl < 15).any() else float('nan'):.1f} | "
          f"{np.nanmedian((z['fix_x'] - z['true_x'])[u]):+.1f}, {np.nanmedian((z['fix_y'] - z['true_y'])[u]):+.1f} ({int(u.sum())}) |")
