"""Add the parts a new netlist has and a routed board lacks, at their netlist 'place'. Nothing already there moves. 22 Dec 2026.
    <KiCad python> tools/kpy.py tools/add_parts.py <board.kicad_pcb> <cad dir with netlist.json / netlist.xml / BC46.pretty>
Same library ids, paths and attributes as gen/pcb_build.py place(), so the schematic parity check still holds.
"""
import json, os, sys, pcbnew
import xml.etree.ElementTree as ET
f, cad = sys.argv[1:3]; b = pcbnew.LoadBoard(f); nl = json.load(open(cad + "/netlist.json"))
pins = {(n.get("ref"), n.get("pin")): net.get("name").lstrip("/") for net in ET.parse(cad + "/netlist.xml").getroot().iter("net") for n in net.iter("node")}
have = {fp.GetReference() for fp in b.GetFootprints()}
LIB = os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints")
for p in nl["parts"]:
    if p["ref"] in have:
        continue
    lib, name = p["fp"].split(":"); x, y, rot, side = p["place"]
    fp = pcbnew.FootprintLoad(os.path.join(cad if lib == "BC46" else LIB, lib + ".pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name)); fp.SetReference(p["ref"]); fp.SetValue(p["value"])
    fp.SetPath(pcbnew.KIID_PATH("/%s/%s" % (nl["root"], p["uuid"]))); fp.SetSheetname("/"); fp.SetSheetfile("BC46.kicad_sch")
    if p["bom"]:
        sys.exit("only non-BOM pads are handled: " + p["ref"])
    fp.SetExcludedFromBOM(True); fp.Reference().SetLayer(pcbnew.F_Fab); b.Add(fp)
    pos = pcbnew.VECTOR2I(pcbnew.FromMM(100.0 + x), pcbnew.FromMM(100.0 + y)); fp.SetPosition(pos)
    if side == "B":
        fp.Flip(pos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    for pd in fp.Pads():
        n = b.FindNet(pins[(p["ref"], pd.GetNumber())])
        if n is None:
            sys.exit("net not on the board: " + pins[(p["ref"], pd.GetNumber())])
        pd.SetNet(n)
    print("added", p["ref"], p["value"], p["place"])
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
