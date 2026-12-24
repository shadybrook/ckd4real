"""Board C (4", 2-6S) power envelope: ESC bus -> harness -> TVS + input bulk -> 5 V buck -> 3.3 V LDO.

    python3 model/bec_6s.py            # run the sweep, write evidence
    python3 model/bec_6s.py --verify   # re-run and compare with saved results

Behavioral ngspice, ESTIMATED. Not a vendor macromodel. Every part value below is ASSUMED until
the BOM step confirms it against the chosen datasheet (loop/model_parity_board-c.json ties them).

- Bus: the ESC battery bus. Packs 2S empty (6.0 V under load) to 6S full (25.2 V), behind 30 mOhm.
  ESC punch sag: 0.6 V at 2S, 1.5 V at 6S, ramped over 1 ms at 5 ms, held 3 ms, ramped back over 1 ms.
- Regen spike (separate surge cases): open-circuit spike to VSPIKE through 0.5 ohm for 20 us
  (ASSUMED ESC braking event), then the 50 mOhm / 200 nH harness to the FC pad.
- TVS: SMBJ28A class, breakdown 31.1 V, dynamic resistance 1.08 ohm (45.4 V at 13.2 A).
- Input bulk: 4.7 uF effective ceramic (2 x 10 uF 50 V X7R derated at 25 V).
- Buck: 5.00 V, 90% efficiency, 3 A class, 36 V operating / 38 V absolute input (LMR51430 class, ASSUMED).
  Dropout: Vout follows Vin - 0.25 V when Vin < 5.25 V. Control response approximated by
  1 uH effective output inductance into the effective output capacitance: 5 x 22 uF 25 V 1206
  (Samsung CL31A226KAHNNNE). Per capacitor: Samsung's DC-bias curve at the highest setpoint (5.17 V),
  x 0.90 for the -10 % tolerance, x 0.90 for temperature (X5R, ASSUMED: up to -15 % allowed by the class).
  Curve: weblib.samsungsem.com component library, DC Bias, 25 degC, 0.5 Vrms, 120 Hz, read 11 Dec 2026:
  22.30 uF at 0 V, 16.04 at 4 V, 13.84 at 5 V, 7.06 at 10 V (-38 % at 5 V; the earlier 0.63 overall factor
  covered the bias loss alone, so four capacitors were short once tolerance and heat were counted).
- Design-equation check (gated): TI LMR33630 datasheet SNVSAN3F Eq. 6, minimum output capacitance for a
  0 -> 2 A load step, at the worst case: VFB 0.985 V and 1% divider resistors (setpoint 4.90 V, so 150 mV to
  the 4.75 V floor), fSW 1.2 MHz (B version minimum), L1 3.3 uH, and 2S-6S input.
- 3.3 V LDO from 5 V: AP7361C class, 0.14 V max dropout at 300 mA, 300 mA FC load.
- 5 V load: 0.5 A base (ELRS receiver, GNSS, VTX logic, LED), step to 2.0 A at 10 ms.

Gates (docs/requirements.json, board c):
- V5 within 4.75-5.25 V after 2 ms startup (2S empty is checked against 4.75 V minimum).
- VDD within 3.3 V +/- 3%.
- Buck input pin below 38 V absolute maximum on the 35 V spike (requirement: survive 35 V).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simharness import column, read_trace, run_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "board-c" / "bec-6s"
STOP = 0.030
STEP = 0.5e-6
PACKS = {"2S_empty": (6.0, 0.6), "4S_full": (16.8, 1.0), "6S_full": (25.2, 1.5)}
SPIKES = [0, 35, 40]          # open-circuit spike volts; 0 = none
V5_LO, V5_HI = 4.75, 5.25
VDD_LO, VDD_HI = 3.3 * 0.97, 3.3 * 1.03
VIN_ABS = 38.0
# Samsung CL31A226KAHNNN DC bias (V, uF), 25 degC, 0.5 Vrms: weblib.samsungsem.com, read 11 Dec 2026
CAP_BIAS = [(0, 22.30), (1, 22.38), (2, 20.78), (3, 18.45), (4, 16.04), (5, 13.84), (5.48, 12.89), (6, 11.91),
            (8, 9.04), (10, 7.06)]
VSET_MAX = 1.015 * (1 + 100e3 * 1.01 / (24.9e3 * 0.99))     # VFB max, RFBT +1 %, RFBB -1 %


def cap_at(v):
    for (v0, c0), (v1, c1) in zip(CAP_BIAS, CAP_BIAS[1:]):
        if v0 <= v <= v1:
            return (c0 + (c1 - c0) * (v - v0) / (v1 - v0)) * 1e-6
    raise ValueError(v)


COUT_N, COUT_TOL, COUT_TEMP = 5, 0.90, 0.90                  # TEMP is ASSUMED (X5R class allows -15 %)
COUT_EACH_EFF = cap_at(VSET_MAX) * COUT_TOL * COUT_TEMP
COUT_EFF = COUT_N * COUT_EACH_EFF
COUT_DERATE = COUT_EACH_EFF / 22e-6
FSW_MIN, L_OUT, IOUT_MAX, STEP_A = 1.2e6, 3.3e-6, 3.0, 2.0
VSET_MIN = 0.985 * (1 + 100e3 * 0.99 / (24.9e3 * 1.01))     # VFB min, RFBT -1 %, RFBB +1 %


def eq6_min_cout(vin: float) -> float:
    """TI SNVSAN3F Eq. 6 (checked: reproduces the datasheet's 52 uF for its 400 kHz example)."""
    d = 5.0 / vin
    k = (vin - 5.0) * d / (L_OUT * FSW_MIN * IOUT_MAX)       # ripple fraction of the 3 A device rating
    dv = VSET_MIN - V5_LO
    return STEP_A / (FSW_MIN * dv * k) * ((1 - d) * (1 + k) + k * k / 12 * (2 - d))


def netlist(vbus: float, sag: float, spike: float) -> str:
    # Regulation cases (spike == 0): pack + 30 mOhm (ASSUMED pack IR + bus) with a 1 ms punch ramp.
    # Surge cases (spike > 0): the FC pad is driven by an open-circuit spike behind 0.5 ohm
    # (ASSUMED ESC braking event), with the pack held at its full-charge voltage.
    if spike:
        src = (f"Vbus bus 0 PWL(0 {vbus} 15m {vbus} 15.001m {spike} 15.021m {spike} 15.03m {vbus} 30m {vbus})\n"
               "Rsrc bus esc 0.5")
    else:
        src = (f"Vbus bus0 0 DC {vbus}\n"
               f"Bsag bus0 bus V = -{sag} * min(1, max(0, (time - 5m) / 1m)) * ((time < 8m) ? 1 : max(0, 1 - (time - 8m) / 1m))\n"
               "Rsrc bus esc 0.03")
    return f"""* Board C BEC. Bus {vbus} V, punch sag {sag} V, spike {spike} V. ESTIMATED.
{src}
Rh esc h1 0.05
Lh h1 vin 200n
Dtvs 0 vin dtvs
.model dtvs D(BV=31.1 IBV=1m RS=1.08)
Cin vin 0 4.7u IC={vbus}
* Buck: regulated 5.00 V, falls into dropout when Vin is low; smooth UVLO at 4.2 V.
Bbk bk_i 0 V = min(5.00, max(V(vin) - 0.25, 0)) * 0.5 * (1 + tanh((V(vin) - 4.2) / 0.05))
Lbk bk_i bk_o 1u
Rbk bk_o v5 0.02
Bin vin 0 I = (V(v5) * I(Vsense5)) / (0.9 * max(V(vin), 3.0))
Cout v5 0 {COUT_EFF * 1e6:.1f}u IC=5.0
Vsense5 v5 v5l DC 0
Vlvl lvl 0 PWL(0 0.5 10m 0.5 10.01m 2.0 30m 2.0)
Bload v5l 0 I = V(lvl) * 0.5 * (1 + tanh((V(v5l) - 1.0) / 0.1)) + I(Vsns3)
* 3.3 V LDO from 5 V.
Bldo ldo_i 0 V = min(3.30, max(V(v5l) - 0.47 * 0.3, 0))
Rldo ldo_i ldo_o 0.05
Vsns3 v5l ldo_in DC 0
Rtie ldo_in ldo_o 1e9
Cvdd ldo_o 0 10u IC=3.3
Ifc ldo_o 0 0.3
.options method=gear reltol=1e-4
.control
set wr_vecnames
set wr_singlescale
set noaskquit
tran {STEP} {STOP} 0 {STEP} uic
wrdata trace.txt v(vin) v(v5) v(ldo_o)
quit
.endc
.end
"""


def run_one(pack: str, spike: float):
    vbus, sag = PACKS[pack]
    name = f"{pack}-spike{int(spike)}"
    d = EVIDENCE / "cases" / name
    run_case(d, netlist(vbus, sag, spike))
    h, rows = read_trace(d)
    t = column(h, rows, "time")
    if t[-1] < 0.999 * STOP:  # LESSONS.md L9
        raise RuntimeError(f"{name}: trace stops at {t[-1]*1e3:.3f} ms of {STOP*1e3:.0f} ms")
    vin, v5, vdd = column(h, rows, "v(vin)"), column(h, rows, "v(v5)"), column(h, rows, "v(ldo_o)")
    after = [i for i, tt in enumerate(t) if tt > 2e-3]
    r = {"case": name, "pack": pack, "spike_v": spike,
         "vin_max": round(max(vin[i] for i in after), 3),
         "v5_min": round(min(v5[i] for i in after), 4), "v5_max": round(max(v5[i] for i in after), 4),
         "vdd_min": round(min(vdd[i] for i in after), 4), "vdd_max": round(max(vdd[i] for i in after), 4)}
    fails = []
    if r["v5_min"] < V5_LO or r["v5_max"] > V5_HI: fails.append("v5")
    if r["vdd_min"] < VDD_LO or r["vdd_max"] > VDD_HI: fails.append("vdd")
    if spike <= 35 and r["vin_max"] > VIN_ABS: fails.append("vin_abs")
    r["verdict"] = "PASS" if not fails else "FAIL:" + "+".join(fails)
    if spike > 35:
        r["verdict"] += " (beyond requirement; info)"
    return r


def run_all():
    res = [run_one(p, s) for p in PACKS for s in SPIKES if s == 0 or p != "2S_empty"]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with open(EVIDENCE / "results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
    return res


if __name__ == "__main__":
    if "--verify" in sys.argv:
        saved = list(csv.DictReader(open(EVIDENCE / "results.csv")))
        new = run_all()
        bad = [n["case"] for s, n in zip(saved, new)
               if any(abs(float(s[k]) - n[k]) > 1e-3 for k in ("vin_max", "v5_min", "v5_max", "vdd_min"))]
        print("verify:", "ok" if not bad else f"mismatch {bad}")
        sys.exit(1 if bad else 0)
    worst = max((eq6_min_cout(v), v) for v in (6.0, 7.4, 12.0, 16.8, 21.0, 25.2))
    eq6 = "PASS" if COUT_EFF >= worst[0] else "FAIL"
    print(f"TI Eq. 6: need {worst[0]*1e6:.1f} uF effective (worst at {worst[1]} V, setpoint {VSET_MIN:.3f} V); "
          f"board has {COUT_EFF*1e6:.1f} uF ({COUT_N} x {COUT_EACH_EFF*1e6:.2f} uF: Samsung bias curve at {VSET_MAX:.2f} V "
          f"x {COUT_TOL} tolerance x {COUT_TEMP} temperature)  {eq6}")
    (EVIDENCE / "eq6.txt").write_text(f"need_uF {worst[0]*1e6:.2f} at_vin {worst[1]} have_uF {COUT_EFF*1e6:.2f} {eq6}\n")
    if eq6 != "PASS":
        sys.exit(1)
    for r in run_all():
        print(f"{r['case']:18} vin_max {r['vin_max']:7.3f}  v5 {r['v5_min']:.3f}-{r['v5_max']:.3f}  "
              f"vdd {r['vdd_min']:.3f}-{r['vdd_max']:.3f}  {r['verdict']}")
