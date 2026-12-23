"""Shrink the routed 46 mm ESC to a smaller square board (40 mm), same netlist and parts. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/shrink_esc.py base  <src.kicad_pcb> <out.kicad_pcb> <model.txt> [--side 40] [--r1x 17.4]
    <KiCad python> tools/kpy.py tools/shrink_esc.py place <base.kicad_pcb> <placement.txt> <out.kicad_pcb>
base: new outline, holes re-centred, zones resized. Moved as rigid groups with their copper: the four FET / gate-drive cells
(left cells with the left edge, right cells with the right edge, y about the centre), phase pads, phase pours and via fields;
R1 / P1 / P2 with their pours, via fields and the Kelvin tap, on the rear edge. J4 goes to the front edge, mouth outward. All
other copper is dropped, all other parts are free: model.txt lists them (8 poses each, from KiCad itself) with the fixed copper,
courtyards and keepouts, for tools/place_anneal.c. place: puts the free parts where the annealer says."""
import collections, json, math, os, re, sys
import pcbnew
cmd = sys.argv[1]; trash = []                       # removed items stay referenced: SWIG loses its types otherwise
opt = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
T = lambda v: v / 1e6 - 100.0
MM = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x + 100.0), MM(y + 100.0))


def pose(f, face, rot):
    if ("B" if f.IsFlipped() else "F") != face:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)


def fill_save(b, out):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(out); sys.stdout.flush(); os._exit(0)


def ep_vias(b):
    """GND vias (0.35 / 0.20, as the generator's) in the exposed pads and VBAT / GND vias in the big capacitor, TVS and J4 pads, where
    every other pad, via and track on both faces keeps its distance."""
    pads = [(p, f) for f in b.GetFootprints() for p in f.Pads() if p.IsOnCopperLayer()]
    boxes = [(T(q.GetLeft()), T(q.GetTop()), T(q.GetRight()), T(q.GetBottom()), p.GetNetname(), p.m_Uuid.AsString(), p) for p, f in pads for q in [p.GetBoundingBox()]]
    vias = [(T(t.GetPosition().x), T(t.GetPosition().y), t.GetWidth(pcbnew.F_Cu) / 2e6, t.GetDrillValue() / 2e6, t.GetNetname()) for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    trs = [(T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y), t.GetWidth() / 2e6, t.GetNetname()) for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]
    seg = lambda x, y, s: math.hypot(x - s[0] - (u := max(0, min(1, ((x - s[0]) * (s[2] - s[0]) + (y - s[1]) * (s[3] - s[1])) / (((s[2] - s[0]) ** 2 + (s[3] - s[1]) ** 2) or 1)))) * (s[2] - s[0]), y - s[1] - u * (s[3] - s[1])) - s[4]
    done = []
    for p, f in pads:
        v, n = f.GetValue(), p.GetNetname(); w, h = p.GetBoundingBox().GetWidth() / 1e6, p.GetBoundingBox().GetHeight() / 1e6
        want = 4 if v.startswith("AT32") and w > 3 else 2 if v.startswith("TLV755") and w * h > 1.2 else 2 if v == "SMBJ18A" else 0
        if not want or n not in ("GND", "VBAT") or p.HasHole():
            continue
        cx, cy_ = T(p.GetPosition().x), T(p.GetPosition().y); cand = []
        for i in range(-30, 31):
            for j in range(-30, 31):
                x, y = cx + i * .05, cy_ + j * .05
                if abs(i * .05) > w / 2 - .2 or abs(j * .05) > h / 2 - .2:
                    continue
                if any(math.hypot(max(0, q[0] - x, x - q[2]), max(0, q[1] - y, y - q[3])) < (.36 if q[4] != n else .19) for q in boxes if q[5] != p.m_Uuid.AsString() and abs(q[0] + q[2] - 2 * x) < 9 and abs(q[1] + q[3] - 2 * y) < 9):
                    continue
                if any(math.hypot(q[0] - x, q[1] - y) < max(q[2] + .1 + .26, q[3] + .175 + .26, q[2] + .175 + .16) for q in vias) or any(seg(x, y, q) < .36 for q in trs if q[5] != n):
                    continue
                cand.append((x, y))
        got = []
        while cand and len(got) < want:
            x, y = max(cand, key=lambda c: min([math.hypot(c[0] - g[0], c[1] - g[1]) for g in got] or [math.hypot(c[0] - cx, c[1] - cy_)]))
            got.append((x, y)); vias.append((x, y, .175, .1, n)); cand = [c for c in cand if math.hypot(c[0] - x, c[1] - y) > .7]
            t = pcbnew.PCB_VIA(b); t.SetPosition(P(x, y)); t.SetWidth(MM(.35)); t.SetDrill(MM(.2)); t.SetNet(b.FindNet(n)); t.SetLocked(True); done.append(t)
        print("vias in %s.%s: %d" % (f.GetReference(), p.GetNumber(), len(got)))
    for t in done:
        b.Add(t)


