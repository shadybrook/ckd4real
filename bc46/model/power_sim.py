"""BC46 stage 3: ngspice transient of the power input, 5 V buck, 3.3 V rails and one ESC gate-drive supply.

    python3 bc46/model/power_sim.py            # run all cases, write evidence, exit 1 on FAIL
    python3 bc46/model/power_sim.py --verify   # re-run and compare with the saved results

Behavioral ngspice, ESTIMATED, built the same way as Board C's model/bec_6s.py. Not vendor macromodels.
Values come from the netlist where they are parts (capacitor counts, resistors, regulators) and are
derated as stated; ASSUME marks estimates.

Circuit:
  pack (+ 30 mOhm) -> 50 mOhm / 200 nH leads -> VBAT_IN -> 0.25 mOhm shunt -> VBAT
  VBAT: SMBJ18A (VBR 20.0-22.1 V at 1 mA, 29.2 V at 20.6 A -> RS 0.34 ohm; worst-case high BV 22.1 V),
        10 x 10 uF 50 V 1206 (ASSUME 4 uF effective each at 17 V) + 12 x 100 nF 50 V.
  ESC gate supply (one of four): VBAT -R (netlist, 47 ohm)- VDRV, BZT52C18S (16.8-19.1 V at 5 mA, Zzt 45 ohm; worst high 19.1),
        10 uF 25 V 0805 + 1 uF 25 V 0402 (ASSUME 3.0 + 0.3 uF effective at 17 V), 2.6 mA driver load.
  Buck: LMR33630 behavioral (5.00 V, 90 %), dropout Vin - 0.25 V, 1 uH effective control inductance,
        3 x 22 uF 25 V 1206: Samsung CL31A226KAHNNNE DC-bias curve at 5.17 V x 0.9 tol x 0.9 temp (Board C).
  LDOs: TLV75533 in WSON-6 for 3V3, 3V3_ESC, 3V3_VTX and 3V3_RF (238 mV max at 500 mA -> 0.48 ohm),
        LDO_IN = V5 or VBUS through B5819W (ASSUME diode model Vf 0.30 V at 0.1 A, 0.45 V at 0.5 A).

Load events (worst case, model/power_tree.py loads):
  t = 10 ms  VTX on: SE5004L 0 -> 0.80 A on V5 and RTC6705 0.11 A on 3V3_VTX (pit mode exit)
  t >= 12 ms Wi-Fi TX bursts on 3V3_RF: 0.335 A for 1 ms every 4 ms. Kept on battery as margin for an
             accidental Wi-Fi start; the board has no Wi-Fi antenna and ELRS runs with Wi-Fi off, so the
             USB-only case has none.
  t = 20 ms  ESC punch sag on the pack (regulation cases) or braking spike (surge cases)
Base loads: camera 0.2 A + accessories 0.5 A + LED on V5; 3V3 0.141 A; 3V3_ESC 0.08 A; 3V3_RF 0.07 A.

Gates (PLAN.md section 2: 2-4S, survives 30 V braking spikes):
  V5 4.75-5.25 V and every 3.3 V rail 3.3 V +-3 % after 2 ms, in regulation cases
  VBAT peak <= 30 V (SiZ340DT VDS) for spikes up to 30 V; buck VIN < 38 V
  VDRV (gate voltage) <= 20 V (SiZ340DT VGS) and <= 25 V (FD6288 VCC) for spikes up to 30 V
  USB-only: 3V3 and 3V3_RF in band at VBUS 4.40 V (Wi-Fi off)
Spikes above 30 V are run for information only.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simharness import assert_valid, column, read_trace, run_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "power-sim"
STOP, STEP = 0.030, 0.5e-6
PACKS = {"2S_empty": (6.0, 0.6), "4S_full": (16.8, 1.0), "4S_LiHV": (17.4, 1.0)}
SPIKES = [0, 25, 30, 35]
V5_LO, V5_HI = 4.75, 5.25
R_LO, R_HI = 3.3 * 0.97, 3.3 * 1.03
CAP_BIAS = [(0, 22.30), (1, 22.38), (2, 20.78), (3, 18.45), (4, 16.04), (5, 13.84), (5.48, 12.89), (6, 11.91),
            (8, 9.04), (10, 7.06)]          # Samsung CL31A226KAHNNN, weblib.samsungsem.com (Board C, 11 Dec 2026)
VSET_MAX = 1.015 * (1 + 100e3 * 1.01 / (24.9e3 * 0.99))


def cap_at(v):
    for (v0, c0), (v1, c1) in zip(CAP_BIAS, CAP_BIAS[1:]):
        if v0 <= v <= v1:
            return (c0 + (c1 - c0) * (v - v0) / (v1 - v0)) * 1e-6
    raise ValueError(v)


def counts():
    sys.path.insert(0, str(ROOT / "gen"))
    import bc46
    def n(net, value):
        return sum(1 for p in bc46.PARTS if p["bom"] and p["value"] == value and p["ref"].startswith("C")
                   and set(p["nets"].values()) == {net, "GND"})
    return {"v5_22u": n("V5", "22uF 25V"), "vbat_10u": n("VBAT", "10uF 50V"), "vbat_100n": n("VBAT", "100nF 50V"),
            "vdrv_10u": n("E1_VDRV", "10uF 25V"), "vdrv_1u": n("E1_VDRV", "1uF"),
            "r_vdrv": next(float(p["value"].split("R")[0]) for p in bc46.PARTS
                           if p["ref"].startswith("R") and set(p["nets"].values()) == {"VBAT", "E1_VDRV"})}


C = counts()
COUT = C["v5_22u"] * cap_at(VSET_MAX) * 0.9 * 0.9
CBAT = C["vbat_10u"] * 4.0e-6 + C["vbat_100n"] * 80e-9
CDRV = C["vdrv_10u"] * 3.0e-6 + C["vdrv_1u"] * 0.3e-6


FSW_MIN, L_OUT, IOUT_MAX = 1.2e6, 3.3e-6, 3.0
STEP_A = 0.80 + 0.11 + 0.335      # VTX on (SE5004L max + RTC6705) with an accidental Wi-Fi burst: kept as margin
VSET_MIN = 0.985 * (1 + 100e3 * 0.99 / (24.9e3 * 1.01))


def eq6_min_cout(vin):
    """TI SNVSAN3F Eq. 6, as Board C's bec_6s.py (reproduces the datasheet's 52 uF example)."""
    d = 5.0 / vin
    k = (vin - 5.0) * d / (L_OUT * FSW_MIN * IOUT_MAX)
    dv = VSET_MIN - V5_LO
    return STEP_A / (FSW_MIN * dv * k) * ((1 - d) * (1 + k) + k * k / 12 * (2 - d))


def netlist(vbus: float, sag: float, spike: float, usb_only: bool = False) -> str:
    if usb_only:
        src = "Vbus bus 0 DC 0\nRsrc bus pack 1"
    elif spike:
        src = (f"Vbus bus 0 PWL(0 {vbus} 20m {vbus} 20.001m {spike} 20.021m {spike} 20.03m {vbus} 30m {vbus})\n"
               "Rsrc bus pack 0.5")
    else:
        src = (f"Vbus bus0 0 DC {vbus}\n"
               f"Bsag bus0 bus V = -{sag} * min(1, max(0, (time - 20m) / 1m)) * ((time < 23m) ? 1 : max(0, 1 - (time - 23m) / 1m))\n"
               "Rsrc bus pack 0.03")
    vusb = "4.40" if usb_only else "0"
    v5ic = 0 if usb_only else 5.0
    return f"""* BC46 power. pack {vbus} V sag {sag} V spike {spike} V usb_only {usb_only}. ESTIMATED.
{src}
Rlead pack l1 0.05
Llead l1 vbat_in 200n
Rshunt vbat_in vbat 0.25m
Dtvs 0 vbat dtvs
.model dtvs D(BV=22.1 IBV=1m RS=0.34)
Cbat vbat 0 {CBAT*1e6:.2f}u IC={0 if usb_only else vbus}
* ESC gate supply (one of four)
Rdrv vbat vdrv {C["r_vdrv"]:g}
Dz 0 vdrv dz18
.model dz18 D(BV=19.1 IBV=5m RS=45)
Cdrv vdrv 0 {CDRV*1e6:.2f}u IC={0 if usb_only else vbus}
Idrv vdrv 0 2.6m
* 5 V buck (behavioral)
Bbk bk_i 0 V = min(5.00, max(V(vbat) - 0.25, 0)) * 0.5 * (1 + tanh((V(vbat) - 4.2) / 0.05))
Lbk bk_i bk_o 1u
Rbk bk_o v5 0.02
Bin vbat 0 I = (V(v5) * I(Vs5)) / (0.9 * max(V(vbat), 3.0))
Cout v5 0 {COUT*1e6:.2f}u IC={v5ic}
Vs5 v5 v5l DC 0
Rleak5 v5l 0 1k
Ipa v5l 0 PWL(0 0 10m 0 10.01m {0 if usb_only else 0.80} 30m {0 if usb_only else 0.80})
Ibase5 v5l 0 {0 if usb_only else 0.715}
* LDO_IN diode OR: V5 and USB VBUS
Vusb usb 0 DC {vusb}
Dor1 v5l ldo_in dsch
Dor2 usb ldo_in dsch
.model dsch D(IS=1.5u N=1.30 RS=0.12)
Cldoin ldo_in 0 1u IC={4.0 if usb_only else 4.6}
Rldoin ldo_in 0 10k
* TLV75533 3V3 (FC) from LDO_IN
Bfc fc_i 0 V = min(3.30, max(V(ldo_in) - 0.48 * I(Vfc), 0))
Vfc fc_i fc DC 0
Cfc fc 0 6u IC=3.3
Ifc fc 0 0.141
Bfcin ldo_in 0 I = I(Vfc)
* TLV75533 3V3_RF from LDO_IN, Wi-Fi bursts
Brf rf_i 0 V = min(3.30, max(V(ldo_in) - 0.48 * I(Vrf), 0))
Vrf rf_i rf DC 0
Crf rf 0 12u IC=3.3
Irf0 rf 0 0.07
Iwifi rf 0 PULSE(0 {0 if usb_only else 0.335} 12m 2u 2u 1m 4m)
Brfin ldo_in 0 I = I(Vrf)
* TLV75533 3V3_ESC and 3V3_VTX from V5
Besc esc_i 0 V = min(3.30, max(V(v5l) - 0.48 * I(Vesc), 0))
Vesc esc_i esc DC 0
Cesc esc 0 6u IC=3.3
Iesc esc 0 {0 if usb_only else 0.08}
Bescin v5l 0 I = I(Vesc)
Bvtx vtx_i 0 V = min(3.30, max(V(v5l) - 0.48 * I(Vvtx), 0))
Vvtx vtx_i vtx DC 0
Cvtx vtx 0 10u IC=3.3
Ivtx vtx 0 PWL(0 0 10m 0 10.01m {0 if usb_only else 0.11} 30m {0 if usb_only else 0.11})
Bvtxin v5l 0 I = I(Vvtx)
.options method=gear reltol=1e-4 itl4=100
.control
set wr_vecnames
set wr_singlescale
set noaskquit
tran {STEP} {STOP} 0 {STEP} uic
wrdata trace.txt v(vbat) v(vdrv) v(v5) v(fc) v(rf) v(esc) v(vtx) v(ldo_in)
quit
.endc
.end
"""


def run_one(pack, spike, usb_only=False):
    vbus, sag = PACKS[pack] if pack in PACKS else (0, 0)
    name = "usb_only" if usb_only else f"{pack}-spike{spike}"
    d = EVIDENCE / "cases" / name
    run_case(d, netlist(vbus, sag, spike, usb_only))
    h, rows = read_trace(d)
    assert_valid(d, rows, STOP, STEP)
    t = column(h, rows, "time")
    after = [i for i, tt in enumerate(t) if tt > 2e-3]
    g = {k: column(h, rows, "v(%s)" % k) for k in ("vbat", "vdrv", "v5", "fc", "rf", "esc", "vtx", "ldo_in")}
    mx = lambda k: round(max(g[k][i] for i in after), 3)
    mn = lambda k: round(min(g[k][i] for i in after), 3)
    r = {"case": name, "spike_v": spike, "vbat_max": mx("vbat"), "vdrv_min": mn("vdrv"), "vdrv_max": mx("vdrv"),
         "v5_min": mn("v5"), "v5_max": mx("v5"), "fc_min": mn("fc"), "rf_min": mn("rf"), "esc_min": mn("esc"),
         "vtx_min": mn("vtx"), "ldo_in_min": mn("ldo_in")}
    fails = []
    if usb_only:
        if r["fc_min"] < R_LO: fails.append("3v3")
        if r["rf_min"] < R_LO: fails.append("3v3_rf")
    else:
        if spike == 0:
            if r["v5_min"] < V5_LO or r["v5_max"] > V5_HI: fails.append("v5")
            for k in ("fc", "rf", "esc", "vtx"):
                if r[k + "_min"] < R_LO: fails.append(k)
        if spike <= 30:
            if r["vbat_max"] > 30.0: fails.append("vbat>30V")
            if r["vdrv_max"] > 20.0: fails.append("vgs>20V")
            if r["vbat_max"] > 38.0: fails.append("buck_vin")
    r["verdict"] = "PASS" if not fails else "FAIL:" + "+".join(fails)
    if spike > 30:
        r["verdict"] += " (info: above the 30 V requirement)"
    return r


def run_all():
    res = [run_one(p, s) for p in PACKS for s in SPIKES if s == 0 or p != "2S_empty"]
    res.append(run_one("usb", 0, usb_only=True))
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with open(EVIDENCE / "results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0].keys()))
        w.writeheader()
        w.writerows(res)
    return res


if __name__ == "__main__":
    print("caps from netlist:", C, "| V5 %.1f uF eff, VBAT %.1f uF eff, VDRV %.1f uF eff" % (COUT * 1e6, CBAT * 1e6, CDRV * 1e6))
    worst = max((eq6_min_cout(v), v) for v in (6.0, 7.4, 12.0, 16.8, 17.4))
    eq6 = "PASS" if COUT >= worst[0] else "FAIL"
    print("TI Eq. 6: %.2f A step needs %.1f uF effective (worst at %.1f V); board has %.1f uF  %s"
          % (STEP_A, worst[0] * 1e6, worst[1], COUT * 1e6, eq6))
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "eq6.txt").write_text("step_A %.3f need_uF %.2f at_vin %.1f have_uF %.2f %s\n"
                                      % (STEP_A, worst[0] * 1e6, worst[1], COUT * 1e6, eq6))
    if "--verify" in sys.argv:
        saved = list(csv.DictReader(open(EVIDENCE / "results.csv")))
        new = run_all()
        bad = [n["case"] for s, n in zip(saved, new) if any(abs(float(s[k]) - n[k]) > 1e-3 for k in ("vbat_max", "v5_min", "vdrv_max"))]
        print("verify:", "ok" if not bad else "mismatch %s" % bad)
        sys.exit(1 if bad else 0)
    res = run_all()
    for r in res:
        print("%-18s vbat_max %6.2f  vdrv %5.2f-%5.2f  v5 %.3f-%.3f  3v3 %.3f rf %.3f esc %.3f vtx %.3f  %s" %
              (r["case"], r["vbat_max"], r["vdrv_min"], r["vdrv_max"], r["v5_min"], r["v5_max"], r["fc_min"],
               r["rf_min"], r["esc_min"], r["vtx_min"], r["verdict"]))
    bad = [r for r in res if r["verdict"].startswith("FAIL") and "info" not in r["verdict"]]
    print("power_sim:", "PASS" if not bad and eq6 == "PASS" else "FAIL")
    sys.exit(1 if bad or eq6 != "PASS" else 0)
