"""BC46 stage 3: ESC worst case (maximum datasheet resistance and charge) on stage 1's board heat model.

    python3 bc46/model/esc_worst.py     # writes model/esc_worst_result.json; exit 1 if a gate fails
    BC46_PART=esc python3 bc46/model/esc_worst.py   # BC46-ESC board inputs -> model/esc_worst_result_esc.json

Uses model/esc_thermal.py's board model unchanged (its ASSUME list applies), with SiZ340DT maximum values
from Vishay DS 62877 (S14-0611 Rev. B): RDS(on) max 9.5 / 5.1 mOhm at 10 V and 13.7 / 7.0 mOhm at 4.5 V,
Qrr max 20 / 30 nC, Ciss 760 / 1552 pF, Rg max 3.4 / 2.6 ohm, VGS(th) min 1.0 V (-5 mV/C).
Gate resistors and the gate-supply voltage come from the netlist and model/power_sim.py.

Gates:
  esc_thermal_continuous  RATING continuous current per motor (all four), steady flight, junction <= TJ_GATE
  esc_thermal_burst       RATING burst current for its time, from cruise, junction <= TJ_GATE
  dead_time               gate turn-off to below the hot threshold faster than the FD6288 200 ns dead time
TJ_GATE is PLAN.md's esc_thermal limit, 110 C.

RATING (owner, 12 Dec 2026, replaces 12 A / 20 A for 3 s of 11 Dec): 10 A continuous, 15 A for 4 s per
motor on 3-4S. 2S is rated lower, 8.5 A continuous and 11 A for 4 s, because its gate drive is about 5.7 V;
the 2S figures use the 4.5 V RDS(on) max and 4S switching loss, both pessimistic.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "gen"))
import esc_thermal as et  # noqa: E402
import bc46  # noqa: E402

TJ_GATE, TJ_STAGE1 = 110.0, 125.0
RATING = {"4S_max_rds": (10.0, 15.0, 4.0), "2S_max_rds_4V5": (8.5, 11.0, 4.0)}   # (continuous A, burst A, s)
WORST = dict(et.FETS["SiZ340DT"])
WORST.update({"r_hs": 9.5e-3, "r_ls": 5.1e-3, "qrr": 30e-9,
              "r_note": "max RDS(on) at 10 V: Ch1 9.5, Ch2 5.1 mOhm; Qrr max 30 nC"})
WORST_2S = dict(WORST)
WORST_2S.update({"r_hs": 13.7e-3, "r_ls": 7.0e-3, "r_note": "max RDS(on) at 4.5 V (2S gate drive about 5.7 V)"})


def gate_r():
    for p in bc46.PARTS:
        if p["ref"].startswith("R") and set(p["nets"].values()) == {"E1_HOA", "E1_GH_A"}:
            return float(p["value"].rstrip("R"))
    raise SystemExit("no gate resistor found")


def dead_time(vdrv):
    """Turn-off of the larger (Ch2) gate from VDRV to VGS(th) at 125 C through Rgate + Rg + driver sink."""
    rg = gate_r() + 2.6 + 0.45 / 0.1          # driver VOL 0.45 V at 100 mA -> 4.5 ohm (FD6288 DS)
    tau = rg * 1552e-12
    vth_hot = 1.0 - 0.005 * 100               # VGS(th) min 1.0 V, -5 mV/C from 25 to 125 C
    t_off = tau * math.log(vdrv / vth_hot)
    return {"r_total_ohm": round(rg, 1), "tau_ns": round(tau * 1e9, 1), "vth_hot_V": vth_hot,
            "t_off_ns": round(t_off * 1e9, 1), "dead_time_ns": 200.0,
            "verdict": "PASS" if t_off < 200e-9 * 0.8 else "FAIL"}


def thermal(fet, rating):
    fixed = et.FIXED["vtx_200mW"]
    cont, burst, secs = rating
    i = 1.0
    while i < 40:
        _, _, tj, _ = et.steady(fet, "flight", i, 1.0, fixed)
        if tj > TJ_GATE:
            break
        i += 0.25
    _, tbc, tjc, _ = et.steady(fet, "flight", cont, 1.0, fixed)
    _, tjb, _ = et.transient(fet, "flight", "cruise", burst, 1.0, fixed, secs)
    return {"rating": "%g A continuous, %g A for %g s" % rating, "steady_board_C": round(tbc, 1),
            "steady_tj_C": round(tjc, 1), "burst_tj_C": round(tjb, 1),
            "max_continuous_A_at_110C": round(i - 0.25, 2)}


def run():
    res = {"tj_gate_C": TJ_GATE, "tj_stage1_C": TJ_STAGE1, "gate_resistor_ohm": gate_r()}
    res["4S_max_rds"] = thermal(WORST, RATING["4S_max_rds"])
    res["2S_max_rds_4V5"] = thermal(WORST_2S, RATING["2S_max_rds_4V5"])
    res["typ_4S"] = thermal(et.FETS["SiZ340DT"], RATING["4S_max_rds"])
    res["dead_time_4S"] = dead_time(18.2)       # model/power_sim.py VDRV max in a 30 V spike
    fails = []
    for case in ("4S_max_rds", "2S_max_rds_4V5"):
        r = res[case]
        r["continuous_verdict"] = "PASS" if r["steady_tj_C"] <= TJ_GATE else "FAIL"
        r["burst_verdict"] = "PASS" if r["burst_tj_C"] <= TJ_GATE else "FAIL"
        for k in ("continuous_verdict", "burst_verdict"):
            if r[k] != "PASS":
                fails.append("%s %s" % (case, k.split("_")[0]))
    if res["dead_time_4S"]["verdict"] != "PASS":
        fails.append("dead_time")
    res["verdict"] = "PASS" if not fails else "FAIL: " + ", ".join(fails)
    return res


if __name__ == "__main__":
    r = run()
    json.dump(r, open(HERE / ("esc_worst_result.json" if et.BOARD == "aio" else "esc_worst_result_%s.json" % et.BOARD),
                      "w"), indent=1)
    if et.BOARD != "aio":
        print("board %s: R_COPPER %.2f mOhm, fixed %.2f W, R_SPREAD %.1f C/W, A %.0f mm2, C %.2f J/K"
              % (et.BOARD, et.R_COPPER * 1e3, et.FIXED["vtx_200mW"], et.R_SPREAD, et.A_BOARD * 1e6, et.C_BOARD))
    for case in ("typ_4S", "4S_max_rds", "2S_max_rds_4V5"):
        c = r[case]
        print("%-15s %-34s steady: board %.1f C, Tj %.1f C | burst Tj %.1f C | max continuous at 110 C %.2f A  %s %s"
              % (case, c["rating"], c["steady_board_C"], c["steady_tj_C"], c["burst_tj_C"],
                 c["max_continuous_A_at_110C"], c.get("continuous_verdict", ""), c.get("burst_verdict", "")))
    d = r["dead_time_4S"]
    print("dead_time        turn-off %.0f ns (tau %.0f ns, %.1f ohm) vs 200 ns  %s" % (d["t_off_ns"], d["tau_ns"], d["r_total_ohm"], d["verdict"]))
    print("esc_worst:", r["verdict"])
    sys.exit(0 if r["verdict"] == "PASS" else 1)
