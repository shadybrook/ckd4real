"""BC46 stage 3: worst-case static checks of the power tree, read from the netlist (gen/bc46.py).

    python3 bc46/model/power_tree.py        # prints the table, writes model/power_tree_result.json, exit 1 on FAIL

Every regulator, its input net, output net and load list is taken from the netlist, so a change in the
schematic changes the check. Datasheet numbers are cited; ASSUME marks estimates (bench replaces them).

Gates (each worst case):
  buck_load      V5 load <= LMR33630 3 A rating; inductor peak <= MWSA0402S Isat 3.5 A
  ldo_dropout    every LDO input >= Vout + max dropout at its load, including USB-only (VBUS 4.40 V)
  ldo_tj         every LDO junction <= 125 C with the board at its hottest flight temperature
  usb_budget     USB-only draw <= 500 mA (USB 2.0)
  bootstrap      FD6288 high-side supply >= VBS UVLO+ max 5.0 V at the lowest battery voltage, droop included
  gate_vgs       transistor gate voltage <= +20 V absolute maximum at the highest steady battery voltage
  zener_steady   gate-supply Zener (lowest breakdown) dissipation at the highest steady battery voltage <= its
                 rating derated linearly to 0 at 150 C, at the hot board temperature
  ldo_vin        every LDO input <= TLV755 5.5 V recommended maximum (V5 max, USB 5.25 V)
"""
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gen"))
import bc46  # noqa: E402

T_BOARD_HOT = None      # filled from esc_thermal result (steady cruise board temperature, flight)

# ---------------------------------------------------------------- loads (A), per net, worst case
# (net, A worst, A typical, source)
LOADS = [
    ("3V3", 0.060, 0.040, "STM32G473 170 MHz, ASSUME 60 mA worst (ST: about 173 uA/MHz core + peripherals)"),
    ("3V3", 0.050, 0.035, "AT7456E incl. 9 mA video standing load into 150 ohm, ASSUME (MAX7456 class)"),
    ("3V3", 0.025, 0.001, "W25Q128 program/erase 25 mA max (Winbond)"),
    ("3V3", 0.002, 0.001, "BMI270 0.7 mA + BMP581 1 mA (Bosch)"),
    ("3V3", 0.004, 0.003, "INA186 0.09 mA, LED0 1.2 mA, pull-ups, VTX_EN 0.33 mA"),
    ("3V3_ESC", 0.080, 0.060, "4 x AT32F421 at 120 MHz, ASSUME 20 mA each worst"),
    ("3V3_VTX", 0.100, 0.100, "RTC6705 module at 13 dBm (RichWave datasheet, about 100 mA)"),
    ("3V3_VTX", 0.0105, 0.010, "TPS7A20285 feeding SE5004L VREF: 2.85 V / 2 kOhm = 1.4 mA + bias 10 mA (Skyworks IEN)"),
    ("3V3_RF", 0.060, 0.040, "ESP32-C3, radio off (no Wi-Fi antenna; ELRS built with auto Wi-Fi off): CPU 160 MHz + flash, ASSUME 60 mA"),
    ("3V3_RF", 0.030, 0.010, "SX1281 TX 12.5 dBm with DC-DC about 24 mA (Semtech), TCXO 3.5 mA max (YXC)"),
    ("V5", 0.800, 0.450, "SE5004L ICC max 800 mA at 26 dBm (Skyworks); 200 mW FM ASSUME 450 mA"),
    ("V5", 0.200, 0.150, "Analog camera, ASSUME 200 mA worst"),
    ("V5", 0.015, 0.005, "SK6805 status LED (3 x 5 mA)"),
    ("V5", 0.500, 0.000, "Allowance for user accessories on the 5V pads (LED strip, buzzer), ASSUME 0.5 A"),
]

