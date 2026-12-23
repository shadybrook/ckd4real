"""Board B (1S whoop) power-path envelope: cell -> ideal diode -> reservoir -> LDO -> 3.3 V.

    python3 model/one_s_power.py            # run the sweep, write evidence
    python3 model/one_s_power.py --verify   # re-run and compare with saved results

Behavioral ngspice, ESTIMATED. Not a vendor macromodel, not a cell test.

Assumptions (printed into every netlist):
- Cell: OCV source plus 45 mOhm internal resistance and 20 mOhm of lead and
  BT2.0 connector (ASSUMED, typical 300-450 mAh 1S high-rate cell). 2 uH lead inductance.
- Motors: the ESC draws its current straight from the cell. The FC sees only the sag.
  Hover 4 A total; punch 12 A total (4 x 1102-class motors, ASSUMED) with a 1 ms rise.
- Bounce: the battery path opens (100 ohm) for 1 ms (connector or solder-joint
  bounce in a crash), the ride-through case for the reservoir.
- Isolator: LM66100 (shared-core part), 79 mOhm on, blocks reverse current.
- LDO: TLV75733P-class, 3.30 V target, 0.23 ohm dropout slope (230 mV at 1 A, datasheet max class).
- FC load: 250 mA (F722 at 216 MHz, IMU, flash, 3.3 V ELRS receiver), plus a 50 mA step
  at 5 ms. VTX takes the cell directly and is not on this rail.

Gates (from docs/requirements.json and this file):
- HOVER: VDD >= 3.00 V with OCV 3.30 V (locked core_rail_min_v_at_cell_3v3).
- PUNCH: VDD >= 2.50 V with OCV >= 3.30 V. ICM-42688-P min 1.71 V and STM32F7 BOR
  levels sit below this; 2.5 V keeps the ADC reference and gyro inside their specs.
- BOUNCE: VDD >= 2.50 V through the 2 ms open, which sizes the reservoir.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simharness import column, read_trace, run_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "board-b" / "one-s-power"
STOP = 0.040
STEP = 2e-6
OCVS = [4.35, 3.80, 3.50, 3.30, 3.00]
LOADS = ["hover", "punch", "bounce"]
RESERVOIRS_UF = [22, 47, 100, 220]
ARCHS = ["ldo", "buckboost"]
HOVER_MIN, PUNCH_MIN, BOUNCE_MIN = 3.00, 2.50, 2.50


def netlist(ocv: float, load: str, cres_uf: float, arch: str = "ldo") -> str:
    motor = {"hover": "PWL(0 0 1m 4 40m 4)",
             "punch": "PWL(0 0 1m 4 10m 4 11m 12 40m 12)",
             "bounce": "PWL(0 0 1m 4 40m 4)"}[load]
    ctl = "PWL(0 1 20m 1 20.01m 0 21m 0 21.01m 1 40m 1)" if load == "bounce" else "DC 1"
    if arch == "ldo":
        reg = """* LDO: regulated source behind the dropout slope; input current equals output current + 50 uA.
Bldo ldo_i 0 V = min(3.30, max(V(res), 0))
Rdo ldo_i ldo_o 0.23
Vsns ldo_o vdd DC 0
Bq res 0 I = I(Vsns) + 50u"""
    else:
        reg = """* Buck-boost (TPS63802 class): 3.30 V while Vin > 1.8 V (smooth UVLO), 90% efficiency, 30 mOhm output.
Bbb bb_i 0 V = 3.30 * 0.5 * (1 + tanh((V(res) - 1.80) / 0.03))
Rbb bb_i bb_o 0.03
Vsns bb_o vdd DC 0
Bq res 0 I = (V(vdd) * I(Vsns)) / (0.9 * max(V(res), 1.0)) + 15u"""
    return f"""* Board B 1S power path ({arch}). OCV {ocv} V, load {load}, reservoir {cres_uf} uF. ESTIMATED.