if cmd == "place":
    b = pcbnew.LoadBoard(sys.argv[2])
    for l in open(sys.argv[3]):
        if l.startswith("PLACE"):
            _, ref, x, y, rot, face = l.split()
            f = b.FindFootprintByReference(ref); pose(f, face, float(rot)); f.SetPosition(P(float(x), float(y)))
    ep_vias(b); fill_save(b, sys.argv[4])

src, out, model = sys.argv[2:5]
S = opt("--side", 40.0); R1X = opt("--r1x", 17.4); D = S - 46.0; HY = D / 2
b = pcbnew.LoadBoard(src)
fps = {f.GetReference(): f for f in b.GetFootprints()}
pos = lambda f: (T(f.GetPosition().x), T(f.GetPosition().y))
R1 = pos(fps["R1"]); BAT = (R1X - R1[0], D)
nets = lambda f: {p.GetNetname() for p in f.Pads()} - {""}
# ---- which parts are rigid
BAND = re.compile(r"^E\d_(HO|LO|GH_|GL_|VB_)|^E\d_VDRV")
cell = {}
for r, f in fps.items():
    x, y = pos(f); v = f.GetValue()
    side = "L" if x < 23 else "R"
    if v in ("SiZ340DT", "FD6288Q") or any(BAND.match(n) for n in nets(f)) or re.match(r"P\d+$", r) and any("_PH_" in n for n in nets(f)):
        cell[r] = side
    elif nets(f) == {"VBAT", "GND"} and v == "100nF 50V" and (x < 10 or x > 36):
        cell[r] = side
    elif r in ("C153", "C108"):                       # 10 uF between the two cells of a side
        cell[r] = side
for r in ("C137", "C122"):                            # they sat where the screw heads go on the small board
    cell.pop(r)
bat = {"R1", "P1", "P2"}
holes = {r for r in fps if re.match(r"H\d$", r)}
LX = opt("--lx", -0.05)                              # left cells 0.05 mm outward: Q9 to the FC's RTC6705 5.965 -> 6.015 mm (min 6.0)
shift = {"L": (LX, HY), "R": (D, HY)}
# ---- fixed copper: follow GND / VBAT from the rigid parts' pads; via fields by their boxes in the netlist
nl = json.load(open(os.path.join(os.path.dirname(src), "netlist.json")))
fields = [(n, x0, y0, x1, y1) for n, x0, y0, x1, y1, *_ in nl["via_fields"]]
keep = {}                                             # track uuid -> (dx, dy)
trk = list(b.GetTracks())
ends = lambda t: [(T(t.GetPosition().x), T(t.GetPosition().y))] if t.GetClass() == "PCB_VIA" else \
    [(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))]
