"""Move parts on a stripped board (signal routing removed). 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/move_parts.py <board.kicad_pcb> <spec.json>      # edits in place: use a copy
spec: {"at": {"Y3": [x, y, rot]}, "tracks": [[net, layer, width, x1, y1, x2, y2]]}  board mm. The unlocked copper that touches a
moved part's old pads, and stubs and vias of the same net joined to it, goes; the router connects those pads again. Every pad
of a moved part is then checked by DRC, as everything else."""
import json, os, sys, pcbnew
f, sp = sys.argv[1:3]; b = pcbnew.LoadBoard(f); s = json.load(open(sp)); MM = pcbnew.FromMM; P = lambda x, y: pcbnew.VECTOR2I(MM(x + 100), MM(y + 100))
tr = [t for t in b.GetTracks() if not t.IsLocked()]; dead = {}
for r in s["at"]:
    fp = b.FindFootprintByReference(r); todo = [t for t in tr for p in fp.Pads() if t.GetNetCode() == p.GetNetCode() and p.GetEffectiveShape(p.GetPrincipalLayer()).Collide(t.GetEffectiveShape(), 0)
                                               and (t.GetClass() == "PCB_VIA" or p.IsOnLayer(t.GetLayer()))]
    seen = 0
    while todo and seen < 12:
        t = todo.pop(); u = t.m_Uuid.AsString()
        if u in dead: continue
        dead[u] = t; seen += 1
        todo += [q for q in tr if q.m_Uuid.AsString() not in dead and q.GetNetCode() == t.GetNetCode() and q.GetLength() < MM(2.5)
                 and any(a == c for a in (t.GetStart(), t.GetEnd()) for c in (q.GetStart(), q.GetEnd()))]
for u, t in dead.items():
    print("drop", t.GetNetname(), "via" if t.GetClass() == "PCB_VIA" else "track", round(pcbnew.ToMM(t.GetStart().x) - 100, 2), round(pcbnew.ToMM(t.GetStart().y) - 100, 2)); b.Remove(t)
for r, (x, y, a) in s["at"].items():
    fp = b.FindFootprintByReference(r); fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(a)
pads = [p for r in s["at"] for p in b.FindFootprintByReference(r).Pads()]; bad = []      # unlocked vias now under a moved part's foreign pads
for t in [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and not t.IsLocked()]:
    if any(t.GetNetCode() != p.GetNetCode() and p.GetEffectiveShape(p.GetPrincipalLayer()).Collide(t.GetEffectiveShape(p.GetPrincipalLayer()), MM(0.2)) for p in pads):
        bad.append(t)
for t in bad:
    print("drop blocked via", t.GetNetname()); b.Remove(t)
for n, l, w, x1, y1, x2, y2 in s.get("tracks", []):
    t = pcbnew.PCB_TRACK(b); t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(MM(w)); t.SetLayer(b.GetLayerID(l)); t.SetNet(b.FindNet(n)); b.Add(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
