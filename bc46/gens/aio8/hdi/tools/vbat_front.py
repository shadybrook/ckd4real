"""46 mm ESC: more battery copper between the shunt and the planes (23 Dec 2026, study/SPLIT.md "VBAT neck").
    <KiCad python> tools/kpy.py tools/vbat_front.py <board.kicad_pcb> <spec.json>      # edits in place: use a copy
spec: {"pour": [["B.Cu", x0, y0, x1, y1], ...], "via": [[x, y], ...]}  board mm. Only adds copper (pours priority 3, vias
0.45 / 0.30 locked, all VBAT); moves and removes nothing."""
import json, os, sys, pcbnew
f, sp = sys.argv[1:3]; b = pcbnew.LoadBoard(f); s = json.load(open(sp)); MM = pcbnew.FromMM; n = b.FindNet("VBAT")
src = [z for z in b.Zones() if z.GetNetname() == "VBAT" and z.GetAssignedPriority() == 2][0]
for l, x0, y0, x1, y1 in s["pour"]:
    z = pcbnew.ZONE(b); z.SetLayer(b.GetLayerID(l)); z.SetNet(n); z.SetAssignedPriority(3); z.SetLocalClearance(src.GetLocalClearance() or MM(0.2))
    z.SetMinThickness(src.GetMinThickness()); z.SetPadConnection(src.GetPadConnection()); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline(); [o.Append(MM(x + 100), MM(y + 100)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; b.Add(z)
for x, y in s["via"]:
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x + 100), MM(y + 100))); v.SetWidth(MM(.45)); v.SetDrill(MM(.3)); v.SetNet(n); v.SetLocked(True); b.Add(v)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