uid = lambda t: t.m_Uuid.AsString()
for t in trk:
    n = t.GetNetname(); e = ends(t); sd = "L" if e[0][0] < 23 else "R"
    if BAND.match(n) or ("_PH_" in n and (t.IsLocked() or t.GetClass() == "PCB_VIA" and (e[0][0] < 3.3 or e[0][0] > 42.7))):
        keep[uid(t)] = shift[sd]
    elif n == "VBAT_IN" and t.IsLocked() and t.GetClass() == "PCB_VIA" and abs(e[0][0] - 21.5) < .01:
        keep[uid(t)] = BAT
    elif t.GetClass() == "PCB_VIA" and n in ("GND", "VBAT"):
        for fn, x0, y0, x1, y1 in fields:
            if fn == n and x0 - .08 <= e[0][0] <= x1 + .08 and y0 - .08 <= e[0][1] <= y1 + .08:
                keep[uid(t)] = BAT if 20 < e[0][0] < 30 else shift[sd]
front = [(p, p.GetNetname(), cell[r]) for r in cell for p in fps[r].Pads() if p.GetNetname() in ("GND", "VBAT")]
grown = True; reach = []
hit = lambda p, x, y: p.HitTest(P(x, y))
for t in trk:
    if t.GetNetname() in ("GND", "VBAT") and uid(t) not in keep:
        for p, n, sd in front:
            if n == t.GetNetname() and any(hit(p, x, y) for x, y in ends(t)) and (t.GetClass() == "PCB_VIA" or t.IsOnLayer(p.GetParentFootprint().GetLayer())):
                keep[uid(t)] = shift[sd]; reach.append(t); break
while grown:
    grown = False
    for t in trk:
        if t.GetNetname() in ("GND", "VBAT") and uid(t) not in keep:
            for q in reach:
                if q.GetNetname() == t.GetNetname() and any(math.hypot(a[0] - c[0], a[1] - c[1]) < .02 for a in ends(t) for c in ends(q)):
                    keep[uid(t)] = keep[uid(q)]; reach.append(t); grown = True; break
dropped = collections.Counter()
for t in trk:
    k = keep.get(uid(t))
    if k is None:
        dropped[t.GetNetname()] += 1; trash.append(t)
    else:
        t.Move(pcbnew.VECTOR2I(MM(k[0]), MM(k[1]))); t.SetLocked(True)      # all rigid copper: the router may not rip up a gate-drive end
print("kept %d tracks / vias, dropped %d" % (len(keep), sum(dropped.values())))
# ---- zones, outline, parts
def vbat_front(b):
    """Copper in front of the shunt: on the small board no other VBAT via lies near the entry, so the planes must carry the full
    current from a 3 mm circle. Two more via rows and a VBAT pour on both outer faces widen the entry."""
    x0, x1, y1 = R1X + .1, R1X + 4.7, R1[1] + BAT[1] + 2.0; ytop = y1 - opt("--vbat_len", 7.0)
    q = [q for q in b.Zones() if q.GetNetname() == "VBAT" and q.GetAssignedPriority() == 2][0]
    o = q.Outline(); o.RemoveAllContours(); o.NewOutline()             # the front pour grows; the back one is new
    for x, y in ((x0, ytop), (x1, ytop), (x1, y1), (x0, y1)):
        o.Append(P(x, y))
    for ly in (pcbnew.B_Cu,):
        z = pcbnew.ZONE(b); z.SetLayer(ly); z.SetNet(b.FindNet("VBAT")); z.SetAssignedPriority(2)
        src_ = [q for q in b.Zones() if q.GetNetname() == "VBAT" and q.GetAssignedPriority() == 2][0]
        z.SetLocalClearance(src_.GetLocalClearance()); z.SetMinThickness(src_.GetMinThickness()); z.SetPadConnection(src_.GetPadConnection())
        z.SetThermalReliefGap(src_.GetThermalReliefGap()); z.SetThermalReliefSpokeWidth(src_.GetThermalReliefSpokeWidth()); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        a = (x0, x1) if ly == pcbnew.F_Cu else (x0, x1)
        o = z.Outline(); o.NewOutline()
        for x, y in ((a[0], ytop), (a[1], ytop), (a[1], y1), (a[0], y1)):
            o.Append(P(x, y))
        new.append(z)
    for k in range(opt("--vbat_rows", 2)):
        for i in range(6):
            v = pcbnew.PCB_VIA(b); v.SetPosition(P(R1X + .85 + .68 * i, y1 - 4.93 - .69 * k)); v.SetWidth(MM(.45)); v.SetDrill(MM(.3)); v.SetNet(b.FindNet("VBAT")); v.SetLocked(True); new.append(v)