* Cell 45 mOhm + 20 mOhm lead/connector, 2 uH. LM66100 79 mOhm. LDO 0.23 ohm slope. FC 250 mA + 50 mA step.
Vocv cell 0 DC {ocv}
Rint cell n1 0.065
Lw n1 bat 2u
Imotor bat 0 {motor}
* Bounce: battery path opens (100 ohm) for 1 ms starting at 20 ms.
Vctl ctl 0 {ctl}
Ssw bat fc ctl 0 swpath
.model swpath sw vt=0.5 vh=0.1 ron=1m roff=100
Cin fc 0 10u
* LM66100 ideal diode: conducts forward only.
Sdio fc res fc res swdio
.model swdio sw vt=0.004 vh=0.002 ron=0.079 roff=1e6
Cres res 0 {cres_uf}u IC={min(ocv, 3.3) - 0.05}
{reg}
Cout vdd 0 10u IC=3.2
Vfcl lvl 0 PWL(0 0.25 5m 0.25 5.01m 0.30 40m 0.30)
* FC load: set current while VDD is up, fading to zero as VDD collapses (no negative rails).
Bfc vdd 0 I = V(lvl) * 0.5 * (1 + tanh((V(vdd) - 1.2) / 0.1))
.options method=gear reltol=1e-4
.control
set wr_vecnames
set wr_singlescale
set noaskquit
tran {STEP} {STOP} 0 {STEP} uic
wrdata trace.txt v(vdd) v(res) v(bat)
quit
.endc
.end
"""


def run_one(ocv, load, cres, arch):
    name = f"{arch}-ocv{ocv:.2f}-{load}-c{cres}"
    d = EVIDENCE / "cases" / name
    run_case(d, netlist(ocv, load, cres, arch))
    h, rows = read_trace(d)
    t, vdd = column(h, rows, "time"), column(h, rows, "v(vdd)")
    if t[-1] < 0.999 * STOP:  # LESSONS.md L9: a truncated run is not a result
        raise RuntimeError(f"{name}: trace stops at {t[-1]*1e3:.3f} ms of {STOP*1e3:.0f} ms")
    settled = [v for tt, v in zip(t, vdd) if tt > 2e-3]
    drop = [tt for tt, v in zip(t, vdd) if tt > 20e-3 and v < 3.0]
    holdup_ms = round((drop[0] - 20e-3) * 1e3, 3) if drop else None  # None: rail never left 3.0 V
    return {"case": name, "arch": arch, "ocv": ocv, "load": load, "reservoir_uF": cres,
            "vdd_min": round(min(settled), 4), "res_min": round(min(v for tt, v in zip(t, column(h, rows, "v(res)")) if tt > 2e-3), 4), "vdd_end": round(vdd[-1], 4), "holdup_ms_above_3v0": holdup_ms}


def judge(r):
    lim = {"hover": HOVER_MIN if r["ocv"] >= 3.30 else None,
           "punch": PUNCH_MIN if r["ocv"] >= 3.30 else None,
           "bounce": BOUNCE_MIN if r["ocv"] >= 3.30 else None}[r["load"]]
    r["limit"] = lim
    r["verdict"] = "n/a (below 3.30 V OCV)" if lim is None else ("PASS" if r["vdd_min"] >= lim else "FAIL")
    return r


def run_all():
    results = [judge(run_one(o, l, c, a)) for a in ARCHS for o in OCVS for l in LOADS for c in RESERVOIRS_UF]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with open(EVIDENCE / "results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    return results


def summary(results):
    lines = []
    for a in ARCHS:
        for c in RESERVOIRS_UF:
            sub = [r for r in results if r["arch"] == a and r["reservoir_uF"] == c and r["limit"] is not None]
            fails = [r["case"].split("-", 1)[1] for r in sub if r["verdict"] == "FAIL"]
            lines.append(f"{a:9} reservoir {c:>3} uF: {len(sub) - len(fails)}/{len(sub)} gated cases pass" + (f"; fails {fails}" if fails else ""))
    return lines


if __name__ == "__main__":
    if "--verify" in sys.argv:
        saved = list(csv.DictReader(open(EVIDENCE / "results.csv")))
        new = run_all()
        bad = [n["case"] for s, n in zip(saved, new) if abs(float(s["vdd_min"]) - n["vdd_min"]) > 1e-3]
        print("verify:", "ok" if not bad else f"mismatch {bad}")
        sys.exit(1 if bad else 0)
    res = run_all()
    for line in summary(res):
        print(line)
    json.dump({"summary": summary(res)}, open(EVIDENCE / "summary.json", "w"), indent=2)