# ---------------------------------------------------------------- regulators (datasheet values)
LDO = {  # MPN: (max dropout V at current A, theta_ja C/W, (VIN pin, VOUT pin), source)
    "TLV75533PDRVR": (lambda i: 0.238 * i / 0.5 + 0.02, 100.2, ("6", "1"),
                      "TI TLV755P DS ZHCSI89A: 238 mV max at 500 mA (-40..125 C); DRV (WSON-6) 100.2 C/W"),
    "TPS7A20285PDQNR": (lambda i: 0.145 * i / 0.3 + 0.02, 166.1, ("4", "1"),
                        "TI TPS7A20 DS ZHCSKY8G: 145 mV at 300 mA; DQN (X2SON-4) 166.1 C/W"),
}
LDO_VIN_MAX = 5.5                    # TLV755P recommended VIN max (6.0 V absolute)
V5_MAX, V5_MIN = 5.10, 4.90          # LMR33630 setpoint band incl. 1 % divider (Board C bec_6s VSET)
VBUS_MIN = 4.40                      # USB 2.0: 4.40 V minimum at a low-power device after the cable
VF_B5819W = (0.30, 0.45)             # ASSUME Vf at 0.1 A / 0.5 A (B5819W: 0.60 V max at 1 A)
BUCK_I, L_ISAT, L_UH, FSW_MIN = 3.0, 3.5, 3.3, 1.2e6

# ---------------------------------------------------------------- gate drive (FD6288 DS V1.6, SiZ340DT DS 62877)
VBAT_MIN = 6.0                       # 2S at 3.0 V/cell under load (requirement 6.0-16.8 V)
VBAT_MAX = 17.4                      # 4S LiHV full charge 4.35 V/cell (16.8 V LiPo)
VBSUV_MAX = 5.0                      # FD6288 VBS UVLO+ max (and VCCUV+ max)
IQBS_MAX = 270e-6                    # FD6288 VBS quiescent + dynamic max
QG_HS_MAX = 19e-9                    # SiZ340DT Ch-1 Qg max at 10 V
VGS_ABS = 20.0                       # SiZ340DT VGS +20 V
VF_BOOT = 0.40                       # ASSUME B0540WS at the recharge current (510-620 mV at 0.5-1 A)
I_VDRV = 0.5e-3 + 3 * 270e-6 + (19e-9 + 35e-9) * 24e3   # IQCC max + 3 x IPBS + Qg(HS+LS) x fPWM per ESC
# AM32 main.c (low_rpm_throttle_limit, on by default): duty_cycle_maximum = map(k_erpm, low_rpm_level,
# high_rpm_level, 400, 2000), high_rpm_level = motor_kv / 12 / (32 / poles) thousand eRPM (70 k if KV unset).
# A low-KV 3-inch setup, 1300 KV with 12 poles, reaches full duty at about 54 k eRPM: use 50 k as the floor.
# Requirement for bring-up: keep "low RPM power protect" enabled in AM32.
EMIN_RPM_FULL_DUTY = 50000
DERATE = {"100nF 50V": 0.95, "1uF": 0.60}   # ASSUME DC-bias derating at the 2S bootstrap voltage (about 5.5 V)


def r_vdrv():
    """Gate-supply series resistor from the netlist (VBAT to E1_VDRV)."""
    for p in bc46.PARTS:
        if p["ref"].startswith("R") and set(p["nets"].values()) == {"VBAT", "E1_VDRV"}:
            return float(p["value"].split("R")[0])
    raise SystemExit("no VBAT-E1_VDRV resistor in the netlist")


R_VDRV = r_vdrv()


def net_parts(net):
    return [p for p in bc46.PARTS if net in [v for k, v in p["nets"].items() if k != "by_name"]]


def regulators():
    out = []
    for p in bc46.PARTS:
        if p["mpn"] in LDO:
            n = p["nets"]
            pin_in, pin_out = LDO[p["mpn"]][2]
            vin, vout = n[pin_in], n[pin_out]
            out.append((p["ref"], p["mpn"], vin, vout))
    return out


def board_hot():
    r = json.load(open(HERE / "esc_thermal_result.json"))
    return r["fets"]["SiZ340DT"]["steady_cruise_board_C"]


