"""Fab finishing on a routed BC46 board (Phase 2 + 3, 21 Dec 2026; study/FAB_FACTS.md). Run with KiCad's python:
    <KiCad python> tools/kpy.py tools/fab_finish.py <board dir> [--find-only]
Writes into <board dir>/BC46.kicad_pcb (work on a copy) and records fab_finish.json:
  1. stack-up JLC061612-1080 (6 L, 1.6 mm, 1 oz / 2 oz; layer thicknesses from JLC's quote page), ENIG finish;
  2. gen/jlc_rules.kicad_dru appended to the board's .kicad_dru (once);
  3. fiducials: 3 per face, 1.0 mm copper / 2.0 mm mask opening, in spots with no copper, via, silk or courtyard
     of that face within 1.6 mm, 3 mm or more from the edge and 2 mm from holes; the three spots that span the
     largest triangle; board-only, locked, out of the BOM and the position file. If a face has fewer than 3 such spots, none are placed there and the panel rails carry them
     (loop/check_dfa.py --panel);
  4. silkscreen: footprint text under JLC's minimum (1.0 mm high, 0.15 mm stroke) is hidden, or moved to the Fab
     layer if it is a drawing text (the assembly drawing carries them); silk segments over pads are left for loop/check_dfa.py to report.
"""
import json, math, os, re, sys
import pcbnew

D = sys.argv[1]
FIND_ONLY = "--find-only" in sys.argv
B46 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PCB = os.path.join(D, "BC46.kicad_pcb")
b = pcbnew.LoadBoard(PCB)
MM, T = pcbnew.FromMM, lambda v: v / 1e6
rec = {}

# ---------------------------------------------------------------- 3 fiducial spots per face
e = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = T(e.GetLeft()), T(e.GetTop()), T(e.GetRight()), T(e.GetBottom())
R_CLEAR, EDGE, HOLE = 1.6, 3.0, 2.0          # 1.0 mm mask-opening radius + 0.6 mm to the nearest copper / silk


