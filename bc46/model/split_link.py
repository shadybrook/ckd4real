"""BC46 split (study/SPLIT.md): current on J4's VBAT and GND pins, FC loads only.

    python3 bc46/model/split_link.py

Reuses power_budget.py's loads and modes with the ESC MCUs removed (they are on BC46-ESC, with their own buck).
The FC's 5 V buck draws from VBAT through one J4 pin (JST SH: 1 A per pin, C160407). Worst case is 2S at its
lowest working voltage under load: 3.0 V per cell (ASSUME, below this the pack is past its cutoff), 6.0 V.
External 5 V accessories on the FC pads (an LED strip beyond the onboard LED, a GPS) are not in power_budget.py
and add to this current.
"""
import json
import os

import power_budget as pb

PIN_A = 1.0
V_IN = {"2S_empty_6.0V": 6.0, "2S_nominal_7.4V": 7.4, "4S_empty_12.0V": 12.0}


def run():
    pb.LOADS.pop("esc_mcus")
    out = {}
    for m in pb.PA:
        r = pb.mode(m)
        out[m] = {"fc_5v_A": r["i_5v_A"], "fc_battery_W": r["battery_W"],
                  "vbat_pin_A": {k: round(r["battery_W"] / v, 3) for k, v in V_IN.items()}}
    worst = max(x["vbat_pin_A"]["2S_empty_6.0V"] for x in out.values())
    out["check"] = {"worst_vbat_pin_A": worst, "pin_rating_A": PIN_A, "margin_A": round(PIN_A - worst, 3),
                    "status": "PASS" if worst <= PIN_A else "FAIL"}
    return out


if __name__ == "__main__":
    res = run()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "split_link_result.json")
    json.dump(res, open(path, "w"), indent=1)
    print(json.dumps(res["check"]))
    for m in ("pit", "vtx_25mW", "vtx_200mW"):
        print(m, res[m])
