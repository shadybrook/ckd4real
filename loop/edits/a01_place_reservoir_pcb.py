#!/usr/bin/env python3
"""Board A edit A01 (PCB): place C73 (330 uF core reservoir), reroute what it displaces, connect it.

Run with KiCad's bundled Python (pcbnew), writing a CANDIDATE board:
    KICAD_FPLIB=<SharedSupport/footprints> "$KICAD_PY" loop/edits/a01_place_reservoir_pcb.py OUT.kicad_pcb

Search: back-side positions on a 0.25 mm grid, 4 rotations. Courtyard (+0.25 mm) must clear
other back courtyards, the edge (0.5 mm) and mount holes. Pads may collide with at most ONE
foreign B.Cu track, which is then rerouted as a two-segment dogleg that clears all copper.
The + pad joins the nearest V5_CORE copper with a 0.6 mm B.Cu track. GND joins the zone on refill.
kicad-cli DRC on the candidate is the judge; this script only proposes.
"""
import math, os, sys
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PCB = os.path.join(ROOT, "hw/board-a/cad/Quad-FC-RevC.kicad_pcb")
OUT = sys.argv[1] if len(sys.argv) > 1 else None
SYM_PATH = "/3539d9b8-7360-5763-a270-8f959f0c4b5a/6a51926a-c4fd-4726-b45d-42573b515eaf"
FPLIB = os.environ["KICAD_FPLIB"]
CLR = 0.2  # mm, above the 0.15 mm board rule
MM, TO = pcbnew.FromMM, pcbnew.ToMM

board = pcbnew.LoadBoard(PCB)
if any(f.GetReference() == "C73" for f in board.GetFootprints()):
    print("C73 already placed"); sys.exit(0)

fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "Capacitor_Tantalum_SMD.pretty"), "CP_EIA-7343-43_Kemet-X")
fp.SetReference("C73")
fp.SetValue("T520X337M010ATE040")
fp.SetFPID(pcbnew.LIB_ID("Capacitor_Tantalum_SMD", "CP_EIA-7343-43_Kemet-X"))
fp.SetPath(pcbnew.KIID_PATH(SYM_PATH))
board.Add(fp)
fp.SetLayerAndFlip(pcbnew.B_Cu)
v5, gnd = board.FindNet("V5_CORE"), board.FindNet("GND")
for pad in fp.Pads():
    pad.SetNet(v5 if pad.GetNumber() == "1" else gnd)

edge = board.GetBoardEdgesBoundingBox()
holes = [f for f in board.GetFootprints() if f.GetReference().startswith("H")]
other_cy = [f.GetCourtyard(pcbnew.B_CrtYd).BBox() for f in board.GetFootprints()
            if f.GetReference() != "C73" and f.IsFlipped() and f.GetCourtyard(pcbnew.B_CrtYd).OutlineCount()]


def bcu_items(exclude_nets):
    out = [t for t in board.GetTracks() if t.IsOnLayer(pcbnew.B_Cu) and t.GetNetname() not in exclude_nets]
    for f in board.GetFootprints():
        for pad in f.Pads():
            if pad.IsOnLayer(pcbnew.B_Cu) and pad.GetNetname() not in exclude_nets:
                out.append(pad)
    return out


foreign = bcu_items({"V5_CORE", "GND"})


def grow(bb, d):
    b = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize()); b.Inflate(MM(d)); return b


def collide(a, b, clr=CLR):
    return grow(a.GetBoundingBox(), clr).Intersects(b.GetBoundingBox()) and \
        a.GetEffectiveShape(pcbnew.B_Cu).Collide(b.GetEffectiveShape(pcbnew.B_Cu), MM(clr))


def body_ok():
    cy = fp.GetCourtyard(pcbnew.B_CrtYd).BBox()
    if not grow(edge, -0.5).Contains(cy):
        return False
    c = grow(cy, 0.25)
    return not any(c.Intersects(o) for o in other_cy) and \
        not any(c.Intersects(grow(h.GetBoundingBox(), 0.5)) for h in holes)


def pad_hits():
    return {id(it): it for pad in fp.Pads() for it in foreign if collide(pad, it)}


v5_copper = [t for t in board.GetTracks() if t.GetNetname() == "V5_CORE" and
             (t.Type() == pcbnew.PCB_VIA_T or t.IsOnLayer(pcbnew.B_Cu))]


def nearest_v5(pos):
    best = None
    for t in v5_copper:
        pts = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else \
            [pcbnew.VECTOR2I(int(t.GetStart().x + (t.GetEnd().x - t.GetStart().x) * k / 10), int(t.GetStart().y + (t.GetEnd().y - t.GetStart().y) * k / 10)) for k in range(11)]
        for q in pts:
            d = math.hypot(TO(q.x - pos.x), TO(q.y - pos.y))
            if best is None or d < best[0]:
                best = (d, q)
    return best


