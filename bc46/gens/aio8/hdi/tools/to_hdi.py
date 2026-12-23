"""Turn an 8-layer through-via board copy (tools/to_8l.py) into an HDI 1+6+1 one. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/to_hdi.py <dir with BC46.kicad_pcb + netlist.json>      # edits in place: use a copy
Stack: F / In1 signal / In2 GND / In3 signal / In4 VBAT / In5 GND / In6 signal / B. Laser vias F-In1 and In6-B (0.25 / 0.10 mm),
buried In1-In6 (0.35 / 0.20). The GND planes move from In1 and In6 to In2 and In5. No track or via may run on In1 / In6 under
the RF nets of that face: the ground poured there after routing is their reference."""
import json, os, re, sys, pcbnew
d = sys.argv[1]; f = d + "/BC46.kicad_pcb"; b = pcbnew.LoadBoard(f); assert b.GetCopperLayerCount() == 8
nl = json.load(open(d + "/netlist.json")); nl["plane_nets"] = {"In2.Cu": "GND", "In4.Cu": "VBAT", "In5.Cu": "GND"}; nl["hdi"] = "1+6+1"
MV = {pcbnew.In1_Cu: pcbnew.In2_Cu, pcbnew.In6_Cu: pcbnew.In5_Cu}; n = 0
for z in b.Zones():
    s = list(z.GetLayerSet().Seq())
    if not z.GetIsRuleArea() and len(s) == 1 and s[0] in MV and z.GetNetname() == "GND":
        q = pcbnew.LSET(); q.AddLayer(MV[s[0]]); z.SetLayerSet(q); n += 1
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen", "bc46.py")).read(), re.M).group(1)))
k = 0
for t in [t for t in b.GetTracks() if t.GetNetname() in RF and t.GetClass() != "PCB_VIA" and t.IsOnLayer(pcbnew.F_Cu)]:
    p = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(p, pcbnew.F_Cu, pcbnew.FromMM(0.5), pcbnew.FromMM(0.01), pcbnew.ERROR_OUTSIDE)
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); q = pcbnew.LSET(); q.AddLayer(pcbnew.In1_Cu); z.SetLayerSet(q); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(False)
    z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetZoneName("RF_REF"); z.Outline().Append(p); b.Add(z); k += 1
ds = b.GetDesignSettings(); ds.m_MicroViasMinSize = pcbnew.FromMM(0.25); ds.m_MicroViasMinDrill = pcbnew.FromMM(0.10)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); json.dump(nl, open(d + "/netlist.json", "w"), indent=1)
p = d + "/BC46.kicad_pro"; j = json.load(open(p)); r = j["board"]["design_settings"]["rules"]; r["min_microvia_diameter"] = 0.25; r["min_microvia_drill"] = 0.10; json.dump(j, open(p, "w"), indent=2)
print("GND planes moved %d, RF reference areas %d" % (n, k)); sys.stdout.flush(); os._exit(0)