def obstacles(side):
    cu = pcbnew.F_Cu if side == "F" else pcbnew.B_Cu
    silk = pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS
    cy = pcbnew.F_CrtYd if side == "F" else pcbnew.B_CrtYd
    obs, holes = [], []                      # (x0, y0, x1, y1) boxes, mm
    box = lambda bb: (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA" or t.IsOnLayer(cu):
            obs.append(box(t.GetBoundingBox()))
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(cu) or p.GetDrillSize().x > 0:
                obs.append(box(p.GetBoundingBox()))
            if p.GetDrillSize().x > 0:
                holes.append(box(p.GetBoundingBox()))
        c = f.GetCourtyard(cy)               # the whole body, not only its outline (fc40: a fiducial under the USB-C shell)
        if c.OutlineCount():
            obs.append(box(c.BBox()))
        for it in f.GraphicalItems():
            if it.GetLayer() in (silk, cy):
                obs.append(box(it.GetBoundingBox()))
        for txt in (f.Reference(), f.Value()):
            if txt.IsVisible() and txt.GetLayer() == silk:
                obs.append(box(txt.GetBoundingBox()))
    for d in b.GetDrawings():
        if d.GetLayer() in (silk, cu):
            obs.append(box(d.GetBoundingBox()))
    return obs, holes


def dist_box(x, y, bx):
    dx = max(bx[0] - x, 0, x - bx[2]); dy = max(bx[1] - y, 0, y - bx[3])
    return math.hypot(dx, dy)


def spots(side):
    obs, holes = obstacles(side)
    out = []
    y = Y0 + EDGE
    while y <= Y1 - EDGE:
        x = X0 + EDGE
        while x <= X1 - EDGE:
            if all(dist_box(x, y, o) >= R_CLEAR for o in obs) and all(dist_box(x, y, h) >= HOLE for h in holes):
                out.append((round(x, 2), round(y, 2)))
            x += 0.25
        y += 0.25
    return out


def best3(pts):
    if len(pts) < 3:
        return None, 0.0
    # corners first: the spot nearest each board corner, then the best triangle among a small candidate set
    cand = set()
    for cx, cy in ((X0, Y0), (X1, Y0), (X0, Y1), (X1, Y1), ((X0 + X1) / 2, Y0), ((X0 + X1) / 2, Y1),
                   (X0, (Y0 + Y1) / 2), (X1, (Y0 + Y1) / 2)):
        cand.add(min(pts, key=lambda p: math.hypot(p[0] - cx, p[1] - cy)))
    cand = list(cand)
    area = lambda a, b_, c: abs((b_[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b_[1] - a[1])) / 2
    best = max(((area(a, b_, c), (a, b_, c)) for i, a in enumerate(cand) for j, b_ in enumerate(cand) if j > i
                for c in cand[j + 1:]), default=(0, None))
    return best[1], best[0]


rec["fiducials"] = {}
lib = os.path.join(os.environ.get("KICAD_FPLIB", os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints")),
                   "Fiducial.pretty")
n_fid = 0
for side in ("F", "B"):
    pts = spots(side)
    tri, area = best3(pts)
    rec["fiducials"][side] = {"clear_spots": len(pts), "chosen": tri, "triangle_mm2": round(area, 1)}
    if tri and area > 25.0 and not FIND_ONLY:
        for (x, y) in tri:
            fp = pcbnew.FootprintLoad(lib, "Fiducial_1mm_Mask2mm")
            n_fid += 1
            fp.SetReference("FID%d" % n_fid)
            fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            b.Add(fp)
            if side == "B":
                fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT if hasattr(pcbnew, "FLIP_DIRECTION_LEFT_RIGHT") else False)
            fp.Reference().SetVisible(False)
            fp.Value().SetVisible(False)
            fp.SetBoardOnly(True); fp.SetExcludedFromPosFiles(True); fp.SetExcludedFromBOM(True)   # not in the schematic, not placed
            fp.SetLocked(True)

# ---------------------------------------------------------------- silk text under JLC's minimum: hidden
hidden = []
if not FIND_ONLY:
    for f in b.GetFootprints():
        for txt in [f.Reference(), f.Value()] + [t for t in f.GraphicalItems() if t.GetClass() in ("PCB_TEXT", "FP_TEXT")]:
            if txt.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and txt.IsVisible() and (
                    T(txt.GetTextHeight()) < 0.999 or T(txt.GetTextThickness()) < 0.149):
                if txt.GetClass() == "PCB_TEXT":         # KiCad 10 still checks a hidden footprint text: to the assembly layer
                    txt.SetLayer(pcbnew.F_Fab if txt.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Fab)
                else:
                    txt.SetVisible(False)
                hidden.append(f.GetReference())
rec["silk_text_hidden"] = sorted(set(hidden))
# Q1's pin-1 dot (FC, SOT-723) lies on R8's pad 2: moved up and to the right, clear of both parts' pads. Same dot, same corner.
rec["silk_moved"] = []
# silk lines that run past the board edge (a connector flush with it): cut 0.3 mm inside, or dropped when wholly outside
rec["silk_trimmed"] = {}
IN = (X0 + 0.3, Y0 + 0.3, X1 - 0.3, Y1 - 0.3)
for f in b.GetFootprints():
    for g in list(f.GraphicalItems()):
        if g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS) or g.GetClass() == "PCB_TEXT" or g.ShowShape() != "Line":
            continue
        (ax, ay), (bx, by) = [(T(q.x), T(q.y)) for q in (g.GetStart(), g.GetEnd())]
        if min(ax, bx) >= X0 and min(ay, by) >= Y0 and max(ax, bx) <= X1 and max(ay, by) <= Y1:
            continue                                                             # inside the edge: left as it is
        t0, t1 = 0.0, 1.0
        for d, q in ((ax - bx, ax - IN[0]), (bx - ax, IN[2] - ax), (ay - by, ay - IN[1]), (by - ay, IN[3] - ay)):
            if d == 0:
                t1 = t1 if q >= 0 else -1.0
            elif d < 0:
                t0 = max(t0, q / d)
            else:
                t1 = min(t1, q / d)
        n = rec["silk_trimmed"].setdefault(f.GetReference(), [0, 0])
        if t1 - t0 <= 0.05:
            f.Remove(g); n[1] += 1
        else:
            P = lambda t: pcbnew.VECTOR2I(MM(ax + t * (bx - ax)), MM(ay + t * (by - ay)))
            g.SetStart(P(t0)); g.SetEnd(P(t1)); n[0] += 1
q1 = b.FindFootprintByReference("Q1")
if q1 and "SOT-723" in q1.GetFPIDAsString() and not FIND_ONLY:
    for g in q1.GraphicalItems():
        if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != "PCB_TEXT" and g.ShowShape() == "Circle":
            c = g.GetBoundingBox().GetCenter(); p1 = q1.FindPadByNumber("1").GetPosition()
            g.Move(pcbnew.VECTOR2I(p1.x - MM(0.42) - c.x, p1.y - MM(0.47) - c.y)); rec["silk_moved"].append("Q1 pin-1 dot")

if not FIND_ONLY:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())        # the pours step back from the fiducials' mask openings
    b.Save(PCB)
    # ------------------------------------------------------------ stack-up (text edit: the board's setup block)
    s = open(PCB).read()
    ly = [("F.SilkS", '(type "Top Silk Screen")'), ("F.Paste", '(type "Top Solder Paste")'),
          ("F.Mask", '(type "Top Solder Mask") (thickness 0.0152) (epsilon_r 3.8)'),
          ("F.Cu", '(type "copper") (thickness 0.035)'),
          ("dielectric 1", '(type "prepreg") (thickness 0.1375) (material "1080 x2") (epsilon_r 3.9) (loss_tangent 0.02)'),
          ("In1.Cu", '(type "copper") (thickness 0.061)'),
          ("dielectric 2", '(type "core") (thickness 0.35) (material "FR4 NP-155F") (epsilon_r 4.4) (loss_tangent 0.02)'),
          ("In2.Cu", '(type "copper") (thickness 0.061)'),
          ("dielectric 3", '(type "prepreg") (thickness 0.325) (material "1080+7628+1080") (epsilon_r 4.2) (loss_tangent 0.02)'),
          ("In3.Cu", '(type "copper") (thickness 0.061)'),
          ("dielectric 4", '(type "core") (thickness 0.35) (material "FR4 NP-155F") (epsilon_r 4.4) (loss_tangent 0.02)'),
          ("In4.Cu", '(type "copper") (thickness 0.061)'),
          ("dielectric 5", '(type "prepreg") (thickness 0.1375) (material "1080 x2") (epsilon_r 3.9) (loss_tangent 0.02)'),
          ("B.Cu", '(type "copper") (thickness 0.035)'),
          ("B.Mask", '(type "Bottom Solder Mask") (thickness 0.0152) (epsilon_r 3.8)'),
          ("B.Paste", '(type "Bottom Solder Paste")'), ("B.SilkS", '(type "Bottom Silk Screen")')]
    st = "\t\t(stackup\n" + "".join('\t\t\t(layer "%s" %s)\n' % (n, a) for n, a in ly) + \
         '\t\t\t(copper_finish "ENIG")\n\t\t\t(dielectric_constraints no)\n\t\t)\n'
    s = re.sub(r"\t\t\(stackup\n.*?\n\t\t\)\n", "", s, flags=re.S)
    s = s.replace("\t(setup\n", "\t(setup\n" + st, 1)
    open(PCB, "w").write(s)
    rec["stackup"] = "JLC061612-1080 (er per JLC calculator class values; widths come from JLC's calculator, FAB_FACTS.md)"
    # ------------------------------------------------------------ JLC rules once
    dru = os.path.join(D, "BC46.kicad_dru")
    txt = open(dru).read()
    if "jlc_pth_annular" not in txt:
        open(dru, "a").write("\n" + open(os.path.join(B46, "gen", "jlc_rules.kicad_dru")).read())
    rec["jlc_rules"] = True
json.dump(rec, open(os.path.join(D, "fab_finish.json"), "w"), indent=1)
print(json.dumps(rec))
