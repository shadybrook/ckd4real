#!/usr/bin/env python3
"""Pin-map parity: does the firmware config drive the copper that the schematic actually built?

    python3 loop/check_pinmap.py --board c [--json]

For every pin define in fw/QUADFC_F722/config.h, find the MCU pin in the board netlist
(hw/board-<id>/cad/netlist.xml, exported by kicad-cli from the generated schematic), then follow
the net to the part and pin it must reach (connector pin, solder pad, sensor pin), passing
through at most one series resistor. Also checks that the motor TIMER_PIN_MAPPING matches the
flown Betaflight target it was taken from (HBRO/KAKUTEF7MINIV3), entry for entry.
Exit 0 only when every check passes.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "fw/QUADFC_F722/config.h")
KAKUTE = os.path.expanduser("~/100xDevs/flight-computer/ckd4real/board-sim/third-party/betaflight/"
                            "src/config/configs/HBRO/KAKUTEF7MINIV3/config.h")

# define -> (expected MCU net, list of (ref, pin) the signal must reach, directly or via one resistor)
EXPECT_C = {
    "MOTOR1_PIN": ("M1_CPU", [("J2", "5")]), "MOTOR2_PIN": ("M2_CPU", [("J2", "6")]),
    "MOTOR3_PIN": ("M3_CPU", [("J2", "7")]), "MOTOR4_PIN": ("M4_CPU", [("J2", "8")]),
    "UART1_TX_PIN": ("VTX_TX", [("J3", "3")]), "UART1_RX_PIN": ("VTX_RX", [("J3", "4")]),
    "UART2_TX_PIN": ("RX_TX", [("P5", "1")]), "UART2_RX_PIN": ("RX_RX", [("P6", "1")]),
    "UART3_TX_PIN": ("GPS_TX", [("P9", "1")]), "UART3_RX_PIN": ("GPS_RX", [("P10", "1")]),
    "UART4_TX_PIN": ("UART4_TX", [("P15", "1")]), "UART4_RX_PIN": ("ESC_TLM", [("J2", "4")]),
    "UART6_TX_PIN": ("UART6_TX", [("P13", "1")]), "UART6_RX_PIN": ("UART6_RX", [("P14", "1")]),
    "I2C1_SCL_PIN": ("I2C_SCL", [("P11", "1"), ("U7", "2")]), "I2C1_SDA_PIN": ("I2C_SDA", [("P12", "1"), ("U7", "4")]),
    # Betaflight SDI = MCU data in = sensor's data out
    "SPI1_SCK_PIN": ("IMU_SCK", [("U2", "13")]), "SPI1_SDI_PIN": ("IMU_MISO", [("U2", "1")]),
    "SPI1_SDO_PIN": ("IMU_MOSI", [("U2", "14")]),
    "GYRO_1_CS_PIN": ("IMU_CS", [("U2", "12")]), "GYRO_1_EXTI_PIN": ("IMU_INT", [("U2", "4")]),
    "SPI2_SCK_PIN": ("FLASH_SCK", [("U3", "6")]), "SPI2_SDI_PIN": ("FLASH_MISO", [("U3", "2")]),
    "SPI2_SDO_PIN": ("FLASH_MOSI", [("U3", "5")]), "FLASH_CS_PIN": ("FLASH_CS", [("U3", "1")]),
    "ADC_VBAT_PIN": ("VBAT_ADC", [("J2", "2")]), "ADC_CURR_PIN": ("CURR_ADC", [("J2", "3")]),
    "USB_DETECT_PIN": ("USB_DET", [("J1", "A4")]),
    "BEEPER_PIN": ("BEEP", [("Q1", "1")]), "LED0_PIN": ("LED", [("D6", "2")]),
}
FIXED_C = {"PA11": ("USB_DM", [("J1", "A7")]), "PA12": ("USB_DP", [("J1", "A6")]),
           "PA13": ("SWDIO", [("P18", "1")]), "PA14": ("SWCLK", [("P19", "1")]),
           "PH0": ("HSE_IN", [("Y1", "1")]), "PH1": ("HSE_OUT", [("Y1", "3")]),
           "BOOT0": ("BOOT0", [("P22", "1")]), "NRST": ("NRST", [("P20", "1")])}


# Board C barometer straps (BST-BMP581-DS004-13 section 6): I2C mode needs CSB at VDDIO; SDO high selects
# 0x47 (Betaflight's first probe); INT unused goes to GND; both supplies on the filtered rail.
STRAPS_C = [("U7", "1", "BARO_VDD"), ("U7", "10", "BARO_VDD"), ("U7", "6", "BARO_VDD"), ("U7", "5", "BARO_VDD"),
            ("U7", "7", "GND"), ("U7", "3", "GND"), ("U7", "8", "GND"), ("U7", "9", "GND"),
            ("R21", "1", "VDD"), ("R21", "2", "BARO_VDD")]
DEFINES_C = ["USE_BARO", "USE_BARO_BMP581", "BARO_I2C_INSTANCE I2CDEV_1"]


def parse_config(path):
    pins, tmap = {}, []
    for line in open(path):
        m = re.match(r"#define\s+(\w+_PIN)\s+(P[A-K]\d+)", line)
        if m:
            pins[m.group(1)] = m.group(2)
        m = re.search(r"TIMER_PIN_MAP\(\s*(\d+),\s*(\w+)\s*,\s*(-?\d+),\s*(-?\d+)\)", line)
        if m:
            tmap.append((m.group(2), int(m.group(3)), int(m.group(4))))
    return pins, tmap


def parse_netlist(path):
    x = ET.parse(path)
    net_of, mcu, nodes, values = {}, {}, {}, {}
    for c in x.findall("./components/comp"):
        values[c.attrib["ref"]] = c.findtext("value")
    for n in x.findall("./nets/net"):
        name = n.attrib["name"].lstrip("/")
        for nd in n.findall("node"):
            ref, pin = nd.attrib["ref"], nd.attrib["pin"]
            net_of[(ref, pin)] = name
            nodes.setdefault(name, []).append((ref, pin))
            if ref == "U1":
                fn = nd.attrib.get("pinfunction", "")
                mcu[re.sub(r"_\d+$", "", fn)] = name
    return net_of, mcu, nodes, values


def reaches(net, target, net_of, nodes):
    """True if target (ref, pin) is on net, or one series resistor away from it."""
    if target in nodes.get(net, []):
        return True
    for ref, pin in nodes.get(net, []):
        if ref.startswith("R"):
            other = net_of.get((ref, "2" if pin == "1" else "1"))
            if other and other != net and target in nodes.get(other, []):
                return True
    return False


def run(board, netlist=None):
    netlist = netlist or os.path.join(ROOT, "hw/board-%s/cad/netlist.xml" % board)
    pins, tmap = parse_config(CONFIG)
    net_of, mcu, nodes, _ = parse_netlist(netlist)
    rows, fails = [], []
    checks = [(d, pins.get(d)) + EXPECT_C[d] for d in EXPECT_C] + [(p, p) + v for p, v in FIXED_C.items()]
    for define, port, want_net, targets in checks:
        if port is None:
            fails.append("%s missing from config.h" % define)
            continue
        got = mcu.get(port)
        ok_net = got == want_net
        ok_reach = ok_net and all(reaches(got, t, net_of, nodes) for t in targets)
        rows.append({"define": define, "port": port, "net": got, "want": want_net,
                     "reaches": ["%s.%s" % t for t in targets], "ok": ok_net and ok_reach})
        if not ok_net:
            fails.append("%s=%s is on net %s, expected %s" % (define, port, got, want_net))
        elif not ok_reach:
            fails.append("%s net %s does not reach %s" % (define, got, targets))
    if board == "c":
        for ref, pin, want in STRAPS_C:
            got = net_of.get((ref, pin))
            rows.append({"define": "strap %s.%s" % (ref, pin), "net": got, "want": want, "ok": got == want})
            if got != want:
                fails.append("%s pin %s is on %s, expected %s" % (ref, pin, got, want))
        text = " ".join(open(CONFIG).read().split())
        for d in DEFINES_C:
            ok = ("#define " + d) in text
            rows.append({"define": d, "ok": ok})
            if not ok:
                fails.append("config.h lacks #define %s" % d)
    # every config pin must be used on the board (no define pointing at an unconnected pin)
    for define, port in pins.items():
        if define not in EXPECT_C:
            fails.append("%s=%s has no expectation in check_pinmap.py" % (define, port))
        elif (mcu.get(port) or "").startswith("unconnected"):
            fails.append("%s=%s is unconnected on the board" % (define, port))
    # timer/DMA map must equal the flown reference target for the same pins
    ref_pins, ref_map = parse_config(KAKUTE) if os.path.exists(KAKUTE) else ({}, [])
    ref_by_pin = {ref_pins.get(n): (o, d) for n, o, d in ref_map}
    for name, opt, dma in tmap:
        port = pins.get(name)
        ref = ref_by_pin.get(port)
        ok = ref == (opt, dma)
        rows.append({"define": "TIMER_PIN_MAP " + name, "port": port, "ours": [opt, dma], "kakute_f7_mini_v3": ref, "ok": ok})
        if not ok:
            fails.append("timer map for %s (%s) is %s, flown reference has %s" % (name, port, (opt, dma), ref))
    if not ref_map:
        fails.append("reference target not found: " + KAKUTE)
    return rows, fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default="c")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows, fails = run(a.board)
    if a.json:
        print(json.dumps({"rows": rows, "fails": fails}, indent=1))
    else:
        for r in rows:
            print("%-4s %-26s %-5s %s" % ("ok" if r["ok"] else "FAIL", r["define"], r["port"], r.get("net", r.get("ours"))))
        print("pinmap: %d checks, %d failures" % (len(rows), len(fails)))
        for f in fails:
            print("  -", f)
    sys.exit(1 if fails else 0)
