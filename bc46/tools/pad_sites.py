"""Free spots for a bare test pad on a routed board. 22 Dec 2026.
    <KiCad python> tools/kpy.py tools/pad_sites.py <board.kicad_pcb> <size mm> <net> [net ...]
A spot must clear: every courtyard on its face (pad + 0.2 mm, as BC46:Pad_*), the board edge by 0.5 mm, all copper that
does not move (locked, power, planes' vias, RF, HSE, USB) at its clearance, holes by 0.25 mm, RF and crystal copper by 1 mm.
Listed: movable nets it would push (fewer first), then distance to the net's own copper. VBAT pads are kept 1 mm from signal pads.
"""
import collections, math, os, re, sys, pcbnew
from shapely.geometry import Polygon, LineString, Point, box
from shapely.strtree import STRtree
FC1 = sys.argv.pop(1)[2:] if sys.argv[1].startswith("--") else "FB"          # first argument --F or --B: that face only, 0.2 mm steps
STEP = .2 if len(FC1) == 1 else .1
f, size, want = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
b = pcbnew.LoadBoard(f); T = lambda v: v / 1e6 - 100.0
HERE = os.path.dirname(os.path.abspath(__file__))
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open(os.path.join(HERE, "..", "gen", "bc46.py")).read(), re.M).group(1)))
PW = re.compile(r"^(VBAT(_IN)?$|V5$|E\d_PH_|LDO_IN|BUCK_SW|VBUS)"); XT = re.compile(r"^(HSE_|OSD_X|VTX_X|ESP_X)")
FIX = re.compile(r"^(VBAT(_IN)?$|V5$|GND$|E\d_PH_|LDO_IN|BUCK_|VBUS|USB_|3V3)")
FACE = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
q = lambda ps, k: Polygon([(T(ps.Outline(k).CPoint(i).x), T(ps.Outline(k).CPoint(i).y)) for i in range(ps.Outline(k).PointCount())]).buffer(0)
cy = {"F": [], "B": []}; cu = {"F": [], "B": []}; own = collections.defaultdict(list); bare = {"F": [], "B": []}; hs = []
for fp in b.GetFootprints():
    for s, l in (("F", pcbnew.F_CrtYd), ("B", pcbnew.B_CrtYd)):
        ps = fp.GetCourtyard(l)
        cy[s] += [(q(ps, k), fp.GetReference()) for k in range(ps.OutlineCount())]
    for p in fp.Pads():
        n = p.GetNetname(); c = Point(T(p.GetPosition().x), T(p.GetPosition().y))
        for s, l in FACE.items():
            if p.IsOnLayer(l):
                ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, l, 0, 5000, pcbnew.ERROR_OUTSIDE)
                for k in range(ps.OutlineCount()):
                    cu[s].append((q(ps, k), n, True, .15 if PW.match(n) else .1)); own[n].append((q(ps, k), s))
                    bare[s].append((q(ps, k), n, fp.GetReference() + "." + p.GetNumber()))
        if fp.GetReference().startswith("H"):
            hs.append(c)
        if p.HasHole():
            for s in FACE:
                cu[s].append((c.buffer(max(p.GetDrillSize().x, p.GetDrillSize().y) / 2e6), "#hole", True, .28))
for t in b.GetTracks():
    n = t.GetNetname(); hard = t.IsLocked() or n in RF or bool(XT.match(n) or FIX.match(n))
    if t.GetClass() == "PCB_VIA":
        c = Point(T(t.GetPosition().x), T(t.GetPosition().y)); g = c.buffer(t.GetWidth(pcbnew.F_Cu) / 2e6)
        for s in FACE:
            cu[s].append((g, n, hard, .15 if PW.match(n) else .1)); cu[s].append((c.buffer(t.GetDrillValue() / 2e6), n + "#h", hard, .25)); own[n].append((g, s))
    else:
        a, e = t.GetStart(), t.GetEnd(); L = [(T(a.x), T(a.y)), (T(e.x), T(e.y))]
        g = (LineString(L) if L[0] != L[1] else Point(L[0])).buffer(t.GetWidth() / 2e6); own[n].append((g, "*"))
        for s, l in FACE.items():
            if t.GetLayer() == l:
                cu[s].append((g, n, hard, 1.0 if n in RF or XT.match(n) else .15 if PW.match(n) else .1))
for z in b.Zones():
    if not z.GetIsRuleArea() and z.GetAssignedPriority() >= 2:
        for s, l in FACE.items():
            if z.IsOnLayer(l):
                ps = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(l)); ps.Unfracture()
                for k in range(ps.OutlineCount()):
                    cu[s].append((q(ps, k), z.GetNetname(), True, .15)); own[z.GetNetname()].append((q(ps, k), s))
tc = {s: STRtree([g for g, _ in cy[s]]) for s in cy}; tk = {s: STRtree([c[0] for c in cu[s]]) for s in cu}
free = []; h = size / 2
for s in FC1:
    for i in range(int((46 - 2 * (h + .5)) / STEP) + 1):
        for j in range(int((46 - 2 * (h + .5)) / STEP) + 1):
            x, y = h + .5 + i * STEP, h + .5 + j * STEP; r = box(x - h - .2, y - h - .2, x + h + .2, y + h + .2)
            if any(cy[s][int(k)][0].intersection(r).area > 1e-6 for k in tc[s].query(r)):
                continue
            free.append((s, round(x, 2), round(y, 2)))
print("courtyard-free spots", {s: sum(1 for a in free if a[0] == s) for s in FC1})
for n in want:
    og = [g for g, _ in own[n]]; to = STRtree(og); r = []
    for s, x, y in free:
        P = box(x - h, y - h, x + h, y + h); hit = set(); bad = False
        for k in tk[s].query(P.buffer(1.0)):
            g, m, hard, c = cu[s][int(k)]; m0 = m.split("#h")[0] if m != "#hole" else m
            if m0 == n:
                if m.endswith("#h") and g.distance(P) < .1:      # its own via under the pad: no via in a pad
                    bad = True; break
                continue
            if g.distance(P) < c - 1e-6:
                if hard:
                    bad = True; break
                hit.add(m0)
        if not bad:
            d = og[int(to.nearest(P))].distance(P); near = min([g.distance(P) for g, m, _ in bare[s] if m not in (n, "", "GND")] + [9])
            pw = max(0, 1.0 - near) * 5 if n == "VBAT" else 0             # VBAT: 1 mm from any signal pad
            r.append((round(len(hit) * .7 + d + pw, 2), s, x, y, round(d, 2), sorted(hit)))
    r.sort(); keep = []
    for a in r:
        if all(a[1] != k[1] or math.hypot(a[2] - k[2], a[3] - k[3]) > .8 for k in keep):
            keep.append(a)
        if len(keep) == 9:
            break
    print("==", n, len(r), "spots")
    for a in keep:
        P = box(a[2] - h, a[3] - h, a[2] + h, a[3] + h); o = min((g.distance(P), m, r) for g, m, r in bare[a[1]] if m != n and m)
        print("   %s (%.2f, %.2f) dist %.2f pushes %s | nearest other pad %.2f mm %s %s, screw hole %.1f mm" % (
            a[1], a[2], a[3], a[4], a[5], o[0], o[2], o[1], min(c.distance(P) for c in hs)))
sys.stdout.flush(); os._exit(0)
