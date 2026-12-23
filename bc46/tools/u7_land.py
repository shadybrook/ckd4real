"""U7 (TPS7A20, X2SON DQN) gets the soldered land under its thermal pad that TI asks for. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/u7_land.py <board.kicad_pcb>            # in place: use a copy of the whole board dir
TI TPS7A20 data sheet: pin table "Connect this pad to GND or leave floating. Do not connect to any potential other than GND"; layout section: the
thermal pad "must be soldered to a copper pad area under the device"; no via directly under it. The BC46 footprint had no land, and 3V3_VTX /
VREF_PA copper ran under the pad with only solder mask between. The land is TI's exposed metal: a 0.48 mm square turned 45 degrees, paste 0.45 mm.
KiCad's own footprint draws 0.58 mm copper there (mask defined), 0.12 mm from the corner pads; the fab rule is 0.15 mm (this one: 0.17 mm).
Pin 5 stays floating as in gen/bc46.py (5 mW in the part). Unlocked foreign copper within 0.10 mm of the land goes; tools/nego.py routes it again.
The new footprint name goes into the board, its schematic, netlists and BC46.pretty."""
import glob, os, sys, pcbnew
f = sys.argv[1]; D = os.path.dirname(f); OLD = "Texas_X2SON-4_1x1mm_P0.65mm_NoEP"; NEW = "Texas_X2SON-4_1x1mm_P0.65mm_EP0.48mm"; MM = pcbnew.FromMM
PAD = """\t(pad "5" smd rect
\t\t(at 0 0 45)
\t\t(size 0.48 0.48)
\t\t(layers "F.Cu" "F.Mask" "F.Paste")
\t\t(solder_mask_margin 0)
\t\t(solder_paste_margin -0.015)
\t)
"""
m = open(D + "/BC46.pretty/" + OLD + ".kicad_mod").read().replace(OLD, NEW); k = m.index('\t(pad "1"'); open(D + "/BC46.pretty/" + NEW + ".kicad_mod", "w").write(m[:k] + PAD + m[k:])
b = pcbnew.LoadBoard(f); u = b.FindFootprintByReference("U7"); assert OLD in u.GetFPIDAsString(), u.GetFPIDAsString()
new = pcbnew.FootprintLoad(D + "/BC46.pretty", NEW); new.SetPosition(u.GetPosition()); new.SetOrientation(u.GetOrientation())
p = [p for p in new.Pads() if p.GetNumber() == "5"][0]; q = pcbnew.PAD(p); u.Add(q); q.SetPosition(p.GetPosition()); q.SetOrientation(p.GetOrientation())
import xml.etree.ElementTree as ET
nm = [n.get("name") for n in ET.parse(D + "/netlist.xml").getroot().iter("net") for x in n.iter("node") if x.get("ref") == "U7" and x.get("pin") == "5"]
if nm: n = pcbnew.NETINFO_ITEM(b, nm[0]); b.Add(n); q.SetNet(b.FindNet(nm[0]))
print("pad 5 net:", nm or "none"); s = q.GetEffectiveShape(pcbnew.F_Cu); dead = []
for t in b.GetTracks():
    if t.IsOnLayer(pcbnew.F_Cu) and s.Collide(t.GetEffectiveShape(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetEffectiveShape(), MM(.10)) or t.GetClass() == "PCB_VIA" and s.Collide(t.GetPosition(), MM(.25) + t.GetDrillValue() // 2): assert not t.IsLocked(), "locked copper under U7"; dead.append(t)
print("removed:", [(t.GetNetname(), t.GetClass()) for t in dead])
gnd = [t for t in dead if t.GetNetname() == "GND"]; sig = [(t.GetNetCode(), t) for t in b.GetTracks() if t.GetNetname() != "GND" and t not in dead]
pads = [(p, f0) for f0 in b.GetFootprints() for p in f0.Pads()]; c = u.GetPosition(); p2 = [p for p in u.Pads() if p.GetNumber() == "2"][0].GetPosition(); spot = None
if gnd:                                  # pin 2's ground via moves outward: the nearest legal spot in the F.Cu GND pour
    import math
    F = [z for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.F_Cu)]; cu = b.GetEnabledLayers().CuStack()
    for d in range(30, 160, 5):
        for a in range(0, 360, 15):
            q0 = pcbnew.VECTOR2I(p2.x + MM(d / 100 * math.cos(math.radians(a))), p2.y + MM(d / 100 * math.sin(math.radians(a))))
            if not any(z.GetFilledPolysList(pcbnew.F_Cu).Contains(q0) for z in F) or s.Collide(q0, MM(.36)): continue
            if any((t.GetEffectiveShape(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetEffectiveShape()).Collide(q0, MM(.36)) for _, t in sig): continue
            if any(p.GetEffectiveShape(p.GetPrincipalLayer()).Collide(q0, MM(.02 if p.GetNetname() == "GND" else .36)) for p, _ in pads if p.IsOnCopperLayer()): continue
            if any(t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND" and t not in dead and (t.GetPosition() - q0).EuclideanNorm() < MM(.46) for t in b.GetTracks()): continue
            spot = q0; break
        if spot: break
for t in dead: b.Remove(t)
if spot:
    v = pcbnew.PCB_VIA(b); v.SetPosition(spot); v.SetWidth(MM(.35)); v.SetDrill(MM(.2)); v.SetNet(b.FindNet("GND")); b.Add(v); print("GND via of pin 2 now at %.2f, %.2f" % (spot.x / 1e6 - 100, spot.y / 1e6 - 100))
u.SetFPIDAsString("BC46:" + NEW); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f)
for g in ("BC46.kicad_sch", "BC46.kicad_sym", "netlist.json", "netlist.xml"):
    if os.path.exists(D + "/" + g): t = open(D + "/" + g).read(); open(D + "/" + g, "w").write(t.replace(OLD, NEW))
sys.stdout.flush(); os._exit(0)
