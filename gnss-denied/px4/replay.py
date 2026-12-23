"""Fly a logged closed-loop flight again through the filter, offline, from the inputs in its log. Usage: python replay.py FILE.json [...]

Any other FilterConfig can be tried the same way (rows() + estimator.run_filter). Honest limit: the path was flown on the estimates of the filter of that day; another filter would
have steered a few metres differently. The log is float32, so the replay agrees to millimetres, not to the bit.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

import chain                                                                    # noqa: F401  first: sets the path to sim/s0
import nav_system
from estimator import FIX_FIELDS, run_filter

NAMES = {"v2_est_x": "fix_x", "v2_est_y": "fix_y"}
READS = ["t", "odo_x", "odo_y", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", *FIX_FIELDS]


def rows(path):
    """(the flight's json, rows as run_filter reads them plus true_x/true_y, the logged arrays)"""
    path = Path(path); m, z = json.loads(path.with_suffix(".json").read_text()), dict(np.load(path.with_suffix(".npz")))
    c, why = {k: z[NAMES.get(k, k)].astype(float) for k in READS + ["true_x", "true_y"]}, z["v2_reason"]
    return m, [dict({k: (None if np.isnan(v[i]) else float(v[i])) for k, v in c.items()}, v2_reason=str(why[i])) for i in range(len(why))], z


def config(m, **over):
    return replace(nav_system.FILTER, map_bias_bound_m=nav_system.map_bound(m["map_info"]), **over)


def main():
    for p in sys.argv[1:]:
        m, r, z = rows(p)
        if m["map_info"]["status"] != "certified":
            r = [dict(q, v2_reason="map_uncertified") for q in r]
        o = run_filter(r, m["init_xy"], m["init_sigma_m"], config(m), nav_system.GATES)
        d = np.hypot([q["est_x"] for q in o] - z["est_x"], [q["est_y"] for q in o] - z["est_y"]); dp = np.abs([q["pl"] for q in o] - z["pl"])
        print(f"{Path(p).stem}: {len(r)} frames, same navigator {m['navigator'] == nav_system.NAME}; position differs by at most {d.max() * 1000:.2f} mm, protection level {dp.max() * 1000:.2f} mm, "
              f"used differs in {sum(q['used'] != bool(u) for q, u in zip(o, z['used']))} frames")


if __name__ == "__main__":
    main()
