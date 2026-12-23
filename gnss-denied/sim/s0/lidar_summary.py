"""Map error against lidar, compared with the certified bound (output of lidar_truth.py --out). Usage: python lidar_summary.py FILE.json"""
import json
import sys

import numpy as np

from swarm_maps import sites


def main():
    R = json.load(open(sys.argv[1])); info = {r["site"]: (r, X) for r, X in sites("wave1")}
    rows, ref = [], []
    for s, d in R.items():
        if isinstance(d, str) or s not in info:
            continue
        r, X = info[s]
        get = lambda role: next((np.array(d[f"{k}/{role}"]) for k in ("intensity", "hag") if f"{k}/{role}" in d and d[f"{k}/{role}"][2] >= 10), None)
        m, w = get("map"), get("world")
        if m is None:
            continue
        both = [np.hypot(d[f"intensity/{q}"][0] - d[f"hag/{q}"][0], d[f"intensity/{q}"][1] - d[f"hag/{q}"][1]) for q in ("map", "world") if f"intensity/{q}" in d and f"hag/{q}" in d]
        arch = [np.array(v) for k, v in d.items() if k.split("/")[1] not in ("map", "world") and k.startswith("intensity") and v[2] >= 10]
        rows.append((s, np.hypot(*m[:2]), r["map_bound_m"], np.hypot(*w[:2]) if w is not None else np.nan, float(np.median(X[:, 2])), m, w, [a for a in arch]))
        ref += both
    e, b, we = (np.array([r[i] for r in rows], float) for i in (1, 2, 3))
    print(f"sites with a lidar verdict on the map: {len(rows)}; intensity and height maps agree within: median {np.median(ref):.1f}, 90 % {np.percentile(ref, 90):.1f} m")
    print(f"MAP error against lidar: median {np.median(e):.1f}, 90 % {np.percentile(e, 90):.1f}, max {e.max():.1f} m")
    print(f"WORLD photo (the simulator's truth) against lidar: median {np.nanmedian(we):.1f}, 90 % {np.nanpercentile(we, 90):.1f}, max {np.nanmax(we):.1f} m")
    print(f"certified bound exceeded by the real map error: {(e > b).sum()} of {len(e)}; by more than 1 m: {(e > b + 1).sum()}")
    shared = n = 0
    for s, me, bo, wo, typ, m, w, arch in sorted(rows, key=lambda q: q[2] - q[1])[:12]:
        print(f"  {s}: map off ({m[0]:+.1f},{m[1]:+.1f}) = {me:.1f} m, bound {bo:.1f}; world off {wo:.1f}; archives " + " ".join(f"({a[0]:+.1f},{a[1]:+.1f})" for a in arch) + f"; typical fix error in the simulator {typ:.1f}")
    for s, me, bo, wo, typ, m, w, arch in rows:
        if me > 2:
            n += 1; shared += any(np.hypot(*(a[:2] - m[:2])) < 1 for a in arch)
    print(f"maps really > 2 m off: {n}; at {shared} of them an archive year shares the map's error to within 1 m")


if __name__ == "__main__":
    main()
