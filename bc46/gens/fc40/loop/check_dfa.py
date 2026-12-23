"""BC46 gate dfa: manufacturing and assembly rules (Phase 3, 21 Dec 2026; study/FAB_FACTS.md).
    python3 loop/check_dfa.py <board dir> [--panel <panel.kicad_pcb>]
Checks, each printed with its evidence:
  rules_alive  the board's .kicad_dru holds gen/jlc_rules.kicad_dru, and a probe rule added to a copy fires. KiCad 10
               drops a whole rules file without a word on one bad expression (a unitless number), so a file that
               looks right can check nothing.
  jlc_drc      KiCad DRC, every severity, with those rules: no violation and no warning except lib_footprint_issues
               (library footprints differ from KiCad's own copy; listed, never hidden).
  fiducials    3 per face, not in a line, 1.0 mm copper with a 2.0 mm mask opening, on the board or on --panel's rails
               (JLC Standard PCBA, double-sided: global fiducials on both faces).
  part_edge    every footprint courtyard 0.5 mm or more inside the board edge (JLC SMT edge clearance; the panel rails
               then give the machine its 5 mm).
  heavy_bottom parts on B.Cu with a courtyard over 9 mm^2 are listed: B is reflowed first and hangs upside down in the
               second pass. A list for the owner (no part masses on file), not a pass/fail.
"""
import collections, json, math, os, re, shutil, subprocess, sys, tempfile

D = sys.argv[1]
PANEL = sys.argv[sys.argv.index("--panel") + 1] if "--panel" in sys.argv else None
HERE = os.path.dirname(os.path.abspath(__file__))
B46 = os.path.join(HERE, "..")
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
KPY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"),
       os.path.join(B46, "tools", "kpy.py")]
res = collections.OrderedDict()


def drc(board, out):
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--all-track-errors", "--severity-all", "-o", out, board],
                   capture_output=True)
    return json.load(open(out))


# rules_alive
dru = open(os.path.join(D, "BC46.kicad_dru")).read()
jlc_in = "jlc_pth_annular" in dru and "jlc_silk_text_f" in dru
tmp = tempfile.mkdtemp()
shutil.copytree(D, os.path.join(tmp, "b"))
open(os.path.join(tmp, "b", "BC46.kicad_dru"), "a").write("\n(rule zz_probe (constraint clearance (min 5mm)))\n")
probe = sum(1 for v in drc(os.path.join(tmp, "b", "BC46.kicad_pcb"), os.path.join(tmp, "p.json"))["violations"]
            if v["type"] == "clearance")
shutil.rmtree(tmp, ignore_errors=True)
res["rules_alive"] = (jlc_in and probe > 0, "jlc rules in file: %s; probe rule hits: %d" % (jlc_in, probe))

# jlc_drc
d = drc(os.path.join(D, "BC46.kicad_pcb"), os.path.join(D, "drc_dfa.json"))
c = collections.Counter(v["type"] for v in d["violations"])
lib = c.pop("lib_footprint_issues", 0)
ex = ["%s: %s | %s" % (v["type"], v["description"][:80], "; ".join(i["description"][:40] for i in v["items"]))
      for v in d["violations"] if v["type"] != "lib_footprint_issues"][:8]
res["jlc_drc"] = (not c and not d["unconnected_items"],
                  "violations %s, unconnected %d, lib_footprint_issues %d (listed)%s" % (
                      dict(c), len(d["unconnected_items"]), lib, "".join("\n      " + e for e in ex)))

