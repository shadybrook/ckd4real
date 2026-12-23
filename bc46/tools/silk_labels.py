"""Pad labels, board name and forward arrow on the silkscreen, at JLC's minimum (1.0 mm high, 0.15 mm stroke). 22 Dec 2026.
    <KiCad python> tools/kpy.py tools/silk_labels.py <board.kicad_pcb> <silk.json> <report.json>
silk.json is the generator's SILK (title, labels by pad). Replaces gen/pcb_build.py silk(), whose 0.8 mm text JLC rejects.
Run after tools/fab_finish.py (labels keep clear of the fiducials). Runs again safely: board-level silk is dropped first.
A label goes on its pad's own face, 0.8 wide x 1.0 high, level or turned 90 degrees, at the nearest spot where
  - it is 0.15 mm (+0.03) from every solder-mask opening and 0.4 mm inside the board edge, off screw heads and fiducials,
  - it is not under any part's body, nor on other silk,
  - its own pad is the nearest wire / test pad, by 0.25 mm or more (battery pads: 1.5 mm), so no label can be read as its
    neighbour's.
A label with no such spot shares one with a pad within 2 mm: the same text ("5V"), or the pair in the order the eye meets
them ("E3D/C"). If that fails too it is reported, not squeezed in.
"""
import json, os, sys, pcbnew
from shapely.geometry import box, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
f, sj, out = sys.argv[1:4]; b = pcbnew.LoadBoard(f); S = json.load(open(sj)); T = lambda v: v / 1e6 - 100.0
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x + 100.0), pcbnew.FromMM(y + 100.0))
SILK = {"F": pcbnew.F_SilkS, "B": pcbnew.B_SilkS}; MASK = {"F": pcbnew.F_Mask, "B": pcbnew.B_Mask}
for d in [d for d in b.GetDrawings() if d.GetLayer() in SILK.values()]:
    b.Delete(d)
FAB = {"F": pcbnew.F_Fab, "B": pcbnew.B_Fab}
bbx = lambda q, m=0.0: box(T(q.GetLeft()) - m, T(q.GetTop()) - m, T(q.GetRight()) + m, T(q.GetBottom()) + m)
hard = {"F": [], "B": []}; vias = []; W = {"F": {}, "B": {}}; fps = {}
for fp in b.GetFootprints():
    sd = "B" if fp.IsFlipped() else "F"; ref = fp.GetReference(); fps[ref] = (fp, sd)
    for p in fp.Pads():
        for s in "FB":
            if p.IsOnLayer(MASK[s]):
                hard[s].append(bbx(p.GetBoundingBox(), 0.18 + max(0, p.GetSolderMaskExpansion(MASK[s]) / 1e6)))
    if ref.startswith("H"):
        c = Point(T(fp.GetPosition().x), T(fp.GetPosition().y)).buffer(3.1); hard["F"].append(c); hard["B"].append(c)
    elif ref.startswith("FID"):
        hard[sd].append(bbx(fp.GetBoundingBox(False), 0.1))
    elif ref.startswith("P") and ref[1:].isdigit():
        W[sd][ref] = bbx(next(iter(fp.Pads())).GetBoundingBox())
    else:
        g = [i.GetBoundingBox() for i in fp.GraphicalItems() if i.GetLayer() == FAB[sd] and i.GetClass() != "PCB_TEXT"]
        if g:
            hard[sd].append(unary_union([bbx(q) for q in g]).envelope)
    for i in fp.GraphicalItems():
        if i.GetLayer() in SILK.values() and (i.GetClass() != "PCB_TEXT" or i.IsVisible()):
            hard["F" if i.GetLayer() == SILK["F"] else "B"].append(bbx(i.GetBoundingBox(), 0.18))
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        vias.append(Point(T(t.GetPosition().x), T(t.GetPosition().y)).buffer(0.1))
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); q = ps.BBox()
X0, Y0, X1, Y1 = T(q.GetLeft()), T(q.GetTop()), T(q.GetRight()), T(q.GetBottom())
U = {s: unary_union(hard[s]) for s in "FB"}; PU = {s: prep(U[s]) for s in "FB"}; VU = prep(unary_union(vias))
used = {"F": [], "B": []}


def text(s, sd, ang, w=0.8):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(SILK[sd]); t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(w), pcbnew.FromMM(1.0)))
    t.SetTextThickness(pcbnew.FromMM(0.15)); t.SetTextAngleDegrees(ang); t.SetMirrored(sd == "B")
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); t.SetPosition(P(0, 0))
    o = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(o, SILK[sd], 0, pcbnew.FromMM(0.01), pcbnew.ERROR_OUTSIDE); r = o.BBox()
    return t, (T(r.GetLeft()), T(r.GetTop()), T(r.GetRight()), T(r.GetBottom()))        # the ink's box, text at (0, 0)


def ok(g, sd):
    x1, y1, x2, y2 = g.bounds
    return x1 >= X0 + .4 and y1 >= Y0 + .4 and x2 <= X1 - .4 and y2 <= Y1 - .4 and not PU[sd].intersects(g)


