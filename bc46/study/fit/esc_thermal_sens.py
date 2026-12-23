"""In-memory sensitivity of model/esc_thermal.py + esc_worst.py (files untouched) to the routed ESC copper (esc2/hr).

    python3 study/fit/esc_thermal_sens.py <bc46 dir>    # output: study/fit/esc_thermal_sens.out
"""
import math, sys, os
B = sys.argv[1]
sys.path.insert(0, B + "/model"); sys.path.insert(0, B + "/gen")
import esc_thermal as et, esc_worst as ew
rho = 1.72e-8
def via(d, t=18e-6, L=1.6e-3): return rho * L / (math.pi * d * t)
Rs_in, Rs_out = rho / 61e-6, rho / 35e-6
parts = {
 "shunt R1 0.25 mOhm, carries 4 i": 4 * 0.25e-3,
 "battery entry vias 53 VBAT + 40 GND (0.3 drill ASSUME), x4": 4 * (via(0.3e-3) / 53 + via(0.3e-3) / 40),
 "plane spreading VBAT In3+In4, GND In1+In2, half-plane r 2..20 mm, x4": 4 * 2 * (Rs_in / 2) / math.pi * math.log(10),
 "FET terminal vias, VBAT 8 (0.3 ASSUME) + GND 5 (0.4)": via(0.3e-3) / 8 + via(0.4e-3) / 5,
 "two phases: 21 stitch vias + F||B pour 3.1 mm x 4 mm (length ASSUME)": 2 * (via(0.3e-3) / 21 + (Rs_out / 2) * 4 / 3.1),
}
r20 = sum(parts.values()); rhot = r20 * (1 + 0.00393 * 80)
for k, v in parts.items(): print("  %-75s %.2f mOhm" % (k, v * 1e3))
print("  routed copper + shunt per motor: %.2f mOhm at 20 C, %.2f at 100 C; model R_COPPER %.2f" % (r20*1e3, rhot*1e3, et.R_COPPER*1e3))
def case(label, r_cu=None, fixed=None, area=None):
    keep = (et.R_COPPER, dict(et.FIXED), et.A_BOARD)
    if r_cu is not None: et.R_COPPER = r_cu
    if fixed is not None: et.FIXED["vtx_200mW"] = fixed
    if area is not None: et.A_BOARD = area
    r = ew.run()
    et.R_COPPER, et.A_BOARD = keep[0], keep[2]; et.FIXED.clear(); et.FIXED.update(keep[1])
    a, b = r["4S_max_rds"], r["2S_max_rds_4V5"]
    print("%-62s 4S Tj %.1f / burst %.1f | 2S Tj %.1f / burst %.1f | %s" % (label, a["steady_tj_C"], a["burst_tj_C"], b["steady_tj_C"], b["burst_tj_C"], r["verdict"]))
case("as modelled (R_COPPER 1.5, FIXED 4.33 W, 2 x 32 x 32 mm)")
case("routed copper at 20 C", r_cu=r20)
case("routed copper at 100 C", r_cu=rhot)
case("100 C copper + ESC-only fixed heat 1.0 W (ASSUME)", r_cu=rhot, fixed=1.0)
case("  same, one 46.1 mm face (top face shadowed by the FC)", r_cu=rhot, fixed=1.0, area=0.0461**2)
case("100 C copper + fixed 4.33 W + one 46.1 mm face", r_cu=rhot, area=0.0461**2)
lo, hi = 0.0, 10e-3
for _ in range(40):
    m = (lo + hi) / 2; et.R_COPPER = m
    ok = ew.run()["verdict"] == "PASS"; lo, hi = (m, hi) if ok else (lo, m)
et.R_COPPER = 1.5e-3
print("largest R_COPPER that still PASSes, all else as modelled: %.2f mOhm" % (lo * 1e3))
print("copper mass: model %.0f mm^3 (2 x 70 + 2 x 35 um on 32 x 32, solid); ESC board %.0f mm^3 at 100 %% (2 x 35 + 4 x 61 um on 46.1 x 46.1)"
      % (1024 * 0.21, 46.1**2 * 0.314))
