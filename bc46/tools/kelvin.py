"""Give the INA186's IN- its own sense line from inside the shunt pad. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/kelvin.py prep <in.kicad_pcb> <out.kicad_pcb> X,Y [X,Y ...]     # more X,Y: field vias to drop (locked ones: KELVIN_LOCKED=1)
    <KiCad python> tools/kpy.py tools/kelvin.py done <routed.kicad_pcb> X,Y        # in place
prep: the VBAT via at X,Y (it must sit in the shunt's VBAT pad) and the amp's IN- pad become a temporary net VBAT_SNS, and the old VBAT
tracks that end on IN- go. The router then sees VBAT as foreign copper. done: the net is VBAT again (schematic unchanged) and no-pour areas
0.16 mm round the sense copper keep the VBAT pours off it, so it meets VBAT only at the shunt pad. tools/sense_error.py measures the result."""
import json, os, re, sys
import pcbnew
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
MM = pcbnew.FromMM; T = lambda v: v / 1e6 - 100; P = lambda x, y: pcbnew.VECTOR2I(MM(x + 100), MM(y + 100)); S = "VBAT_SNS"; mode, f = sys.argv[1:3]
end = lambda: (sys.stdout.flush(), os._exit(0))
if mode == "prep":
    b = pcbnew.LoadBoard(f); x, y = map(float, sys.argv[4].split(",")); n = pcbnew.NETINFO_ITEM(b, S); b.Add(n); n = b.FindNet(S)
    sh = [p for p in b.FindFootprintByReference("R1").Pads() if p.GetNetname() == "VBAT"][0]; am = [p for p in b.FindFootprintByReference("U1").Pads() if p.GetNetname() == "VBAT"][0]
    v = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "VBAT" and abs(T(t.GetPosition().x) - x) < .02 and abs(T(t.GetPosition().y) - y) < .02]
    assert len(v) == 1 and sh.HitTest(v[0].GetPosition()), "no VBAT via of the shunt pad there"
    tr = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == "VBAT"]; dead = {}; todo = [t for t in tr if am.HitTest(t.GetStart()) or am.HitTest(t.GetEnd()) or am.GetEffectiveShape(pcbnew.F_Cu).Collide(t.GetEffectiveShape(), 0) and t.GetLayer() == pcbnew.F_Cu]
    other = [p for q in b.GetFootprints() for p in q.Pads() if p.GetNetname() == "VBAT" and p.m_Uuid.AsString() != am.m_Uuid.AsString()] + [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "VBAT"]
    while todo:
        t = todo.pop(); u = t.m_Uuid.AsString()
        if u in dead: continue
        dead[u] = t
        for e in (t.GetStart(), t.GetEnd()):
            if am.HitTest(e) or any(o.HitTest(e) and o.IsOnLayer(t.GetLayer()) for o in other): continue
            todo += [q for q in tr if q.m_Uuid.AsString() not in dead and q.GetLayer() == t.GetLayer() and e in (q.GetStart(), q.GetEnd())]
    v[0].SetLocked(True); v0 = v[0].m_Uuid.AsString(); am.SetNet(n); gone = []      # before any Remove: KiCad's Python objects do not survive it
    for a in sys.argv[5:]:
        q = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "VBAT" and (not t.IsLocked() or os.getenv("KELVIN_LOCKED")) and abs(T(t.GetPosition().x) - float(a.split(",")[0])) < .02 and abs(T(t.GetPosition().y) - float(a.split(",")[1])) < .02]
        assert len(q) == 1, a; gone += q
    for t in gone + list(dead.values()): b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[3])
    # KiCad gives a via the net of the pad it sits in on every save, so its net is set in the file, last; the router's open list gets the net
    q = open(sys.argv[3]).read(); m = [i for i in re.finditer(r'\n\t\(via\n.*?\n\t\)', q, re.S) if v0 in i.group(0)]; assert len(m) == 1, "via not found in the file"
    g = m[0].group(0); assert '(net "VBAT")' in g; q = q.replace(g, g.replace('(net "VBAT")', '(net "%s")' % S)); open(sys.argv[3], "w").write(q)
    json.dump({"violations": [], "unconnected_items": [{"items": [{"description": "Pad 5 [%s] of U1 on F.Cu" % S}]}]}, open(os.path.join(os.path.dirname(sys.argv[3]), "drc_sns.json"), "w"))
    print("prep: %d old tracks removed" % len(dead)); end()
s = open(f).read(); k = s.count('"%s"' % S); assert k, "nothing on " + S
b = pcbnew.LoadBoard(f); cu = {}; r = 0; x, y = map(float, sys.argv[3].split(","))
tap = lambda t: t.GetClass() == "PCB_VIA" and abs(T(t.GetPosition().x) - x) < .02 and abs(T(t.GetPosition().y) - y) < .02     # KiCad calls it VBAT
for t in b.GetTracks():
    if t.GetNetname() != S and not tap(t): continue
    if t.GetClass() == "PCB_VIA":
        for l in b.GetEnabledLayers().CuStack(): cu.setdefault(l, []).append(Point(T(t.GetPosition().x), T(t.GetPosition().y)).buffer(t.GetWidth(l) / 2e6))
    else: cu.setdefault(t.GetLayer(), []).append(LineString([(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))]).buffer(t.GetWidth() / 2e6))
sh = [p for p in b.FindFootprintByReference("R1").Pads() if p.GetNetname() == "VBAT"][0]; bb = sh.GetBoundingBox(); PAD = Polygon([(T(bb.GetLeft()), T(bb.GetTop())), (T(bb.GetRight()), T(bb.GetTop())), (T(bb.GetRight()), T(bb.GetBottom())), (T(bb.GetLeft()), T(bb.GetBottom()))])
for l, g in cu.items():
    if not any(z.GetNetname() == "VBAT" and not z.GetIsRuleArea() and z.IsOnLayer(l) for z in b.Zones()): continue
    u = unary_union(g).buffer(.16, quad_segs=6)
    if l == pcbnew.F_Cu: u = u.difference(PAD.buffer(.3))
    for q in getattr(u, "geoms", [u]):
        if q.is_empty or q.area < .02: continue
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetLayer(l); z.SetZoneName("SENSE_KEEP"); z.SetDoNotAllowZoneFills(True)
        for a in ("Tracks", "Vias", "Pads", "Footprints"): getattr(z, "SetDoNotAllow" + a)(False)
        o = z.Outline(); o.NewOutline()
        for x, y in list(q.exterior.coords)[:-1]: o.Append(P(x, y))
        b.Add(z); r += 1
for t in b.GetTracks():
    if t.GetNetname() == S: t.SetLocked(True)
v = b.FindNet("VBAT")
for t in b.GetTracks():
    if t.GetNetname() == S: t.SetNet(v)
for q in b.GetFootprints():
    for p in q.Pads():
        if p.GetNetname() == S: p.SetNet(v)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); print("done: %d no-pour areas" % r); end()
