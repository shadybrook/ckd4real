"""balloon-net L1 flight board: parts, footprints, placement and connectivity.

One board flies Tier L (and Tier A): Wio-E5 (STM32WLE5 + LoRa, WPC ETA in India),
ATGM336H GNSS, solar + lithium-primary power with an ideal-diode OR, a 3.3 V LDO,
two DRV8837 H-bridges (sand doser, optional gas vent), two nichrome cut-down
switches, hall-sensor input for the doser, battery/solar voltage sense.

    python3 hw/board_spec.py          # -> hw/out/netlist.json (read by hw/pcb.py)

Coordinates: mm from the board's top-left corner, rotation in degrees (KiCad, CCW).
Pin numbers come from KiCad's own symbols (DRV8837, AP2112K-3.3, AO3401A/AO3400A,
u-blox MAX) and from the Wio-E5 datasheet V1.1 table 1 (custom footprint, see
WIO_E5 below). Items marked VERIFY in BOM notes must be checked before ordering.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
W, H = 56.0, 40.0

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
L0603 = "Inductor_SMD:L_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
PAD2 = "TestPoint:TestPoint_Pad_2.0x2.0mm"
PAD15 = "TestPoint:TestPoint_Pad_D1.5mm"
UFL = "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical"

PARTS = []


def part(ref, fp, value, x, y, rot=0, pins=None, mpn="", lcsc="", note="", bom=True, mfr=""):
    PARTS.append(dict(ref=ref, fp=fp, value=value, x=x, y=y, rot=rot, pins=pins or {}, mpn=mpn,
                      lcsc=lcsc, note=note, bom=bom, mfr=mfr))


def pad(ref, net, x, y, label, big=True):
    part(ref, PAD2 if big else PAD15, label, x, y, 0, {"1": net}, bom=False)


# ------------------------------------------------------------------ MCU + LoRa
# Wio-E5 pin table (datasheet V1.1, table 1) -> nets
part("U1", "BalloonNet:Wio-E5", "Wio-E5", 12.5, 14.5, 0, {
    "1": "+3V3", "2": "GND", "3": "SWDIO", "4": "SWCLK", "5": "I2C_SCL", "6": "I2C_SDA",
    "7": "VSOL_SENSE",    # PB4 = ADC_IN3 (VERIFY in STM32WLE5 datasheet)
    "8": "VBAT_SENSE",    # PB3 = ADC_IN2 (VERIFY)
    "9": "M2_IN2", "10": "M1_IN2", "11": "M2_IN1", "12": "M1_IN1", "13": "DRV_SLEEP",   # PB7 PB6 PB5 PC1 PC0
    "14": "GND", "15": "LORA_RF", "16": "GND", "17": "NRST",
    "18": "GNSS_TX",      # PA3 USART2_RX <- GNSS TXD
    "19": "GNSS_RX",      # PA2 USART2_TX -> GNSS RXD
    "20": "CUT1_G",       # PB10
    "21": "DBG_TX",       # PA9 USART1_TX (VERIFY AF)
    "22": "GND", "23": "GNSS_EN_N", "24": "BOOT",
    "25": "HALL",         # PB9
    "26": "CUT2_G",       # PB14
    "27": "DBG_RX",       # PA10 USART1_RX (VERIFY AF)
    # 28 = PB0 (TCXO supply inside the module): must stay floating
}, mpn="Wio-E5 (113020091)", mfr="Seeed", lcsc="C17574499",
    note="WPC ETA India. Footprint drawn from datasheet fig.11 (1.25 mm pitch): VERIFY against Seeed's KiCad library")
part("C1", C0603, "10uF", 7.0, 5.9, 0, {"1": "+3V3", "2": "GND"}, mpn="CL10A106KP8NNNC", mfr="Samsung")
part("C2", C0603, "100nF", 10.3, 5.9, 0, {"1": "+3V3", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")
part("R13", R0603, "10k", 20.0, 5.6, 0, {"1": "+3V3", "2": "BOOT"}, mpn="0603WAF1002T5E", mfr="UNI-ROYAL")
part("C18", C0603, "100nF", 22.0, 15.5, 90, {"1": "NRST", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")
# LoRa RF: pi match (series 0R, two DNP shunts) to U.FL
part("R20", R0603, "0R", 22.0, 19.3, 0, {"1": "LORA_RF", "2": "LORA_ANT"}, mpn="0603WAF0000T5E", mfr="UNI-ROYAL",
     note="series element of the pi match; tune on the bench")
part("C6", C0603, "DNP", 21.0, 21.9, 90, {"1": "LORA_RF", "2": "GND"}, bom=False)
part("C7", C0603, "DNP", 24.2, 21.9, 90, {"1": "LORA_ANT", "2": "GND"}, bom=False)
part("J2", UFL, "U.FL LoRa", 27.8, 19.5, 0, {"1": "LORA_ANT", "2": "GND"}, mpn="U.FL-R-SMT-1(10)", mfr="Hirose")

# ------------------------------------------------------------------ GNSS
# ATGM336H-5N31 is sold as footprint-compatible with u-blox MAX (10.1 x 9.7 mm, 18 pads).
part("U2", "RF_GPS:ublox_MAX", "ATGM336H-5N31", 42.5, 13.5, 0, {
    "1": "GND", "2": "GNSS_TX", "3": "GNSS_RX", "6": "+3V3", "7": "GNSS_VCC", "8": "GNSS_VCC",
    "10": "GND", "11": "GNSS_RF", "12": "GND", "14": "GNSS_VRF",
}, mpn="ATGM336H-5N31", mfr="ZHONGKEWEI", lcsc="C90770",
    note="pin map VERIFY against the ATGM336H datasheet (pin 6 V_BCKP kept on +3V3 for hot starts)")
part("C3", C0603, "10uF", 34.6, 13.0, 90, {"1": "GNSS_VCC", "2": "GND"}, mpn="CL10A106KP8NNNC", mfr="Samsung")
part("C4", C0603, "100nF", 34.6, 16.6, 90, {"1": "GNSS_VCC", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")
part("Q1", SOT23, "AO3401A", 32.0, 9.0, 0, {"1": "GNSS_EN_N", "2": "+3V3", "3": "GNSS_VCC"},
     mpn="AO3401A", mfr="AOS", note="GNSS power switch, low = on")
part("R2", R0603, "100k", 32.0, 12.6, 90, {"1": "+3V3", "2": "GNSS_EN_N"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL")
part("R1", R0603, "10R", 52.6, 19.2, 90, {"1": "GNSS_VRF", "2": "GNSS_BIAS"}, mpn="0603WAF100KT5E", mfr="UNI-ROYAL",
     note="active-antenna bias; fit 0R-DNP pair for a passive patch")
part("L1", L0603, "27nH", 52.6, 22.6, 90, {"1": "GNSS_BIAS", "2": "GNSS_RF"}, mpn="LQG18HN27NJ00D", mfr="Murata")
part("J3", UFL, "U.FL GNSS", 52.6, 13.5, 90, {"1": "GNSS_RF", "2": "GND"}, mpn="U.FL-R-SMT-1(10)", mfr="Hirose")

# ------------------------------------------------------------------ power
pad("TP1", "VSOL", 2.6, 25.0, "S+")
pad("TP2", "GND", 2.6, 28.3, "S-")
pad("TP3", "VBAT", 2.6, 31.6, "B+")
pad("TP4", "GND", 2.6, 34.9, "B-")
part("D1", "Diode_SMD:D_SOD-123", "B5819W", 8.0, 30.0, 0, {"1": "VSYS", "2": "VSOL"}, mpn="B5819W", mfr="CJ",
     note="solar -> VSYS (pad 1 = cathode)")
part("Q2", SOT23, "AO3401A", 8.0, 34.5, 0, {"1": "Q2_G", "2": "VSYS", "3": "VBAT"}, mpn="AO3401A", mfr="AOS",
     note="ideal-diode OR for the primary cells: on in the dark, off when the panel is up; body diode blocks charging")
part("R3", R0603, "10k", 12.6, 33.2, 0, {"1": "VSOL", "2": "Q2_G"}, mpn="0603WAF1002T5E", mfr="UNI-ROYAL")
part("R4", R0603, "1M", 12.6, 35.2, 0, {"1": "Q2_G", "2": "GND"}, mpn="0603WAF1004T5E", mfr="UNI-ROYAL")
part("D3", "Diode_SMD:D_SMA", "5V6 1W", 19.5, 30.5, 0, {"1": "VSYS", "2": "GND"}, mpn="SMAZ5V6-13-F", mfr="Diodes",
     note="clamps cold solar Voc below the LDO's 6 V rating")
part("C10", C0805, "22uF", 13.0, 30.0, 0, {"1": "VSYS", "2": "GND"}, mpn="CL21A226MAQNNNE", mfr="Samsung")
part("U3", "Package_TO_SOT_SMD:SOT-23-5", "AP2112K-3.3", 19.0, 25.5, 0,
     {"1": "VSYS", "2": "GND", "3": "VSYS", "5": "+3V3"}, mpn="AP2112K-3.3TRG1", mfr="Diodes",
     note="600 mA LDO; passes VBAT-0.05 V in dropout at night")
part("C8", C0603, "10uF", 17.5, 34.5, 0, {"1": "VSYS", "2": "GND"}, mpn="CL10A106KP8NNNC", mfr="Samsung")
part("C9", C0603, "10uF", 21.0, 34.5, 0, {"1": "+3V3", "2": "GND"}, mpn="CL10A106KP8NNNC", mfr="Samsung")
# voltage sense (1M/1M, 100 nF), read by the ADC
part("R5", R0603, "1M", 7.5, 25.0, 0, {"1": "VBAT", "2": "VBAT_SENSE"}, mpn="0603WAF1004T5E", mfr="UNI-ROYAL")
part("R6", R0603, "1M", 10.8, 25.0, 0, {"1": "VBAT_SENSE", "2": "GND"}, mpn="0603WAF1004T5E", mfr="UNI-ROYAL")
part("C12", C0603, "100nF", 14.1, 25.0, 0, {"1": "VBAT_SENSE", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")
part("R7", R0603, "1M", 7.5, 26.9, 0, {"1": "VSOL", "2": "VSOL_SENSE"}, mpn="0603WAF1004T5E", mfr="UNI-ROYAL")
part("R8", R0603, "1M", 10.8, 26.9, 0, {"1": "VSOL_SENSE", "2": "GND"}, mpn="0603WAF1004T5E", mfr="UNI-ROYAL")
part("C13", C0603, "100nF", 14.1, 26.9, 0, {"1": "VSOL_SENSE", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")

# ------------------------------------------------------------------ actuators
for k, (ux, mx) in enumerate(((27.5, 25.5), (34.0, 32.1)), start=1):
    u, cvm, cvcc = ("U4", "C14", "C15") if k == 1 else ("U5", "C16", "C17")
    part(u, "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm", "DRV8837", ux, 29.5, 90, {
        "1": "VSYS", "2": f"M{k}_A", "3": f"M{k}_B", "4": "GND", "5": f"M{k}_IN2", "6": f"M{k}_IN1",
        "7": "DRV_SLEEP", "8": "+3V3", "9": "GND"}, mpn="DRV8837DSGR", mfr="TI",
        note="sand doser N20" if k == 1 else "optional gas-vent N20 (Tier B); leave unpopulated for Tier L")
    part(cvm, C0603, "10uF", ux - 3.1, 29.5, 90, {"1": "VSYS", "2": "GND"}, mpn="CL10A106KP8NNNC", mfr="Samsung")
    part(cvcc, C0603, "100nF", ux + 2.5, 26.8, 0, {"1": "+3V3", "2": "GND"}, mpn="CC0603KRX7R9BB104", mfr="Yageo")
    pad(f"TP{4 + 2 * k - 1}", f"M{k}_A", mx, 37.0, f"M{k}A")
    pad(f"TP{4 + 2 * k}", f"M{k}_B", mx + 3.3, 37.0, f"M{k}B")
for k, qx in enumerate((41.0, 47.0), start=1):
    q, r = ("Q3", "R9") if k == 1 else ("Q4", "R14")
    part(q, SOT23, "AO3400A", qx, 26.0, 0, {"1": f"CUT{k}_G", "2": "GND", "3": f"CUT{k}_N"}, mpn="AO3400A", mfr="AOS",
         note="nichrome cut-down %d (neck / payload line)" % k)
    part(r, R0603, "100k", qx, 29.3, 0, {"1": f"CUT{k}_G", "2": "GND"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL")
pad("TP9", "VSYS", 40.0, 37.0, "C1+")
pad("TP10", "CUT1_N", 43.3, 37.0, "C1-")
pad("TP11", "VSYS", 46.6, 37.0, "C2+")
pad("TP12", "CUT2_N", 49.9, 37.0, "C2-")

# ------------------------------------------------------------------ connectors, sensors, debug
part("J4", "Connector_PinHeader_1.27mm:PinHeader_1x07_P1.27mm_Vertical", "SWD/UART", 2.2, 8.0, 0, {
    "1": "+3V3", "2": "SWDIO", "3": "SWCLK", "4": "NRST", "5": "DBG_TX", "6": "DBG_RX", "7": "GND"},
    bom=False, note="debug: pogo pins or a temporary header")
pad("TP13", "BOOT", 19.5, 2.2, "BOOT", big=False)
pad("TP14", "+3V3", 22.3, 2.2, "H+", big=False)
pad("TP15", "GND", 25.1, 2.2, "H-", big=False)
pad("TP16", "HALL", 27.9, 2.2, "HAL", big=False)
pad("TP17", "I2C_SCL", 7.5, 2.2, "SCL", big=False)
pad("TP18", "I2C_SDA", 10.3, 2.2, "SDA", big=False)
pad("TP19", "+3V3", 13.1, 2.2, "3V3", big=False)
pad("TP20", "GND", 15.9, 2.2, "GND", big=False)
part("R10", R0603, "100k", 23.4, 5.6, 0, {"1": "+3V3", "2": "HALL"}, mpn="0603WAF1003T5E", mfr="UNI-ROYAL",
     note="pull-up for an open-drain hall switch on the doser rotor")
part("R11", R0603, "4.7k", 13.4, 5.9, 0, {"1": "+3V3", "2": "I2C_SCL"}, mpn="0603WAF4701T5E", mfr="UNI-ROYAL")
part("R12", R0603, "4.7k", 16.6, 5.9, 0, {"1": "+3V3", "2": "I2C_SDA"}, mpn="0603WAF4701T5E", mfr="UNI-ROYAL")
part("H1", "MountingHole:MountingHole_2.2mm_M2", "lace", 2.8, 2.8, 0, bom=False)
part("H2", "MountingHole:MountingHole_2.2mm_M2", "lace", 53.2, 2.8, 0, bom=False)
part("H3", "MountingHole:MountingHole_2.2mm_M2", "lace", 53.4, 32.0, 0, bom=False)

POWER_NETS = ["VSYS", "VSOL", "VBAT", "CUT1_N", "CUT2_N"]   # nichrome: ~1.5 A pulses
RAIL_NETS = ["GNSS_VCC", "+3V3"]   # motor lines stay 0.15 mm (outer 1 oz: ~0.7 A, N20 stall ~0.6 A)
# routed before everything else: driver outputs and inputs sit on 0.5 mm-pitch pins
FIRST_NETS = ["M1_A", "M1_B", "M2_A", "M2_B", "M1_IN1", "M1_IN2", "M2_IN1", "M2_IN2", "DRV_SLEEP"]
PLANES = {"In1.Cu": "GND"}   # In2 is a third routing layer


def write():
    os.makedirs(OUT, exist_ok=True)
    nets = sorted({n for p in PARTS for n in p["pins"].values()})
    nl = {"board": {"size": [W, H], "name": "balloon-net-L1", "corner_r": 2.0}, "copper_layers": 4,
          "plane_nets": PLANES, "power_nets": POWER_NETS, "rail_nets": RAIL_NETS,
          "pours_after": {"F.Cu": "GND", "B.Cu": "GND"}, "nets": nets, "parts": PARTS,
          "first_nets": FIRST_NETS}
    json.dump(nl, open(os.path.join(OUT, "netlist.json"), "w"), indent=1)
    print(f"{len(PARTS)} parts, {len(nets)} nets -> hw/out/netlist.json")


if __name__ == "__main__":
    write()
