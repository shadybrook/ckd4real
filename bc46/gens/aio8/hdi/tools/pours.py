"""Remove or add net pours on inner signal layers (route first, pour the battery copper after). 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/pours.py <board.kicad_pcb> drop In2.Cu,In3.Cu
    <KiCad python> tools/kpy.py tools/pours.py <board.kicad_pcb> add In2.Cu:GND In3.Cu:VBAT[:x0,y0,x1,y1] ...      # board mm
Edits in place (use a copy), refills, saves. Added pours are priority 1, 0.2 mm clearance and minimum width, solid pads."""
import os, sys, pcbnew
f, op = sys.argv[1:3]; b = pcbnew.LoadBoard(f); MM = pcbnew.FromMM
if op == "drop":
    lay = {b.GetLayerID(n) for n in sys.argv[3].split(",")}
    dead = [z for z in b.Zones() if not z.GetIsRuleArea() and set(z.GetLayerSet().Seq()) <= lay]
    for z in dead:
        print("drop", z.GetNetname(), [b.GetLayerName(l) for l in z.GetLayerSet().Seq()]); b.Remove(z)
else:
    bb = b.GetBoardEdgesBoundingBox(); S = round(pcbnew.ToMM(bb.GetWidth()) * 2) / 2
    for a in sys.argv[3:]:
        p = a.split(":"); r = [float(v) for v in p[2].split(",")] if len(p) > 2 else [0.3, 0.3, S - 0.3, S - 0.3]
        z = pcbnew.ZONE(b); z.SetLayer(b.GetLayerID(p[0])); z.SetNet(b.FindNet(p[1])); z.SetAssignedPriority(1); z.SetLocalClearance(MM(0.2))
        z.SetMinThickness(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
            o.Append(MM(x + 100), MM(y + 100))
        b.Add(z); print("add", p[1], p[0], r)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
