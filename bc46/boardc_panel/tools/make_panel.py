"""Board C (QFC-C) order panel for JLC Standard PCBA: 1 x 2 boards, 74 x 72 mm (JLC minimum 70 x 70). 24 Dec 2026.
    <KiCad python> bc46/tools/kpy.py bc46/boardc_panel/tools/make_panel.py
Reads hw/board-c only; works on a copy and writes bc46/boardc_panel/ only. KiKit 1.8.1. Nothing is uploaded.
Same construction as the BC46 pair's panels (tools/panelize.sh in the fork): 2 mm between boards, rails top and bottom,
3 tooling holes of 2.0 mm, 3 fiducials per face, breakaway holes of 0.6 mm centred 0.25 mm OUTSIDE the board edge.
JLC page read 24 Dec 2026: tabs with breakaway holes 5 mm or wider, fiducial centres 3.85 mm from the panel edge.
Board C differs: rails 15 mm, tabs at x 4.0 and 32.0 mm. That is beside the mounting holes, clear of the ESC plug (J2,
bottom), VTX plug (J3, top), USB-C (J1, left edge) and the edge pads (nearest P3 at 6.6, P13 at 7.0, P17 at 27.6 mm).
"""
import glob, os, runpy, shutil, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
CAD = os.path.join(OUT, "..", "..", "hw", "board-c", "cad")
PANEL = os.path.join(OUT, "QFC-C-panel.kicad_pcb")
os.environ["KICAD_FPLIB"] = os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints")
MM = pcbnew.FromMM

if len(sys.argv) > 1 and sys.argv[1] == "finish":
    b = pcbnew.LoadBoard(PANEL)
    n = 0
    for f in b.GetFootprints():             # courtyards on the mechanical holes: the panel's DRC then keeps parts away
        if not f.GetReference().startswith("KiKit_"):
            continue
        for p in f.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                continue
            for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                c = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_CIRCLE)
                c.SetStart(p.GetPosition())
                c.SetEnd(p.GetPosition() + pcbnew.VECTOR2I(p.GetDrillSize().x // 2 + MM(0.05), 0))
                c.SetLayer(layer)
                c.SetWidth(MM(0.05))
                f.Add(c)
            n += 1
    b.GetDesignSettings().SetAuxOrigin(pcbnew.VECTOR2I(0, 0))   # KiKit moves it to the panel corner
    b.Save(PANEL)
    print("courtyards on %d mechanical holes" % n)
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="qfcpanel.")
src = os.path.join(tmp, "QFC-C.kicad_pcb")
for f in ("QFC-C.kicad_pcb", "QFC-C.kicad_pro"):
    shutil.copy(os.path.join(CAD, f), tmp)
import kikit
b = pcbnew.LoadBoard(src)
e = b.GetBoardEdgesBoundingBox()
lib = os.path.join(os.path.dirname(kikit.__file__), "resources", "kikit.pretty")
k = 0
for xmm in (4.0, 32.0):
    # origin 0.5 mm outside the edge; the ray points into the board: -90 down at the top edge, 90 up at the bottom
    for y, rot in ((e.GetTop() - MM(0.5), -90), (e.GetBottom() + MM(0.5), 90)):
        fp = pcbnew.FootprintLoad(lib, "Tab")
        fp.SetFPIDAsString("kikit:Tab")
        k += 1
        fp.SetReference("KKTAB%d" % k)
        fp.SetPosition(pcbnew.VECTOR2I(MM(100 + xmm), y))
        fp.SetOrientationDegrees(rot)
        for t in fp.GraphicalItems():
            if hasattr(t, "GetText") and t.GetText().startswith("KIKIT:"):
                t.SetText("KIKIT: width: 5mm")
        b.Add(fp)
b.Save(src)
# kpy.py leaves without KiCad's clean-up, so an old lock can stay and stop KiKit saving the project (24 Dec 2026)
LOCK = os.path.join(OUT, "~QFC-C-panel.kicad_pro.lck")
for f in glob.glob(os.path.splitext(PANEL)[0] + ".kicad_*") + glob.glob(LOCK):
    os.remove(f)
sys.argv = ["kikit", "panelize",
    "--layout", "grid; rows: 1; cols: 2; space: 2mm",
    "--tabs", "annotation",
    "--cuts", "mousebites; drill: 0.6mm; spacing: 1.1mm; offset: -0.25mm; prolong: 0mm",
    "--framing", "railstb; width: 15mm; space: 3mm",
    "--tooling", "3hole; hoffset: 2.5mm; voffset: 2.5mm; size: 2mm",
    "--fiducials", "3fid; hoffset: 7mm; voffset: 3.85mm; coppersize: 1mm; opening: 2mm",
    "--text", "simple; text: QFC-C panel; anchor: mt; voffset: 7mm; hjustify: center; vjustify: center",
    "--post", "millradius: 1mm", src, PANEL]
try:
    runpy.run_module("kikit.ui", run_name="__main__")
except SystemExit as x:
    if x.code:
        raise
shutil.rmtree(tmp)
# the board has no rule file of its own; the panel is checked with the pair's shared JLC rules
own = os.path.join(CAD, "QFC-C.kicad_dru")
rules = open(own).read() if os.path.exists(own) else "(version 1)\n"
open(os.path.splitext(PANEL)[0] + ".kicad_dru", "w").write(rules + open(os.path.join(HERE, "jlc_rules.kicad_dru")).read())
r = subprocess.run([sys.executable, os.path.join(OUT, "..", "tools", "kpy.py"), os.path.abspath(__file__), "finish"],
                   capture_output=True, text=True)
print(r.stdout.strip() or r.stderr[-800:])
for f in glob.glob(LOCK) + glob.glob(os.path.splitext(PANEL)[0] + ".kicad_prl"):
    os.remove(f)
# Board C's own settings, always: without them KiCad checks against its defaults
shutil.copy(os.path.join(CAD, "QFC-C.kicad_pro"), os.path.splitext(PANEL)[0] + ".kicad_pro")
sys.exit(r.returncode)