def run():
    res, fails = {}, []
    load = {}
    for net, worst, typ, _ in LOADS:
        load.setdefault(net, [0.0, 0.0])
        load[net][0] += worst
        load[net][1] += typ
    regs = regulators()
    # ---- buck load: V5 carries its own loads plus every LDO fed from V5 or LDO_IN
    v5 = load["V5"][0]
    for ref, mpn, vin, vout in regs:
        if vin in ("V5", "LDO_IN"):
            v5 += load.get(vout, [0])[0] if vout != "VREF_PA" else 0
    ripple = (16.8 - 5.0) * (5.0 / 16.8) / (L_UH * 1e-6 * FSW_MIN)
    res["buck_load"] = {"v5_worst_A": round(v5, 3), "rating_A": BUCK_I, "inductor_peak_A": round(v5 + ripple / 2, 2),
                        "isat_A": L_ISAT}
    ok = v5 <= BUCK_I and v5 + ripple / 2 <= L_ISAT
    res["buck_load"]["verdict"] = "PASS" if ok else "FAIL"
    if not ok:
        fails.append("buck_load")
    # ---- LDO dropout and junction temperature
    tb = board_hot()
    res["board_hot_C"] = tb
    res["ldo"] = {}
    for ref, mpn, vin, vout in regs:
        dropout, theta, _, src = LDO[mpn]
        i_w = load.get(vout, [0, 0])[0]
        if vout == "VREF_PA":
            i_w = 0.0115
        i_avg = i_w
        cases = []
        if vin == "V5":
            cases.append(("battery", V5_MIN, V5_MAX))
        if vin == "LDO_IN":
            vf = VF_B5819W[1] if i_w > 0.2 else VF_B5819W[0]
            cases.append(("battery", V5_MIN - vf, V5_MAX - VF_B5819W[0]))
            cases.append(("usb_only", VBUS_MIN - VF_B5819W[1], 5.25 - VF_B5819W[0]))
        if vin == "3V3_VTX":
            cases.append(("battery", 3.3 * 0.98, 3.3 * 1.02))
        vout_nom = 2.85 if vout == "VREF_PA" else 3.3
        for case, vin_min, vin_max in cases:
            margin = vin_min - (vout_nom + dropout(i_w))
            pd = (vin_max - vout_nom) * i_avg
            tj = tb + pd * theta                    # conservative: theta_ja added to the hot board
            r = {"vin_min": round(vin_min, 3), "dropout_max": round(dropout(i_w), 3), "margin_V": round(margin, 3),
                 "i_worst_A": round(i_w, 3), "i_avg_A": round(i_avg, 3), "pd_W": round(pd, 3), "tj_C": round(tj, 1),
                 "src": src}
            r["verdict"] = "PASS" if margin >= 0.05 and tj <= 125 else "FAIL"
            if r["verdict"] != "PASS":
                fails.append("%s %s %s" % (ref, vout, case))
            res["ldo"]["%s %s (%s) %s" % (ref, mpn, vout, case)] = r
    # ---- USB budget (V5 dead: FC 3.3 V + ELRS)
    usb = load["3V3"][0] + load["3V3_RF"][0]
    res["usb_budget"] = {"usb_peak_A": round(usb, 3), "limit_A": 0.5,
                         "verdict": "PASS" if usb <= 0.5 else "FAIL"}
    if usb > 0.5:
        fails.append("usb_budget")
    # ---- bootstrap supply at the lowest battery voltage
    cboot_val = next(p["value"] for p in bc46.PARTS if p["nets"].get("1") == "E1_VB_A" and p["ref"].startswith("C"))
    cboot = {"100nF 50V": 100e-9, "1uF": 1e-6}[cboot_val] * DERATE[cboot_val]
    t_on = (1 / (EMIN_RPM_FULL_DUTY / 60)) / 3                  # high side on for 120 electrical degrees
    droop_q = QG_HS_MAX / cboot                                 # charge sharing at turn-on
    droop_leak = IQBS_MAX * t_on / cboot
    vdrv = VBAT_MIN - R_VDRV * I_VDRV
    vbs = vdrv - VF_BOOT - droop_q - droop_leak
    res["bootstrap"] = {"vbat_min": VBAT_MIN, "vdrv": round(vdrv, 3), "cboot": cboot_val,
                        "cboot_eff_nF": round(cboot * 1e9, 1), "droop_gate_V": round(droop_q, 3),
                        "droop_leak_V": round(droop_leak, 3), "t_on_ms": round(t_on * 1e3, 2),
                        "vbs_min": round(vbs, 3), "uvlo_max": VBSUV_MAX,
                        "vbat_min_for_drive": round(VBSUV_MAX + VF_BOOT + droop_q + droop_leak + R_VDRV * I_VDRV, 2)}
    res["bootstrap"]["verdict"] = "PASS" if vbs >= VBSUV_MAX + 0.1 else "FAIL"
    if res["bootstrap"]["verdict"] != "PASS":
        fails.append("bootstrap")
    # ---- gate voltage at the highest steady battery voltage (spikes: model/power_sim.py)
    vgs = VBAT_MAX - R_VDRV * I_VDRV
    res["gate_vgs"] = {"vbat_max": VBAT_MAX, "vgs_steady": round(vgs, 2), "abs_max": VGS_ABS,
                       "margin_V": round(VGS_ABS - vgs, 2), "verdict": "PASS" if vgs < VGS_ABS - 1.0 else "FAIL"}
    if res["gate_vgs"]["verdict"] != "PASS":
        fails.append("gate_vgs")
    # ---- Zener steady dissipation (4S LiHV full charge, lowest-tolerance Zener)
    z = next(p for p in bc46.PARTS if p["ref"].startswith("D") and set(p["nets"].values()) == {"E1_VDRV", "GND"})
    ZENER = {"MM5Z18VT1G": (16.8, 45.0, 0.500, "onsemi MM5Z: VZ 16.8-19.1 V at 5 mA, ZZT 45 ohm; 500 mW (JLC listing; ASSUME linear derating to 150 C)"),
             "BZT52C18S": (16.8, 45.0, 0.200, "BZT52C-S: 200 mW")}
    vz, zzt, pmax, zsrc = ZENER[z["mpn"]]
    iz = max(0.0, (VBAT_MAX - vz) / (R_VDRV + zzt) - I_VDRV * 0)
    pz = iz * (vz + iz * zzt)
    pz_lim = pmax * (150.0 - tb) / 125.0
    res["zener_steady"] = {"mpn": z["mpn"], "vbat": VBAT_MAX, "i_mA": round(iz * 1e3, 1), "p_W": round(pz, 3),
                           "limit_W": round(pz_lim, 3), "src": zsrc,
                           "verdict": "PASS" if pz <= pz_lim * 0.8 else "FAIL"}
    if res["zener_steady"]["verdict"] != "PASS":
        fails.append("zener_steady")
    vin_hi = max(V5_MAX, 5.25 - VF_B5819W[0])
    res["ldo_vin"] = {"vin_max": vin_hi, "limit": LDO_VIN_MAX, "verdict": "PASS" if vin_hi <= LDO_VIN_MAX else "FAIL"}
    if res["ldo_vin"]["verdict"] != "PASS":
        fails.append("ldo_vin")
    res["loads"] = [{"net": n, "worst_A": w, "typ_A": t, "src": s} for n, w, t, s in LOADS]
    res["verdict"] = "PASS" if not fails else "FAIL: " + ", ".join(fails)
    return res


