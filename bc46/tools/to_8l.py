"""Turn a 6-layer board copy into the 8-layer stack F / In1 GND / In2 sig / In3 sig / In4 VBAT / In5 sig / In6 GND / B. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/to_8l.py <dir with BC46.kicad_pcb + netlist.json>      # edits in place: use a copy
In6 gets a copy of the In1 GND plane; rule areas that covered every inner layer cover the new ones too."""
import json, os, sys, pcbnew
d = sys.argv[1]; f = d + "/BC46.kicad_pcb"; b = pcbnew.LoadBoard(f); assert b.GetCopperLayerCount() == 6
nl = json.load(open(d + "/netlist.json")); nl["copper_layers"] = 8; nl["plane_nets"]["In6.Cu"] = nl["plane_nets"]["In1.Cu"]
b.SetCopperLayerCount(8); ls = b.GetEnabledLayers(); [ls.AddLayer(l) for l in (pcbnew.In5_Cu, pcbnew.In6_Cu)]; b.SetEnabledLayers(ls)
inner = [pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu]; n = [0, 0]
for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]:
    s = z.GetLayerSet()
    if z.GetIsRuleArea() and all(s.Contains(l) for l in inner):
        s.AddLayer(pcbnew.In5_Cu); s.AddLayer(pcbnew.In6_Cu); z.SetLayerSet(s); n[0] += 1
    elif not z.GetIsRuleArea() and z.GetNetname() == nl["plane_nets"]["In1.Cu"] and list(s.Seq()) == [pcbnew.In1_Cu]:
        c = z.Duplicate(False)
        c = c.Cast() if hasattr(c, "Cast") else c; q = pcbnew.LSET(); q.AddLayer(pcbnew.In6_Cu); c.SetLayerSet(q); b.Add(c); n[1] += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); json.dump(nl, open(d + "/netlist.json", "w"), indent=1)
print("rule areas widened %d, planes added %d, layers %d" % (n[0], n[1], b.GetCopperLayerCount())); sys.stdout.flush(); os._exit(0)