new = []
for z in list(b.Zones()):
    bb = z.GetBoundingBox(); n = z.GetNetname()
    if z.GetIsRuleArea():
        trash.append(z); continue
    if z.GetAssignedPriority() < 2:
        o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
        for x, y in ((.3, .3), (S - .3, .3), (S - .3, S - .3), (.3, S - .3)):
            o.Append(P(x, y))
    else:
        k = BAT if n.startswith("VBAT") else shift["L" if T(bb.GetLeft()) < 23 else "R"]
        z.Move(pcbnew.VECTOR2I(MM(k[0]), MM(k[1])))
        z.UnFill()
vbat_front(b)
trash += [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
for p, q in (((0, 0), (S, 0)), ((S, 0), (S, S)), ((S, S), (0, S)), ((0, S), (0, 0))):
    d = pcbnew.PCB_SHAPE(b); d.SetShape(pcbnew.SHAPE_T_SEGMENT); d.SetStart(P(*p)); d.SetEnd(P(*q)); d.SetLayer(pcbnew.Edge_Cuts); d.SetWidth(MM(.1)); b.Add(d)
mv = lambda f, k: f.Move(pcbnew.VECTOR2I(MM(k[0]), MM(k[1])))
for r in cell:
    mv(fps[r], shift[cell[r]])
for r in bat:
    mv(fps[r], BAT)
h = S / 2 - 15.25
for r in holes:
    x, y = pos(fps[r]); fps[r].SetPosition(P(h if x < 23 else S - h, h if y < 23 else S - h))
JY = opt("--j4y", 3.83)
pose(fps["J4"], "F", 180); fps["J4"].SetPosition(P(opt("--j4x", S / 2), JY))
fixed = set(cell) | bat | holes | {"J4"}
free = sorted(set(fps) - fixed, key=lambda r: (r[0], int(re.sub(r"\D", "", r) or 0)))
print("fixed %d parts, free %d" % (len(fixed), len(free)))
# ---- the model for the annealer
L = ["BOARD %g" % S]; ids = {}


def nid(n):
    return ids.setdefault(n, len(ids) + 1) if n and not n.startswith("unconnected") else 0


def cy(f):
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    return [T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())]


for r in sorted(fixed):
    f = fps[r]
    if r in holes:
        L.append("CIRC %.3f %.3f 3.5" % pos(f)); continue
    L.append("FIXC %s %.4f %.4f %.4f %.4f %s" % (("B" if f.IsFlipped() else "F",) + tuple(cy(f)) + (r,)))
    for p in f.Pads():
        n = p.GetNetname()
        if p.IsOnCopperLayer():
            bb = p.GetBoundingBox(); L.append("FPAD %.4f %.4f %.4f %.4f" % (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())))
        if nid(n):
            bb = p.GetBoundingBox(); L.append("PIN %d %.4f %.4f %s %s.%s" % (nid(n), T(p.GetPosition().x), T(p.GetPosition().y), "B" if f.IsFlipped() else "F", r, p.GetNumber()))
kx = lambda x, y: (x + LX, y + HY) if x < 20 else (x + D, y + HY)
for s, x0, y0, x1, y1 in nl["power_keepout"]:
    if 20 < x0 < 30:
        x0, x1, y0, y1 = x0 + BAT[0], x1 + BAT[0], y0 + BAT[1], y1 + BAT[1]
    else:
        (x0, y0), (x1, y1) = kx(x0, y0), kx(x1, y1)
    L.append("FIXC %s %.4f %.4f %.4f %.4f keepout" % (s, x0, y0, x1, y1))
