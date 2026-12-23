"""esc40 COPY of loop/check_rf_isolation.py: boards of different sizes are aligned on their centres (= the 30.5 mm holes). The
original compares raw board coordinates, which is right only for two boards of one size. Rules and limits unchanged.
Gate rf_isolation (PLAN.md section 4): minimum distances between radios, the gyro and switching nodes.

    <KiCad python> bc46/loop/check_rf_isolation.py [bc46/cad/BC46.kicad_pcb] [other board of the split]

FC / ESC split (study/SPLIT.md): the ESC FETs are on BC46-ESC, under the FC in the stack. Pass the ESC board as
the second argument and its parts join the check in the same board frame (both 46 x 46, aligned on the 30.5 mm
holes), side "S" for "other board". Distances stay in-plane: the stack gap is not credited. Without it, a
rule whose parts are on the other board fails as missing.

Distances are centre to centre in the board plane (both sides count: a part on the bottom under a radio
couples through the board). Parts are found by value, not reference, so renumbering cannot dodge the gate.

The minimums were set on 12 Dec 2026 BEFORE the first placement was seen (study/STAGE4.md). They are
engineering estimates (ASSUME), not datasheet numbers: RF near-field falls fast with distance, and on a
40 mm board these are about the largest separations the floorplan allows. Bench tests decide in the end
(VTX on, gyro noise; ELRS range with the VTX at 200 mW).
"""
import math
import sys

import pcbnew

RULES = [  # (group A values, group B values, minimum mm, why)
    (["SE5004L-R"], ["BMI270"], 12.0, "5.8 GHz PA (up to 26 dBm) near the gyro: RF rectification in the MEMS front end"),
    (["SX1281IMLTRT"], ["BMI270"], 10.0, "2.4 GHz radio near the gyro"),
    (["ESP32-C3FH4"], ["BMI270"], 8.0, "ESP32-C3 digital noise near the gyro"),
    (["SE5004L-R"], ["SX1281IMLTRT"], 20.0, "VTX PA output desensing the ELRS receiver"),
    (["RTC6705"], ["SX1281IMLTRT"], 15.0, "VTX synthesiser near the ELRS receiver"),
    (["U.FL VTX"], ["U.FL ELRS"], 20.0, "antenna feeds apart (opposite corners)"),
    (["LMR33630BDDAR", "3.3uH"], ["SX1281IMLTRT", "RTC6705", "SE5004L-R", "BMI270"], 8.0,
     "2 MHz buck switch node near radios and gyro"),
    (["SiZ340DT"], ["BMI270"], 8.0, "ESC switching (24 kHz, 10 A edges) under the gyro"),
    (["SiZ340DT"], ["SX1281IMLTRT", "RTC6705"], 6.0, "ESC switching under a radio"),
]


def centre(b):
    e = b.GetBoardEdgesBoundingBox().GetCenter()
    return pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "cad/BC46.kicad_pcb"
    b = pcbnew.LoadBoard(path)
    parts = {}
    c0 = centre(b)
    for fp in b.GetFootprints():
        p = fp.GetPosition()
        parts.setdefault(fp.GetValue(), []).append((fp.GetReference(), pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                                                    "B" if fp.IsFlipped() else "F"))
    if len(sys.argv) > 2:
        own = set(parts)
        b2 = pcbnew.LoadBoard(sys.argv[2]); c2 = centre(b2)
        for fp in b2.GetFootprints():
            p = fp.GetPosition()
            if fp.GetValue() not in own:
                parts.setdefault(fp.GetValue(), []).append((fp.GetReference(), pcbnew.ToMM(p.x) - c2[0] + c0[0], pcbnew.ToMM(p.y) - c2[1] + c0[1], "S"))
    fails = 0
    for ga, gb, dmin, why in RULES:
        a = [q for v in ga for q in parts.get(v, [])]
        bb = [q for v in gb for q in parts.get(v, [])]
        if not a or not bb:
            print("FAIL  missing parts for %s vs %s" % (ga, gb))
            fails += 1
            continue
        d, pa, pb = min((math.hypot(x[1] - y[1], x[2] - y[2]), x, y) for x in a for y in bb)
        ok = d >= dmin
        fails += not ok
        print("%s  %-9s(%s) - %-6s(%s)  %5.1f mm (min %4.1f)  %s" % ("PASS" if ok else "FAIL", pa[0], pa[3], pb[0], pb[3],
                                                                  d, dmin, why))
    print("rf_isolation:", "PASS" if not fails else "FAIL (%d)" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
