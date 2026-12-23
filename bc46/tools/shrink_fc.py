"""Shrink a routed board to a smaller square on the same 30.5 mm holes (23 Dec 2026, gens/fc40).
    <KiCad python> tools/kpy.py tools/shrink_fc.py <in.kicad_pcb> <netlist.json (old)> <spec.json> <out.kicad_pcb>
The whole board moves by -(old side - new side) / 2, so the holes, and every part that is not listed, keep their place
relative to the holes. Spec (all in NEW board mm):
  side          new board side
  strip         "signals": drop every unlocked track / via that tools/nego.py may route again (rails in "free" too);
                "none": keep the routing (warm start)
  free          rail nets to strip with the signals
  keep          nets kept and locked as they are (crystal, switch node: length matters and no gate measures it)
  groups        [{"refs", "d":[dx,dy], "nets":[...], "box":[x1,y1,x2,y2]}]  rigid moves: the parts, all copper of "nets",
                and every remaining item of "boxnets" (default GND) with both ends in "box"
  parts         {ref: [x, y, rot, side]}                    absolute places (null keeps a value)
  ripup         [nets]                                      all copper of these nets goes
  ripbox        [{"nets": [...] or "*", "box"}]             items with an end in the box go (locked ones too)
  add           [{"net","layer","w","pts","lock"}], vias [{"net","at","d","h","lock"}]
"""
import json, os, re, sys, pcbnew
src, nlf, specf, dst = sys.argv[1:5]
S = json.load(open(specf)); nl = json.load(open(nlf)); b = pcbnew.LoadBoard(src)
MM = pcbnew.FromMM; old = nl["board"]["size"][0]; side = S["side"]; off = (old - side) / 2.0
T = lambda v: v / 1e6 - 100.0
P = lambda x, y: pcbnew.VECTOR2I(MM(x + 100.0), MM(y + 100.0))
HERE = os.path.dirname(os.path.abspath(__file__))
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open(os.path.join(HERE, "..", "gen", "bc46.py")).read(), re.M).group(1)))
FREE = set(S.get("free", []))
FIX = (set(nl["power_nets"]) | set(nl.get("rail_nets", [])) | set(nl["plane_nets"].values()) | RF | {"HSE_IN", "HSE_OUT"}) - (FREE - set(nl["power_nets"]))
mv = pcbnew.VECTOR2I(MM(-off), MM(-off))
fps = {f.GetReference(): f for f in b.GetFootprints()}
for f in fps.values():
    f.Move(mv)
for t in list(b.GetTracks()):
    t.Move(mv)
cs = [(0, 0), (side, 0), (side, side), (0, side)]
drw = list(b.GetDrawings()); edge = [d for d in drw if d.GetLayer() == pcbnew.Edge_Cuts]
assert len(edge) == 4, "expected a square outline of 4 lines"
for d in drw:
    if d not in edge:
        d.Move(mv)
for i, s in enumerate(edge):                                    # in place: adding / removing breaks SWIG's containers
    s.SetStart(P(*cs[i])); s.SetEnd(P(*cs[(i + 1) % 4]))
for z in b.Zones():
    z.UnFill(); o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
    for x, y in ((.3, .3), (side - .3, .3), (side - .3, side - .3), (.3, side - .3)):
        o.Append(MM(100 + x), MM(100 + y))


def ends(t):
    if t.GetClass() == "PCB_VIA":
        return [(T(t.GetPosition().x), T(t.GetPosition().y))]
    return [(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))]


KEEPN = set(S.get("keep", []))
for t in b.GetTracks():
    if t.GetNetname() in KEEPN:
        t.SetLocked(True)
TR = list(b.GetTracks())                                       # listed once: removing breaks SWIG's containers
inb = lambda q, x: x[0] <= q[0] <= x[2] and x[1] <= q[1] <= x[3]
log = {}
dead = []
if S.get("strip", "signals") == "signals":
    dead = [t for t in TR if not t.IsLocked() and t.GetNetname() not in FIX and not (t.GetNetname().startswith("USB_D"))]
dead += [t for t in TR if t.GetNetname() in set(S.get("ripup", []))]
for r in S.get("ripbox", []):                                   # boxes in new mm, before the group moves
    ns = r["nets"]
    dead += [t for t in TR if (ns == "*" or t.GetNetname() in ns) and any(inb(q, r["box"]) for q in ends(t))
             and (not r.get("layer") or t.GetClass() == "PCB_VIA" or b.GetLayerName(t.GetLayer()) == r["layer"])]
seen = set()
for t in dead:
    u = t.m_Uuid.AsString()
    if u not in seen:
        seen.add(u)
KEEP = [t for t in TR if t.m_Uuid.AsString() not in seen]
gone = [t for t in TR if t.m_Uuid.AsString() in seen]
log["removed"] = len(seen)
for g in S.get("groups", []):
    v = pcbnew.VECTOR2I(MM(g["d"][0]), MM(g["d"][1])); n = 0
    for r in g["refs"]:
        fps[r].Move(v)
    for t in KEEP:
        if t.GetNetname() in g.get("nets", []) or (g.get("box") and t.GetNetname() in g.get("boxnets", ["GND"]) and all(inb(q, g["box"]) for q in ends(t))):
            t.Move(v); n += 1
    log.setdefault("group items moved", []).append(n)
for r, h in S.get("parts", {}).items():
    f = fps[r]; h = list(h) + [None] * (4 - len(h))
    if h[3] and (h[3] == "B") != f.IsFlipped():
        f.SetLayerAndFlip(pcbnew.B_Cu if h[3] == "B" else pcbnew.F_Cu)
    if h[2] is not None:
        f.SetOrientationDegrees(h[2])
    p = f.GetPosition(); f.SetPosition(P(h[0] if h[0] is not None else T(p.x), h[1] if h[1] is not None else T(p.y)))
for s in S.get("add", []):
    for p, q in zip(s["pts"], s["pts"][1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(MM(s["w"])); t.SetLayer(b.GetLayerID(s["layer"]))
        t.SetNet(b.FindNet(s["net"])); t.SetLocked(bool(s.get("lock"))); b.Add(t)
for s in S.get("vias", []):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(*s["at"])); v.SetWidth(MM(s.get("d", .35))); v.SetDrill(MM(s.get("h", .2)))
    v.SetNet(b.FindNet(s["net"])); v.SetLocked(bool(s.get("lock"))); b.Add(v)
for t in gone:
    b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(dst); print(json.dumps(log)); sys.stdout.flush(); os._exit(0)
