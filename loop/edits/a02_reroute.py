#!/usr/bin/env python3
"""Board A edit A02: place C73, give power rails their own netclass, reroute with Freerouting.

    KICAD_FPLIB=... "$KICAD_PY" loop/edits/a02_reroute.py prep  CAND_DIR   # place, rip up, write DSN
    freerouting-cli -de CAND_DIR/board.dsn -do CAND_DIR/board.ses -mp N
    KICAD_FPLIB=... "$KICAD_PY" loop/edits/a02_reroute.py merge CAND_DIR   # import SES, refill, save

CAND_DIR holds a copy of hw/board-a/cad. Only kicad-cli DRC + loop/run_checks.py decide
whether the candidate replaces the board (LESSONS.md L11, L12).
"""
import json, os, re, sys
import pcbnew

MM, TO = pcbnew.FromMM, pcbnew.ToMM
POWER_NETS = ["V5_IN", "V5_FUSED", "V5_LIM", "V5_CORE", "V5_ACC", "V5_AUX", "V5_RX", "V5_GNSS", "VDD"]
POWER_W = 0.35          # mm; gate needs 0.30 on outer layers
C73_AT = (106.0, 108.5, 0)
SYM_PATH = "/3539d9b8-7360-5763-a270-8f959f0c4b5a/6a51926a-c4fd-4726-b45d-42573b515eaf"
mode, cand = sys.argv[1], sys.argv[2]
PCB = os.path.join(cand, "Quad-FC-RevC.kicad_pcb")
PRO = os.path.join(cand, "Quad-FC-RevC.kicad_pro")


def add_power_netclass():
    p = json.load(open(PRO))
    ns = p["net_settings"]
    if not any(c["name"] == "Power" for c in ns["classes"]):
        base = dict(ns["classes"][0])
        base.update({"name": "Power", "track_width": POWER_W, "via_diameter": 0.6, "via_drill": 0.3})
        ns["classes"].append(base)
    ns["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in POWER_NETS]
    json.dump(p, open(PRO, "w"), indent=2)


if mode == "prep":
    add_power_netclass()
    board = pcbnew.LoadBoard(PCB)
    if not any(f.GetReference() == "C73" for f in board.GetFootprints()):
        fp = pcbnew.FootprintLoad(os.path.join(os.environ["KICAD_FPLIB"], "Capacitor_Tantalum_SMD.pretty"),
                                  "CP_EIA-7343-43_Kemet-X")
        fp.SetReference("C73"); fp.SetValue("T520X337M010ATE040")
        fp.SetFPID(pcbnew.LIB_ID("Capacitor_Tantalum_SMD", "CP_EIA-7343-43_Kemet-X"))
        fp.SetPath(pcbnew.KIID_PATH(SYM_PATH))
        board.Add(fp)
        fp.SetLayerAndFlip(pcbnew.B_Cu)
        fp.SetPosition(pcbnew.VECTOR2I(MM(C73_AT[0]), MM(C73_AT[1])))
        fp.SetOrientationDegrees(C73_AT[2])
        for pad in fp.Pads():
            pad.SetNet(board.FindNet("V5_CORE" if pad.GetNumber() == "1" else "GND"))
    c73 = [f for f in board.GetFootprints() if f.GetReference() == "C73"][0]
    rip = []
    for t in list(board.GetTracks()):
        if t.GetNetname() in POWER_NETS:
            rip.append(t)
        elif t.IsOnLayer(pcbnew.B_Cu) and t.GetNetname() != "GND":
            for pad in c73.Pads():
                if t.GetEffectiveShape(pcbnew.B_Cu).Collide(pad.GetEffectiveShape(pcbnew.B_Cu), MM(0.2)):
                    rip.append(t); break
    for t in rip:
        board.Remove(t)
    print("ripped up %d track/via items (power rails + C73 blockers)" % len(rip))
    board.Save(PCB)
    dsn = os.path.join(cand, "board.dsn")
    if not pcbnew.ExportSpecctraDSN(board, dsn):
        print("DSN export failed"); sys.exit(2)
    # Keep Power class on outer layers only (inner layers are GND / VDD planes and would need 0.6 mm).
    s = open(dsn).read()
    m = re.search(r"\(class Power[\s\S]*?\(circuit", s)
    if m and "use_layer" not in s[m.end():m.end() + 200]:
        s = s[:m.end()] + "\n        (use_layer F.Cu B.Cu)" + s[m.end():]
    open(dsn, "w").write(s)
    print("wrote", dsn, "power class found:", bool(m))
elif mode == "merge":
    board = pcbnew.LoadBoard(PCB)
    ses = os.path.join(cand, "board.ses")
    if not pcbnew.ImportSpecctraSES(board, ses):
        print("SES import failed"); sys.exit(2)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    print("merged and refilled", PCB)
