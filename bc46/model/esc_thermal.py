"""BC46 ESC loss and board-temperature model (stage 1).

Every number is either a datasheet value (cited) or a stated assumption (marked ASSUME).
The model is deliberately simple and conservative; bench measurement replaces it later.

Topology per motor: 3 half-bridge packages (dual N, high + low), 6-step commutation with
complementary PWM (AM32). At any instant one leg is PWM'd (high on for d, low on for 1-d)
and one leg's low side is on continuously.

    python3 bc46/model/esc_thermal.py                  # all-in-one record -> model/esc_thermal_result.json
    BC46_PART=esc python3 bc46/model/esc_thermal.py    # BC46-ESC board  -> model/esc_thermal_result_esc.json
(run from bc46/). The esc board set replaces the board inputs only (R_COPPER, A_BOARD, C_BOARD, R_SPREAD,
FIXED), from the routed gens/esc2/hr; the loss model and the FET data are the same.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FETS = {
    # Typical RDS(on) at VGS = 10 V, 25 C, from the datasheets read on 11 Dec 2026 (LCSC copies).
    "AON7934":  {"lcsc": "C485677", "price": 0.23, "r_hs": 8.3e-3, "r_ls": 6.0e-3,
                 "r_note": "Q1 8.3 mOhm typ / 10.2 max; Q2 7.7 max (typ not printed, ASSUME 6.0)",
                 "tc_125": 1.45, "rth_jc": 5.4, "qrr": 12.9e-9},
    "SiZ340DT": {"lcsc": "C269268", "price": 0.83, "r_hs": 7.9e-3, "r_ls": 4.2e-3,
                 "r_note": "Ch1 7.9 typ / 9.5 max; Ch2 4.2 typ / 5.1 max",
                 "tc_125": 1.45, "rth_jc": 7.5, "qrr": 20e-9},
}
F_SW = 24e3          # AM32 nominal PWM frequency (targets.h NOMINAL_PWM 24000)
T_EDGE = 25e-9       # ASSUME rise + fall per edge incl. layout, FD6288 1.5 A source / 1.8 A sink
T_DEAD = 300e-9      # FD6288 internal 200 ns typ + AM32 dead time, ASSUME total 300 ns
V_DIODE = 0.8        # body diode, both datasheets ~0.8 V at 10 A
R_COPPER = 1.5e-3    # ASSUME phase + battery copper share per motor (2 oz outer, short)
T_AMB = 30.0         # ASSUME ambient
TJ_LIMIT = 125.0     # design limit (datasheet absolute 150 C)

# Board thermal (32 x 32 mm, 4 layers, 1.6 mm)
A_BOARD = 2 * 0.032 * 0.032                       # both faces, m^2
C_BOARD = (0.032*0.032*1.6e-3*1.85e6*1.15         # FR4 volume * density(g/m^3) * cp (J/gK)
           + 0.032*0.032*(70e-6*2+35e-6*2)*8.96e6*0.385  # copper 2+2 oz outer, 1+1 oz inner
           + 2.0)                                  # ASSUME parts + solder ~2 J/K
R_WIRES = 12.0       # ASSUME conduction to battery leads + 4 motor-wire pairs, C/W
R_SPREAD = 12.0      # ASSUME junction -> board under a 3x3 package incl. RthJC, C/W

def h_air(case):     # ASSUME convective + radiative coefficient, W/m^2K
    return {"bench_still": 15.0, "flight": 60.0}[case]

def r_board(case):
    r_conv = 1.0 / (h_air(case) * A_BOARD)
    return 1.0 / (1.0/r_conv + 1.0/R_WIRES)

def motor_loss(fet, i, v, d, hot=True):
    k = fet["tc_125"] if hot else 1.0
    rhs, rls = fet["r_hs"]*k, fet["r_ls"]*k
    p_cond = i*i*(d*rhs + (1-d)*rls + rls)
    p_sw = v*i*T_EDGE*F_SW + fet["qrr"]*v*F_SW
    p_dead = 2*V_DIODE*i*T_DEAD*F_SW
    p_cu = i*i*R_COPPER
    return p_cond + p_sw + p_dead, p_cu

# Fixed board loads come from the power budget model (VTX PA, buck, LDOs, radios, MCUs)
import power_budget
FIXED = {m: power_budget.mode(m)["board_heat_W"] for m in ("pit", "vtx_25mW", "vtx_200mW")}

# ---- Board: BC46_PART (or gen/board_part), as gen/bc46.py reads it. aio = the all-in-one record above (default,
# results unchanged). esc = BC46-ESC, the split's 4-in-1 board (study/SPLIT.md), measured on gens/esc4/fin on
# 23 Dec 2026 (stack-up JLC061612-1080, study/FAB_FACTS.md; first set 22 Dec on gens/esc2/hr). The FC board has no ESC: fc is refused.
_PART_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen", "board_part")
BOARD = os.environ.get("BC46_PART") or (open(_PART_FILE).read().strip() if os.path.exists(_PART_FILE) else "aio")
if BOARD not in ("aio", "esc"):
    raise SystemExit("esc_thermal: BC46_PART=%s has no ESC (use aio or esc)" % BOARD)
RESULT = "model/esc_thermal_result.json"
ESC_BOARD = None
if BOARD == "esc":
    RHO_CU, ALPHA_CU, T_CU = 1.72e-8, 0.00393, 100.0   # copper at 20 C; resistance taken at 100 C (conservative)
    T_OUT, T_IN, T_PLATE = 35e-6, 61e-6, 18e-6        # 1 oz outer, JLC's finished 2 oz inner, JLC hole plating
    L_VIA = 1.6e-3                                     # full board thickness (conservative: planes are inside)
    # esc4/fin, filled zones + tracks over the 46.1 x 46.1 mm outline. COVER: all copper on a layer (heat
    # capacity). NET_COVER: the zone of that net alone (resistance); In2's 1 % VBAT patch is not credited.
    COVER = {"F": 0.73, "In1": 0.80, "In2": 0.74, "In3": 0.72, "In4": 0.80, "B": 0.61}
    NET_COVER = {"VBAT": {"In3": 0.68, "In4": 0.80}, "GND": {"In1": 0.80, "In2": 0.69}}
    N_ENTRY = {"VBAT": 58, "GND": 40}       # loop/check_esc_current.py on esc4/fin (esc2/hr: 53 / 40)
    def _via(d):
        return RHO_CU * L_VIA / (math.pi * d * T_PLATE)
    def _sheet(t):
        return RHO_CU / t
    # Per-motor copper equivalent: loss = i^2 * R per motor at duty 1 (two phases conducting). The battery path
    # carries all four motors (4 i), so its resistance counts 4 times per motor.
    _hot = 1 + ALPHA_CU * (T_CU - 20)
    _rs_vbat = _sheet(T_IN) / sum(NET_COVER["VBAT"].values())   # In3 + In4 VBAT pours (perforated by coverage)
    _rs_gnd = _sheet(T_IN) / sum(NET_COVER["GND"].values())     # In1 + In2 GND; F / B GND pours not credited
    _spread = math.log(19.2 / 2.0) / math.pi                    # half plane, entry field r 2 mm to the nearest FET
    R_PARTS = {
        "shunt R1 0.25 mOhm (BOM), 4 i": 4 * 0.25e-3,
        "battery entry vias: %d x 0.3 VBAT, %d x 0.2 GND (smallest GND drill), 4 i" % (N_ENTRY["VBAT"], N_ENTRY["GND"]):
            4 * _hot * (_via(0.3e-3) / N_ENTRY["VBAT"] + _via(0.2e-3) / N_ENTRY["GND"]),
        "plane spreading, VBAT In3+In4 and GND In1+In2, r 2 -> 19.2 mm, 4 i":
            4 * _hot * (_rs_vbat + _rs_gnd) * _spread,
        "FET terminal vias, 8 x 0.3 VBAT (high side) + 5 x 0.4 GND (low side)":
            _hot * (_via(0.3e-3) / 8 + _via(0.4e-3) / 5),
        "two phases, each 21 x 0.3 stitch vias + F||B pour 3.10 mm wide, 3.11 mm FET to pad":
            2 * _hot * (_via(0.3e-3) / 21 + (_sheet(T_OUT) / 2) * 3.11 / 3.10),
    }
    R_COPPER = sum(R_PARTS.values())
    # Faces: the FC sits 7-8 mm above the top face (loop/check_stack.py); ASSUME it gets no air at all.
    A_BOARD = 0.0461 * 0.0461
    C_BOARD = (0.0461*0.0461*1.6e-3*1.85e6*1.15
               + 0.0461*0.0461*(T_OUT*(COVER["F"] + COVER["B"])
                                + T_IN*(COVER["In1"] + COVER["In2"] + COVER["In3"] + COVER["In4"]))*8.96e6*0.385
               + 2.0)                                   # ASSUME parts + solder ~2 J/K, as the all-in-one
    # Junction -> board. All-in-one 12 C/W = RthJC 7.5 (SiZ340DT) + 4.5 spreading in 2 oz outer copper. The FETs
    # sit on 1 oz outer here: ASSUME the spreading part doubles (no credit for the inner planes below).
    R_SPREAD = 7.5 + 4.5 * 70 / 35
    # Fixed board heat: the ESC board's own loads only (VTX, radios, FC MCU are on BC46-FC).
    I_ESC_3V3 = power_budget.LOADS["esc_mcus"][1]
    ESC_BUCK_EFF = 0.70     # ASSUME LMR33630 at ~60 mA out (light load; the all-in-one's 0.88 is at ~1 A)
    I_DRV, V_BAT_MAX = 2.6e-3, 16.8   # model/power_sim.py's driver load per ESC (ASSUME there), 4S full
    FIXED_PARTS = {
        "4 x AT32F421 on 3V3_ESC": 3.3 * I_ESC_3V3,
        "U4 LDO 5 V -> 3.3 V": (power_budget.LDO_IN - 3.3) * I_ESC_3V3,
        "ESC buck loss": 5.0 * I_ESC_3V3 / ESC_BUCK_EFF - 5.0 * I_ESC_3V3,
        "4 gate supplies, VBAT x driver load": 4 * V_BAT_MAX * I_DRV,
    }
    _fixed = round(sum(FIXED_PARTS.values()), 2)
    FIXED = {m: _fixed for m in FIXED}            # no VTX on this board: every mode is the same
    RESULT = "model/esc_thermal_result_esc.json"
    ESC_BOARD = {"source": "gens/esc4/fin, 23 Dec 2026", "net_cover": NET_COVER, "n_entry": N_ENTRY, "R_parts_mOhm": {k: round(v*1e3, 3) for k, v in R_PARTS.items()},
                 "fixed_parts_W": {k: round(v, 3) for k, v in FIXED_PARTS.items()}, "cover": COVER,
                 "A_board_m2": A_BOARD, "R_SPREAD": R_SPREAD, "ESC_BUCK_EFF": ESC_BUCK_EFF}

PROFILE = {   # per motor, 4S 14.8 V; ASSUME typical 3-inch 1404-1604 motors
    "hover":  {"i": 4.0,  "d": 0.40},
    "cruise": {"i": 8.0,  "d": 0.60},
    "punch":  {"i": 20.0, "d": 1.00},
    "burst":  {"i": 25.0, "d": 1.00},
}

def steady(fet, case, i, d, fixed):
    pf, pc = motor_loss(fet, i, 14.8, d)
    p_total = 4*(pf+pc) + fixed
    tb = T_AMB + p_total*r_board(case)
    tj = tb + (pf/3.0)*R_SPREAD + (pf/3.0)*0.0
    return p_total, tb, tj, pf

def transient(fet, case, start, i, d, fixed, seconds):
    """Board starts at steady 'start' profile, steps to (i, d) for 'seconds'."""
    p0, tb0, _, _ = steady(fet, case, PROFILE[start]["i"], PROFILE[start]["d"], fixed)
    p1, tb_inf, _, pf = steady(fet, case, i, d, fixed)
    tau = r_board(case)*C_BOARD
    tb = tb_inf + (tb0 - tb_inf)*math.exp(-seconds/tau)
    # junction above board: package thermal time constant is short (~1 s), use steady spread
    tj = tb + (pf/3.0)*R_SPREAD
    return tb, tj, tau

def run():
    out = {"assumptions": {"F_SW": F_SW, "T_EDGE": T_EDGE, "T_DEAD": T_DEAD, "R_COPPER": R_COPPER,
                           "T_AMB": T_AMB, "R_WIRES": R_WIRES, "R_SPREAD": R_SPREAD,
                           "C_BOARD_J_per_K": round(C_BOARD, 2),
                           "R_board_flight": round(r_board("flight"), 2),
                           "R_board_bench": round(r_board("bench_still"), 2), "FIXED_W": FIXED},
           "fets": {}}
    if ESC_BOARD:
        out["board"] = dict(ESC_BOARD, R_COPPER_mOhm=round(R_COPPER*1e3, 3))
    for name, fet in FETS.items():
        res = {}
        for prof, p in PROFILE.items():
            pf, pc = motor_loss(fet, p["i"], 14.8, p["d"])
            res[f"loss_per_motor_W_{prof}"] = round(pf + pc, 2)
        for prof in ("hover", "cruise"):
            P, tb, tj, _ = steady(fet, "flight", PROFILE[prof]["i"], PROFILE[prof]["d"], FIXED["vtx_200mW"])
            res[f"steady_{prof}_board_C"] = round(tb, 1); res[f"steady_{prof}_tj_C"] = round(tj, 1)
        for prof, secs in (("punch", 3), ("punch", 10), ("burst", 3), ("burst", 10)):
            tb, tj, tau = transient(fet, "flight", "cruise", PROFILE[prof]["i"], PROFILE[prof]["d"], FIXED["vtx_200mW"], secs)
            res[f"{prof}_{secs}s_from_cruise_tj_C"] = round(tj, 1)
        # continuous current where steady Tj hits the limit in flight (all 4 motors equal)
        i = 1.0
        while i < 40:
            _, _, tj, _ = steady(fet, "flight", i, 1.0, FIXED["vtx_200mW"])
            if tj > TJ_LIMIT: break
            i += 0.25
        res["max_continuous_A_all4_flight"] = round(i - 0.25, 2)
        # bench, props off, VTX on
        for f in ("pit", "vtx_25mW", "vtx_200mW"):
            P, tb, _, _ = steady(fet, "bench_still", 0.0, 0.0, FIXED[f])
            res[f"bench_idle_{f}_board_C"] = round(tb, 1)
        res["tau_flight_s"] = round(r_board("flight")*C_BOARD, 1)
        res["price_12"] = round(12*fet["price"], 2)
        res["r_note"] = fet["r_note"]
        out["fets"][name] = res
    return out

if __name__ == "__main__":
    r = run()
    json.dump(r, open(RESULT, "w"), indent=1)
    print(json.dumps(r, indent=1))
