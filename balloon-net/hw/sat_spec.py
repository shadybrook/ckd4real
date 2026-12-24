"""balloon-net S1: Iridium power board, a small add-on that turns an L1 into a satellite balloon.

The L1 board is left exactly as it is. S1 sits next to it (both under the Mylar heat shield) and:
  - charges a 1S LiPo from the solar panel (TP4056 linear charger, NTC charge inhibit below ~0 C),
  - feeds that LiPo to the L1's B+/B- pads in place of the 2x AAA primaries,
  - switches a 5 V / 500 mA boost (AO3401A high-side switch + MT3608) for a RockBLOCK 9603 when the
    L1 asks for it on its SCL pad (used as a GPIO), and
  - passes the L1's debug UART (PA9/PA10, J4 pins 5/6) to the RockBLOCK through 1k series resistors,
    so an unpowered modem is not back-fed through its RX pin.

Wiring S1 -> L1:  B+ -> B+,  B- -> B-,  TX -> J4.5 (DBG_TX),  RX -> J4.6 (DBG_RX),  EN -> SCL pad (TP17),  G -> GND.
Solar panel goes to S1's S+/S- (leave the L1's own S+/S- empty). RockBLOCK: 10-way PicoBlade cable to J2.

    python3 hw/sat_spec.py      # -> hw/out-s1/netlist.json;  python3 hw/build.py S1 builds the board

Pin numbers: TP4056-42-ESOP8 and MT3608 from KiCad's own symbols; RockBLOCK 9603 pinout from Ground Control's
"Connectors and Wiring" page (1 RXD, 2 CTS, 3 RTS, 4 NetAv, 5 RI, 6 TXD, 7 OnOff, 8 5V In, 9 Li-Ion, 10 GND).
Items marked VERIFY in BOM notes must be checked before ordering.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out-s1")
W, H = 40.0, 29.0

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
PAD2 = "TestPoint:TestPoint_Pad_2.0x2.0mm"

PARTS = []


def part(ref, fp, value, x, y, rot=0, pins=None, mpn="", lcsc="", note="", bom=True, mfr=""):
    PARTS.append(dict(ref=ref, fp=fp, value=value, x=x, y=y, rot=rot, pins=pins or {}, mpn=mpn,
                      lcsc=lcsc, note=note, bom=bom, mfr=mfr))


def pad(ref, net, x, y, label):
    part(ref, PAD2, label, x, y, 0, {"1": net}, bom=False)


# ------------------------------------------------------------------ wire pads (left edge)
pad("TP1", "VSOL", 2.6, 3.0, "S+")        # solar panel, 5-6 V class (Voc <= 8 V)
pad("TP2", "GND", 2.6, 6.3, "S-")
pad("TP3", "VBAT", 2.6, 9.6, "B+")        # -> L1 B+
pad("TP4", "GND", 2.6, 12.9, "B-")        # -> L1 B-
pad("TP5", "MCU_TX", 2.6, 16.2, "TX")     # <- L1 J4 pin 5 (DBG_TX, PA9)
pad("TP6", "MCU_RX", 2.6, 19.5, "RX")     # -> L1 J4 pin 6 (DBG_RX, PA10)
pad("TP7", "SAT_EN", 2.6, 22.8, "EN")     # <- L1 SCL pad (TP17), high = modem powered
pad("TP8", "GND", 2.6, 26.1, "G")

# ------------------------------------------------------------------ solar LiPo charger
part("U1", "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm", "TP4056", 13.0, 7.0, 0, {
    "1": "TEMP", "2": "PROG", "3": "GND", "4": "VSOL", "5": "VBAT", "8": "VSOL", "9": "GND",
    # 6 STDBY, 7 CHRG: open drain status, unused (no LEDs: every mA counts at night)
}, mpn="TP4056-42-ESOP8", mfr="TOPPOWER", lcsc="C16581",
    note="linear charger, 4.2 V; no MPPT: the panel sags to ~4.3 V while charging (fine for a first spin)")
part("C1", C0805, "10uF", 8.8, 11.6, 0, {"1": "VSOL", "2": "GND"}, mpn="CL21A106KAYNNNE", mfr="Samsung")
part("R2", R0603, "4.7k", 16.8, 1.7, 0, {"1": "PROG", "2": "GND"}, mpn="0603WAF4701T5E", mfr="UNI-ROYAL",
     note="charge current 1200/R = 255 mA (a 1 W panel gives ~170 mA, so the panel is the limit)")
part("R1", R0603, "8.2k", 9.0, 1.7, 0, {"1": "VSOL", "2": "TEMP"}, mpn="0603WAF8201T5E", mfr="UNI-ROYAL",
     note="TEMP window 45-80 % of VCC: with a 10k B3950 NTC, charging stops below ~0 C and above ~35 C (VERIFY)")
part("TH1", R0603, "NTC 10k", 12.9, 1.7, 0, {"1": "TEMP", "2": "GND"}, mpn="NCP18XH103F03RB", mfr="Murata",
     note="keep the LiPo taped over this corner of the board, both under the heat shield")
part("C2", C0805, "10uF", 19.6, 9.0, 90, {"1": "VBAT", "2": "GND"}, mpn="CL21A106KAYNNNE", mfr="Samsung")
part("J1", "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal", "LiPo", 12.0, 23.4, 0,
     {"1": "VBAT", "2": "GND"}, mpn="S2B-PH-SM4-TB(LF)(SN)", mfr="JST",
     note="VERIFY your pack's polarity: JST PH packs are wired both ways round. Use a protected cell")

# ------------------------------------------------------------------ 5 V boost for the RockBLOCK
# High-side switch on the boost input: an MT3608 that is merely disabled still passes VBAT - 0.4 V
# through L2 and D1, which would keep a RockBLOCK (3.0 V minimum) half alive. So cut its input instead.
part("Q1", SOT23, "AO3401A", 12.5, 15.4, 0, {"1": "SW_G", "2": "VBAT", "3": "VBST"}, mpn="AO3401A", mfr="AOS",
     note="boost input switch, on when SW_G is pulled low")
part("R3", R0603, "100k", 8.8, 15.4, 90, {"1": "VBAT", "2": "SW_G"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL")
part("Q2", SOT23, "AO3400A", 17.0, 15.4, 0, {"1": "SAT_EN", "2": "GND", "3": "SW_G"}, mpn="AO3400A", mfr="AOS")
part("R4", R0603, "100k", 17.0, 12.0, 0, {"1": "SAT_EN", "2": "GND"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL",
     note="the L1 has a 4.7k pull-up on SCL (R11): drive SCL low at boot, or leave R11 off Iridium builds")
part("C3", C0805, "22uF", 22.6, 5.0, 90, {"1": "VBST", "2": "GND"}, mpn="CL21A226MAQNNNE", mfr="Samsung")
part("U2", "Package_TO_SOT_SMD:SOT-23-6", "MT3608", 26.0, 5.0, 0, {
    "1": "SW", "2": "GND", "3": "FB", "4": "VBST", "5": "VBST"}, mpn="MT3608", mfr="Aerosemi", lcsc="C84817",
    note="2 A switch, 1.2 MHz; 3.0-4.2 V in -> 5.1 V at 0.5 A draws ~0.9 A from the LiPo (lcsc VERIFY)")
part("L2", "Inductor_SMD:L_Taiyo-Yuden_NR-40xx", "4.7uH", 26.0, 11.2, 0, {"1": "VBST", "2": "SW"},
     mpn="NR4018T4R7M", mfr="Taiyo Yuden", note="saturation current must exceed ~1.4 A (VERIFY the exact part)")
part("D1", "Diode_SMD:D_SMA", "SS34", 31.6, 11.2, 90, {"1": "+5V", "2": "SW"}, mpn="SS34", mfr="MDD",
     note="pad 1 = cathode")
part("R5", R0603, "75k", 30.2, 1.9, 0, {"1": "+5V", "2": "FB"}, mpn="0603WAF7502T5E", mfr="UNI-ROYAL",
     note="0.6 V x (1 + 75k/10k) = 5.1 V")
part("R6", R0603, "10k", 30.2, 4.4, 0, {"1": "FB", "2": "GND"}, mpn="0603WAF1002T5E", mfr="UNI-ROYAL")
part("C4", C0805, "22uF", 36.0, 2.6, 0, {"1": "+5V", "2": "GND"}, mpn="CL21A226MAQNNNE", mfr="Samsung")
part("C5", C0805, "22uF", 36.0, 5.6, 0, {"1": "+5V", "2": "GND"}, mpn="CL21A226MAQNNNE", mfr="Samsung")

# ------------------------------------------------------------------ RockBLOCK 9603 header
part("J2", "Connector_Molex:Molex_PicoBlade_53398-1071_1x10-1MP_P1.25mm_Vertical", "RockBLOCK", 29.0, 24.5, 0, {
    "1": "SAT_RXD", "6": "SAT_TXD", "7": "ONOFF", "8": "+5V", "10": "GND",
    # 2 CTS, 3 RTS: flow control off (AT&K0); 4 NetAv, 5 RI: not needed (poll +SBDIX); 9 Li-Ion: unused
}, mpn="53398-1071", mfr="Molex",
    note="RockBLOCK 9603 pinout; cable: 10-way PicoBlade both ends (51021-1000), VERIFY pin 1 lines up end to end")
part("R7", R0603, "100k", 33.6, 16.6, 90, {"1": "+5V", "2": "ONOFF"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL",
     note="OnOff held on; the modem is switched by its supply (Q1) instead")
part("R8", R0603, "1k", 22.8, 15.4, 0, {"1": "MCU_TX", "2": "SAT_RXD"}, mpn="0603WAF1001T5E", mfr="UNI-ROYAL",
     note="limits back-feed into an unpowered modem; firmware also sets PA9 low before cutting power")
part("R9", R0603, "1k", 22.8, 18.8, 0, {"1": "SAT_TXD", "2": "MCU_RX"}, mpn="0603WAF1001T5E", mfr="UNI-ROYAL")

part("H1", "MountingHole:MountingHole_2.2mm_M2", "lace", 37.4, 10.0, 0, bom=False)
part("H2", "MountingHole:MountingHole_2.2mm_M2", "lace", 37.3, 19.4, 0, bom=False)

POWER_NETS = ["VSOL", "VBAT", "VBST", "SW", "+5V"]   # up to ~1.4 A peaks in the boost
RAIL_NETS = []
FIRST_NETS = ["SW", "VBST", "+5V"]
PLANES = {"In1.Cu": "GND"}


def write():
    os.makedirs(OUT, exist_ok=True)
    nets = sorted({n for p in PARTS for n in p["pins"].values()})
    nl = {"board": {"size": [W, H], "name": "balloon-net-S1", "corner_r": 2.0, "wio_keepout": False,
                    "title": "balloon-net S1  Iridium power"},
          "copper_layers": 4, "plane_nets": PLANES, "power_nets": POWER_NETS, "rail_nets": RAIL_NETS,
          "pours_after": {"F.Cu": "GND", "B.Cu": "GND"}, "nets": nets, "parts": PARTS, "first_nets": FIRST_NETS}
    json.dump(nl, open(os.path.join(OUT, "netlist.json"), "w"), indent=1)
    print(f"{len(PARTS)} parts, {len(nets)} nets -> hw/out-s1/netlist.json")


if __name__ == "__main__":
    write()
