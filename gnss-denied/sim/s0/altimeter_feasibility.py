"""Could a laser altimeter refute stuck wrong matches? Feasibility on DEV sites only, no filter.

Over 16 s (about 160 m) the altimeter + baro give the terrain profile under the drone. A stuck match
claims that profile lies at truth + a constant 10-60 m offset. Compare it with the onboard DEM there:
RMS after removing the mean (baro and DEM bias cancel). Threshold per site = 99th percentile of the
RMS at the TRUE position, so 1% of correct fixes would be refused.
Optimistic: world and onboard DEM share one source (3DEP 10 m); noise 0.3 m range + 0.3 m baro.
Usage: python altimeter_feasibility.py
"""
import math
import numpy as np
from stress_stuck import dev_data
from sites import GauntletSite

W = 32   # frames = 16 s


def main():
    rng, by = np.random.default_rng(5), {}
    for site, terrain, _k, rows in dev_data():
        by.setdefault((site, terrain), []).append(np.array([[r["true_x"], r["true_y"]] for r in rows]))
    print("| Dev site | Relief (m) | RMS at truth, 99% (m) | Wrong match refuted |\n|---|---|---|---|")
    for (site, _t), loops in by.items():
        s = GauntletSite(site); right, wrong = [], []
        for p in loops:
            h = s.world_dem.sample(p[:, 0], p[:, 1]) + rng.normal(0, math.hypot(0.3, 0.3), len(p))
            for i in range(0, len(p) - W, 8):
                q, hh = p[i:i + W], h[i:i + W]
                right.append(np.std(hh - s.map_dem.sample(q[:, 0], q[:, 1])))
                a, m = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
                wrong.append(np.std(hh - s.map_dem.sample(q[:, 0] + m * math.cos(a), q[:, 1] + m * math.sin(a))))
        thr = np.percentile(right, 99)
        print(f"| {site} | {np.ptp(s.world_dem.data):.0f} | {thr:.2f} | {100 * np.mean(np.array(wrong) > thr):.0f}% |", flush=True)


if __name__ == "__main__":
    main()
