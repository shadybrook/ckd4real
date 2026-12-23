"""BC46 power budget (stage 1). Datasheet values cited; ASSUME marks estimates."""
import json

V5_EFF = 0.88      # ASSUME 5 V buck efficiency at 15 V in, ~1 A (LMR33630 class)
LDO_IN = 5.0       # 3.3 V LDOs fed from 5 V

# (rail, current A at that rail, source)
LOADS = {
    "fc":        ("3v3", 0.080, "ASSUME G473 170 MHz ~40 mA + BMI270 + AT7456E + flash + baro"),
    "esc_mcus":  ("3v3", 0.060, "ASSUME 4 x AT32F421 at 120 MHz, ~15 mA each"),
    "elrs":      ("3v3", 0.090, "ASSUME ESP32-C3 ~70 mA (Wi-Fi off) + SX1281 RX ~6 mA, TX bursts"),
    "rtc6705":   ("3v3", 0.100, "RTC6705 datasheet: 100 mA module at 13 dBm"),
    "camera":    ("5v",  0.150, "ASSUME typical analog micro camera 5 V 120-180 mA"),
}
PA = {  # SE5004L at VCC = 5 V (datasheet: Iq 300 mA no RF; 600 mA typ at 26 dBm)
    "pit":       {"on": False, "i": 0.0,  "rf_w": 0.0},
    "vtx_25mW":  {"on": True,  "i": 0.32, "rf_w": 0.025},
    "vtx_200mW": {"on": True,  "i": 0.45, "rf_w": 0.200},   # ASSUME between Iq and 26 dBm point
}

def mode(m):
    pa = PA[m]
    i3 = sum(i for k, (r, i, _) in LOADS.items() if r == "3v3" and (k != "rtc6705" or pa["on"]))
    i5 = sum(i for k, (r, i, _) in LOADS.items() if r == "5v") + pa["i"] + i3   # LDOs draw from 5 V
    p5_out = 5.0 * i5
    p_buck_loss = p5_out / V5_EFF - p5_out
    p_ldo_loss = (LDO_IN - 3.3) * i3
    p_3v3_parts = 3.3 * i3
    p_pa_heat = 5.0 * pa["i"] - pa["rf_w"]
    p_camera = 5.0 * LOADS["camera"][1]            # dissipated in the camera, not the board
    board_heat = p_buck_loss + p_ldo_loss + p_3v3_parts + p_pa_heat
    return {"i_5v_A": round(i5, 3), "i_3v3_A": round(i3, 3), "p_5v_out_W": round(p5_out, 2),
            "board_heat_W": round(board_heat, 2), "camera_W_offboard": round(p_camera, 2),
            "battery_W": round(p5_out / V5_EFF, 2)}

def run():
    res = {m: mode(m) for m in PA}
    res["buck_rating_check"] = {"worst_5v_A": max(r["i_5v_A"] for r in res.values() if isinstance(r, dict) and "i_5v_A" in r),
                                "buck_rating_A": 3.0}
    res["loads"] = {k: {"rail": r, "A": i, "src": s} for k, (r, i, s) in LOADS.items()}
    return res

if __name__ == "__main__":
    r = run(); json.dump(r, open("model/power_budget_result.json", "w"), indent=1); print(json.dumps(r, indent=1))