def seg(net, a, b, w):
    t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w))
    t.SetLayer(pcbnew.B_Cu); t.SetNet(net); return t


def dogleg(old):
    """Two-segment replacement for `old` that clears everything else on B.Cu."""
    a, b, w, net = old.GetStart(), old.GetEnd(), TO(old.GetWidth()), old.GetNet()
    region = pcbnew.BOX2I(pcbnew.VECTOR2I(min(a.x, b.x), min(a.y, b.y)), pcbnew.VECTOR2I(abs(a.x - b.x), abs(a.y - b.y)))
    region.Inflate(MM(9))
    others = [it for it in bcu_items({old.GetNetname()}) if region.Intersects(it.GetBoundingBox())] + list(fp.Pads())
    best = None
    for dx in [k * 0.25 for k in range(-32, 33)]:
        for dy in [k * 0.25 for k in range(-32, 33)]:
            for base in (a, b):
                c = pcbnew.VECTOR2I(base.x + MM(dx), base.y + MM(dy))
                if not grow(edge, -0.6).Contains(c):
                    continue
                s1, s2 = seg(net, a, c, w), seg(net, c, b, w)
                if any(collide(s, it) for s in (s1, s2) for it in others):
                    continue
                L = TO(s1.GetLength() + s2.GetLength())
                if best is None or L < best[0]:
                    best = (L, c)
    return best


cands = []
FIXED = os.environ.get("A01_FIXED")
x0, y0, x1, y1 = TO(edge.GetLeft()), TO(edge.GetTop()), TO(edge.GetRight()), TO(edge.GetBottom())
x = x0 + 3
while x < x1 - 3 and not FIXED:
    y = y0 + 3
    while y < y1 - 3:
        for rot in (0, 90, 180, 270):
            fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); fp.SetOrientationDegrees(rot)
            if os.environ.get("A01_NEAR") and math.hypot(x - 104, y - 106) > float(os.environ["A01_NEAR"]):
                continue
            if body_ok():
                hits = pad_hits()
                if len(hits) <= 1:
                    plus = [p for p in fp.Pads() if p.GetNumber() == "1"][0]
                    cands.append((len(hits), nearest_v5(plus.GetPosition())[0], x, y, rot))
        y += 0.25
    x += 0.25
if FIXED:
    fx, fy, fr = map(float, FIXED.split(","))
    cands = [(0, 0, fx, fy, int(fr))]
cands.sort()
print("positions with <=1 displaced track:", len(cands))
if os.environ.get("A01_TOP"):
    cands = cands[:int(os.environ["A01_TOP"])]
DEBUG = bool(os.environ.get("A01_DEBUG"))
for n, d, x, y, rot in cands:
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); fp.SetOrientationDegrees(rot)
    hits = list(pad_hits().values())
    removed, added = [], []
    if hits:
        old = hits[0]
        if old.Type() != pcbnew.PCB_TRACE_T:
            DEBUG and print("  (%.2f,%.2f,%d) blocker is %s on %s, not a track" % (x, y, rot, old.GetClass(), old.GetNetname()))
            continue
        dl = dogleg(old)
        if not dl:
            DEBUG and print("  (%.2f,%.2f,%d) no dogleg for %s" % (x, y, rot, old.GetNetname()))
            continue
        removed = [old]
        added = [seg(old.GetNet(), old.GetStart(), dl[1], TO(old.GetWidth())),
                 seg(old.GetNet(), dl[1], old.GetEnd(), TO(old.GetWidth()))]
    plus = [p for p in fp.Pads() if p.GetNumber() == "1"][0]
    dist, q = nearest_v5(plus.GetPosition())
    join = seg(v5, plus.GetPosition(), q, 0.6)
    blockers = [it for it in foreign if it not in removed] + added
    jb = [it for it in blockers if collide(join, it)]
    if jb:
        DEBUG and print("  (%.2f,%.2f,%d) join %.2f mm blocked by %s" % (x, y, rot, dist, sorted({it.GetNetname() for it in jb})))
        continue
    for r in removed:
        board.Remove(r)
    for t in added + [join]:
        board.Add(t)
    print("chosen (%.2f, %.2f) rot %d; join %.2f mm; rerouted: %s" % (
        x, y, rot, dist, removed[0].GetNetname() if removed else "none"))
    break
else:
    print("NO WORKABLE POSITION"); sys.exit(2)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
if OUT:
    board.Save(OUT); print("saved candidate", OUT)
