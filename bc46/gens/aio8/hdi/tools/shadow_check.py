"""Escape-shadow check for a placed BC46 board (Generation 3, 14 Dec 2026).

    <KiCad python> bc46/tools/shadow_check.py <board.kicad_pcb> [--max 10]

Every via on BC46 is a through via, so a fine-pitch IC can only escape its pins where the OPPOSITE face is free
of pads. For each IC with 16+ pads or a listed fine-pitch value, its escape zone is its pad box grown by 1.2 mm; the
check reports the share of that zone covered by opposite-face pads (copper, not courtyards) and the parts that
cover it. Also listed: same-face pads inside the zone that belong to other parts' fine-pitch ICs (two ICs whose
zones overlap compete for the same via sites, on any face).
PASS when every zone is at most --max percent covered (default 10). Run it on a placed (unrouted) board.
"""
import sys
from collections import defaultdict

import pcbnew

FINE = {"SX1281IMLTRT", "FD6288Q", "STM32G473CEU6", "ESP32-C3FH4", "AT32F421K8U7", "W25Q128JVPIQ", "AT7456E",
        "RTC6705", "BMI270", "SE5004L-R", "BMP581", "INA186A3"}
GROW = 1.2


def main():
    b = pcbnew.LoadBoard(sys.argv[1])
    mx = float(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 10.0
    T = lambda v: pcbnew.ToMM(v) - 100
    fps = [f for f in b.GetFootprints() if not f.GetReference().startswith("H")]
    pads = []
    for f in fps:
        for p in f.Pads():
            bb = p.GetBoundingBox()
            pads.append((f.GetReference(), f.IsFlipped(), T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()),
                         T(bb.GetBottom()), p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))
    zones = []
    for f in fps:
        if f.GetValue() not in FINE and (len(f.Pads()) < 16 or f.GetReference()[0] in "JPQ"):
            continue
        ps = [q for q in pads if q[0] == f.GetReference()]
        x0, y0 = min(q[2] for q in ps) - GROW, min(q[3] for q in ps) - GROW
        x1, y1 = max(q[4] for q in ps) + GROW, max(q[5] for q in ps) + GROW
        zones.append((f.GetReference(), f.GetValue(), f.IsFlipped(), x0, y0, x1, y1))
    worst, fails = 0.0, 0
    rows = []
    for ref, val, flip, x0, y0, x1, y1 in zones:
        area = (x1 - x0) * (y1 - y0)
        cov, who = 0.0, defaultdict(float)
        for r, pf, a0, b0, a1, b1, pth in pads:
            if r == ref or (pf == flip and not pth):
                continue
            ox = max(0.0, min(a1, x1) - max(a0, x0))
            oy = max(0.0, min(b1, y1) - max(b0, y0))
            if ox * oy > 0:
                cov += ox * oy
                who[r] += ox * oy
        pct = 100 * cov / area
        clash = [z[0] for z in zones if z[0] != ref and z[2] != flip
                 and min(x1, z[5]) > max(x0, z[3]) and min(y1, z[6]) > max(y0, z[4])]
        ok = pct <= mx and not clash
        fails += not ok
        worst = max(worst, pct)
        rows.append((pct, ref, val, "B" if flip else "F", sorted(who, key=lambda k: -who[k])[:8], clash, ok))
    for pct, ref, val, sd, who, clash, ok in sorted(rows, reverse=True):
        print("%s %-4s %-14s %s %5.1f %%  under/over: %s%s" % ("PASS" if ok else "FAIL", ref, val, sd, pct,
              " ".join(who), ("  opposite-face IC zones overlap: " + " ".join(clash)) if clash else ""))
    print("shadow_check: %d zones, worst %.1f %%, %s" % (len(rows), worst, "PASS" if not fails else "FAIL (%d)" % fails))


if __name__ == "__main__":
    main()