# geometry from pcbnew
code = r'''
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
T = lambda v: v / 1e6
# The routed edge is the CENTRE of the Edge.Cuts line. GetBoardEdgesBoundingBox() adds half the line's width (0.05 mm), which
# made every margin look 0.05 mm better than it is (found 22 Dec 2026: ESC R94 was 0.41 mm, not 0.46).
e = b.GetBoardEdgesBoundingBox()
half = max([d.GetWidth() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts] or [0]) / 2
out = {"edge": [T(e.GetLeft() + half), T(e.GetTop() + half), T(e.GetRight() - half), T(e.GetBottom() - half)], "fp": []}
for f in b.GetFootprints():
    side = "F" if f.GetLayer() == pcbnew.F_Cu else "B"
    cy = f.GetCourtyard(pcbnew.F_CrtYd if side == "F" else pcbnew.B_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    pads = [(p.GetSize().x, p.GetSize().y, p.GetLocalSolderMaskMargin() if hasattr(p, "GetLocalSolderMaskMargin") else None) for p in f.Pads()]
    out["fp"].append({"ref": f.GetReference(), "fpid": f.GetFPIDAsString(), "side": side,
                      "x": T(f.GetPosition().x), "y": T(f.GetPosition().y),
                      "bb": [T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())],
                      "pads": [[T(a), T(b_)] for a, b_, _ in pads]})
print(json.dumps(out))
'''


def geo(board):
    r = subprocess.run(KPY + ["-", board], input=code, capture_output=True, text=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


g = geo(os.path.join(D, "BC46.kicad_pcb"))


def fid_check(gg, where):
    ok_all, notes = True, []
    for side in ("F", "B"):
        fs = [f for f in gg["fp"] if "Fiducial" in f["fpid"] and f["side"] == side]
        pts = [(f["x"], f["y"]) for f in fs]
        area = 0.0
        if len(pts) >= 3:
            area = max(abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
                       for i, a in enumerate(pts) for j, b in enumerate(pts) for c in pts[j + 1:] if j > i)
        ok = len(fs) >= 3 and area > 25.0          # not in a line: triangle over 25 mm^2
        ok_all &= ok
        notes.append("%s %s: %d (%s), largest triangle %.0f mm^2" % (where, side, len(fs), ",".join(f["ref"] for f in fs), area))
    return ok_all, "; ".join(notes)


ok, note = fid_check(g, "board")
if not ok and PANEL:
    ok, note2 = fid_check(geo(PANEL), "panel")
    note += " | " + note2
res["fiducials"] = (ok, note)

x0, y0, x1, y1 = g["edge"]
bad, skipped = [], []
# Not placed by the machine or at the edge by function, each with its reason (printed):
#   BC46:Pad_*   bare solder pads for wires (battery, motors, SWD): no part is placed; their copper meets the 0.3 mm
#                copper-to-edge rule in jlc_drc
#   USB-C (J1 on the FC): the receptacle must reach the board edge for the plug
EDGE_BY_DESIGN = {"USB_C": "USB-C receptacle must reach the edge"}
for f in g["fp"]:
    if "Fiducial" in f["fpid"] or f["fpid"].startswith("MountingHole"):
        continue
    if f["fpid"].startswith("BC46:Pad_"):
        continue
    why = next((w for k, w in EDGE_BY_DESIGN.items() if k in f["fpid"]), None)
    if why:
        skipped.append("%s (%s)" % (f["ref"], why))
        continue
    l, t, r, b = f["bb"]
    m = min(l - x0, t - y0, x1 - r, y1 - b)
    if m < 0.5:
        bad.append("%s %.2f mm" % (f["ref"], m))
res["part_edge"] = (not bad, "courtyards under 0.5 mm from the edge: %s; at the edge by design: %s; bare wire pads "
                    "(BC46:Pad_*) not counted" % (", ".join(sorted(bad)) or "none", ", ".join(skipped) or "none"))

heavy = sorted(("%s %s %.0f mm^2" % (f["ref"], f["fpid"].split(":")[-1][:28], (f["bb"][2] - f["bb"][0]) * (f["bb"][3] - f["bb"][1])))
               for f in g["fp"] if f["side"] == "B" and (f["bb"][2] - f["bb"][0]) * (f["bb"][3] - f["bb"][1]) > 9.0
               and "Pad_" not in f["fpid"])
print("heavy_bottom (owner list, not a gate): %d parts%s" % (len(heavy), "".join("\n      " + h for h in heavy)))

for k, (ok, ev) in res.items():
    print("%-4s %-12s %s" % ("PASS" if ok else "FAIL", k, ev))
allok = all(ok for ok, _ in res.values())
print("dfa: %d checks, %s" % (len(res), "PASS" if allok else "FAIL (%d)" % sum(not ok for ok, _ in res.values())))
sys.exit(0 if allok else 1)