if __name__ == "__main__":
    r = run()
    json.dump(r, open(HERE / "power_tree_result.json", "w"), indent=1)
    b = r["buck_load"]
    print("buck_load   V5 %.2f A of %.1f A, inductor peak %.2f A of %.1f A  %s" %
          (b["v5_worst_A"], b["rating_A"], b["inductor_peak_A"], b["isat_A"], b["verdict"]))
    for k, v in r["ldo"].items():
        print("ldo  %-44s vin_min %.2f margin %+.2f V  Pd %.2f W  Tj %5.1f C  %s" %
              (k, v["vin_min"], v["margin_V"], v["pd_W"], v["tj_C"], v["verdict"]))
    print("usb_budget  %.3f A of 0.5 A  %s" % (r["usb_budget"]["usb_peak_A"], r["usb_budget"]["verdict"]))
    bs = r["bootstrap"]
    print("bootstrap   C %s (%.0f nF eff), VBS min %.2f V at VBAT %.1f V vs UVLO+ max %.1f V (droop %.2f + %.2f V); "
          "drive needs VBAT >= %.2f V  %s" % (bs["cboot"], bs["cboot_eff_nF"], bs["vbs_min"], bs["vbat_min"],
                                              bs["uvlo_max"], bs["droop_gate_V"], bs["droop_leak_V"],
                                              bs["vbat_min_for_drive"], bs["verdict"]))
    g = r["gate_vgs"]
    print("gate_vgs    %.2f V at VBAT %.1f V, abs max %.0f V  %s" % (g["vgs_steady"], g["vbat_max"], g["abs_max"], g["verdict"]))
    zs = r["zener_steady"]
    print("zener_steady %s %.1f mA, %.3f W vs %.3f W derated at board %.0f C  %s" % (zs["mpn"], zs["i_mA"], zs["p_W"], zs["limit_W"], r["board_hot_C"], zs["verdict"]))
    print("ldo_vin     %.2f V max vs %.1f V  %s" % (r["ldo_vin"]["vin_max"], r["ldo_vin"]["limit"], r["ldo_vin"]["verdict"]))
    print("power_tree:", r["verdict"])
    sys.exit(0 if r["verdict"] == "PASS" else 1)