for z in b.Zones():
    if z.GetAssignedPriority() == 2 and not z.GetIsRuleArea():
        bb = z.Outline().BBox(); L.append("FIXC %s %.4f %.4f %.4f %.4f pour" % ("F" if z.IsOnLayer(pcbnew.F_Cu) else "B", T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())))
for t in [t for t in trk if uid(t) in keep] + [v for v in new if v.GetClass() == "PCB_VIA"]:
    n = nid(t.GetNetname())
    if t.GetClass() == "PCB_VIA":
        L.append("OBV %.4f %.4f %.4f %d" % (ends(t)[0] + (t.GetWidth(pcbnew.F_Cu) / 2e6, n)))
    elif t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
        e = ends(t); L.append("OBT %s %.4f %.4f %.4f %.4f %.4f %d" % (("F" if t.GetLayer() == pcbnew.F_Cu else "B",) + e[0] + e[1] + (t.GetWidth() / 1e6, n)))
for r in free:
    f = fps[r]; x, y = pos(f); face0, rot0 = "B" if f.IsFlipped() else "F", f.GetOrientationDegrees() % 360
    dx, dy = (BAT if r in ("U1", "C1") else (D * (x - 7.75) / 30.5 if 7.75 < x < 38.25 else (0 if x < 23 else D), D * min(1, max(0, (y - 7.75) / 30.5))))
    x, y = min(S - 2, max(2, x + dx)), min(S - 2, max(2, y + dy))
    L.append("PART %s %s %.4f %.4f %g %s" % (r, f.GetValue().replace(" ", "_"), x, y, rot0, face0))
    f.SetPosition(P(50, 50))
    for face in "FB":
        for rot in (0, 90, 180, 270):
            pose(f, face, rot); c = cy(f); L.append("POSE %s %d %.4f %.4f %.4f %.4f" % ((face, rot) + tuple(v - 50 for v in c)))
            bk = [p.GetBoundingBox() for p in f.Pads() if p.IsOnLayer(pcbnew.B_Cu if face == "F" else pcbnew.F_Cu)]
            if bk:                                        # U2: its thermal holes and pad also use the other face
                L.append("BACK %.4f %.4f %.4f %.4f" % (min(T(q.GetLeft()) for q in bk) - 50.15, min(T(q.GetTop()) for q in bk) - 50.15, max(T(q.GetRight()) for q in bk) - 49.85, max(T(q.GetBottom()) for q in bk) - 49.85))
            for p in f.Pads():
                if not p.GetNumber():
                    continue
                bb = p.GetBoundingBox(); L.append("PAD %s %d %.4f %.4f %.4f %.4f" % (p.GetNumber(), nid(p.GetNetname()), T(bb.GetLeft()) - 50, T(bb.GetTop()) - 50, T(bb.GetRight()) - 50, T(bb.GetBottom()) - 50))
    pose(f, face0, rot0); k = free.index(r); f.SetPosition(P(S + 10 + 9 * (k % 12), 9 * (k // 12)))   # parked: an overlap would re-net vias
for n, i in ids.items():
    L.append("NET %d %s" % (i, n))
nl["board"].update(size=[S, S], holes=[[h, h], [S - h, h], [h, S - h], [S - h, S - h]]); nl["shrunk_from"] = src
_k = lambda x, y: (x + BAT[0], y + BAT[1]) if 20 < x < 30 else kx(x, y)
nl["via_fields"] = [[n] + [round(v, 3) for v in _k(x0, y0) + _k(x1, y1)] + rest for n, x0, y0, x1, y1, *rest in nl["via_fields"]]
json.dump(nl, open(os.path.join(os.path.dirname(out), "netlist.json"), "w"))
open(model, "w").write("\n".join(L) + "\n")
for t in trash:
    b.Remove(t)
for t in new:
    b.Add(t)
b.SetFileName(out)
fill_save(b, out)