def sites(refs, label, reach=5.0, step=0.1):
    fp, sd = fps[refs[0]]; own = unary_union([W[sd][r] for r in refs]).envelope; oth = [g for r, g in W[sd].items() if r not in refs]
    res = []; cx, cy = own.centroid.x, own.centroid.y; gap = 1.5 if label.startswith("BAT") else 0.25
    for ang in (0, 90):
        _, (l, t, r, bt) = text(label, sd, ang); n = int(reach / step)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x, y = cx + i * step, cy + j * step; g = box(x + l, y + t, x + r, y + bt); d = own.distance(g)
                if d > 2.5 or not ok(g, sd):
                    continue
                o = min((h.distance(g) for h in oth), default=9)
                if o < d + gap:
                    continue
                off = min(abs(g.centroid.x - cx), abs(g.centroid.y - cy))      # in line with its pad reads best
                res.append((d + .25 * off + (.15 if ang else 0) + (.2 if VU.intersects(g) else 0), round(x, 3), round(y, 3), ang, g, round(d, 2)))
    return sorted(res, key=lambda v: v[:4])


L = {(r,): l for r, l in S["labels"].items() if r in fps}; C = {k: sites(k, l) for k, l in L.items()}; rep = {"placed": {}, "no_spot": []}
for k in [k for k in C if not C[k]]:
    sd = fps[k[0]][1]; me = W[sd][k[0]].centroid
    near = sorted((W[sd][o[0]].centroid.distance(me), o) for o in L if len(o) == 1 and o != k and fps[o[0]][1] == sd)
    for d, o in near:
        if d > 2.0 or L[k][:-1] != L[o][:-1]:
            continue
        a, c = sorted((k, o), key=lambda v: (W[sd][v[0]].centroid.x * (-1 if sd == "B" else 1), W[sd][v[0]].centroid.y))
        both = L[a] if L[a] == L[c] else L[a] + "/" + L[c][-1]; new = sites(a + c, both)
        if new:
            for q in (k, o):
                L.pop(q); C.pop(q)
            L[a + c], C[a + c] = both, new
            break
for k in sorted(C, key=lambda k: (len(C[k]), k)):                        # the most cramped label picks first
    sd = fps[k[0]][1]; s = next((v for v in C[k] if all(v[4].distance(u) >= .15 for u in used[sd])), None)
    if not s:
        rep["no_spot"].append(["+".join(k), L[k], sd, len(C[k])]); continue
    t, _ = text(L[k], sd, s[3]); t.SetPosition(P(s[1], s[2])); b.Add(t); used[sd].append(s[4])
    rep["placed"]["+".join(k)] = [L[k], sd, s[1], s[2], s[3], s[5]]
# board name (whole, else without its description) with the forward arrow above it, as near the middle as it fits
rep["title"] = None
for name in (S["title"], S["title"].split("  ")[0]):
    for sd in "FB":
        for ang in (0, 90):
            _, (l, t, r, bt) = text(name, sd, ang); best = None
            for i in range(5, int((X1 - X0) * 4)):
                for j in range(5, int((Y1 - Y0) * 4)):
                    x, y = X0 + i * .25, Y0 + j * .25; g = box(x + l, y + t, x + r, y + bt)
                    if ok(g, sd) and all(g.distance(u) >= .3 for u in used[sd]) and not VU.intersects(g):
                        c = abs(x - (X0 + X1) / 2) + abs(y - (Y0 + Y1) / 2)
                        if best is None or c < best[0]:
                            best = (c, x, y, g)
            if best and not rep["title"]:
                tt, _ = text(name, sd, ang); tt.SetPosition(P(*best[1:3])); b.Add(tt); used[sd].append(best[3]); rep["title"] = [name, sd, *best[1:3], ang]
rep["arrow"] = None
for sd in "FB":
    best = None
    for i in range(5, int((X1 - X0) * 4)):
        for j in range(5, int((Y1 - Y0) * 4)):
            x, y = X0 + i * .25, Y0 + j * .25; g = box(x - .9, y - .9, x + .9, y + .9)
            if ok(g, sd) and all(g.distance(u) >= .3 for u in used[sd]):
                c = abs(x - (X0 + X1) / 2) + .5 * (y - Y0)
                if best is None or c < best[0]:
                    best = (c, x, y, g)
    if best:
        x, y = best[1:3]; a = pcbnew.PCB_SHAPE(b); a.SetShape(pcbnew.SHAPE_T_POLY); a.SetLayer(SILK[sd]); a.SetFilled(True); a.SetWidth(pcbnew.FromMM(.15))
        a.SetPolyPoints([P(x, y - .75), P(x - .75, y + .75), P(x + .75, y + .75)]); b.Add(a); used[sd].append(best[3]); rep["arrow"] = [sd, x, y]; break
json.dump(rep, open(out, "w"), indent=1); b.Save(f)
print("labels: %d placed, no spot: %s; title %s; arrow %s" % (len(rep["placed"]), rep["no_spot"] or "none", rep["title"], rep["arrow"]))
sys.stdout.flush(); os._exit(0)
