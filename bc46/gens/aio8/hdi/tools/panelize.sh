#!/bin/zsh
# JLC Standard PCBA panel of one BC46 board (Phase 3, 21 Dec 2026; study/FAB_FACTS.md). KiKit 1.8.1 (MIT, pip --user
# into KiCad's python 3.9, owner OK 21 Dec 2026).
#   tools/panelize.sh <board dir> <out.kicad_pcb> [label, e.g. BC46-ESC]
# Why a panel: JLC Standard PCBA (double-sided, 0201) needs at least 70 x 70 mm; a 46 mm board alone is too small.
#   - 1 x 2 boards, 2 mm apart: 94 x 72 mm
#   - rails top and bottom, 10 mm, 3 mm from the boards: 46 + 2*3 + 2*10 = 72 mm (>= 70)
#   - 3 NPTH tooling holes 2.0 mm (JLC SMT panels), 2.5 mm from the rail edge
#   - 3 fiducials per face on the rails, 1.0 mm copper / 2.0 mm mask opening, in an L (not symmetric)
#   - mousebite tabs, 3 mm, at x 4.5 and 41.5 mm on the top and bottom edges (4 per board), none on the sides: 0.6 mm holes (JLC mouse-bite guide: sets of 5-8 holes of
#     0.6 mm), 0.9 mm pitch. Not on the side edges: the ESC motor pads sit there, 0.2 mm from the
#     edge, and breakaway nubs and depaneling stress belong away from pads and ceramic capacitors.
# Uses tools/kpy.py (os._exit after the run: no KiCad 10 exit crash).
set -u
cd "$(dirname "$0")/.."
SRC=$1; OUT=$2; LABEL=${3:-BC46}
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
TMP=$(mktemp -d)
cp -R $SRC/. $TMP/
$PY tools/kpy.py - <<EOF 2>&1 | grep -v -E "Debug: Adding duplicate|assert \"\"traits\"\""
import os, runpy, sys, pcbnew
import kikit
# Tab annotations (kikit:Tab) on a copy of the board: 4 tabs per board, x = 4.5 and 41.5 mm on the top and bottom
# edges (outside the M3 holes, clear of the FC's USB-C J1 at x 18-27, the ESC battery pads at x 19-27 and the FC's
# bottom pads). Origin 0.5 mm outside the edge (KiKit refuses one inside); the ray points INTO the board (kikit substrate.tab): -90 = down at the top edge, 90 = up at the bottom.
src = os.path.join("$TMP", "BC46.kicad_pcb")
b = pcbnew.LoadBoard(src)
e = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = e.GetLeft(), e.GetTop(), e.GetRight(), e.GetBottom()
lib = os.path.join(os.path.dirname(kikit.__file__), "resources", "kikit.pretty")
k = 0
for xmm in (4.5, 41.5):
    for y, rot in ((Y0 - pcbnew.FromMM(0.5), -90), (Y1 + pcbnew.FromMM(0.5), 90)):
        fp = pcbnew.FootprintLoad(lib, "Tab")
        fp.SetFPIDAsString("kikit:Tab")
        k += 1
        fp.SetReference("KKTAB%d" % k)
        fp.SetPosition(pcbnew.VECTOR2I(X0 + pcbnew.FromMM(xmm), y))
        fp.SetOrientationDegrees(rot)
        b.Add(fp)
b.Save(src)
sys.argv = ["kikit", "panelize",
    "--layout", "grid; rows: 1; cols: 2; space: 2mm",
    "--tabs", "annotation",
    "--cuts", "mousebites; drill: 0.6mm; spacing: 0.9mm; offset: 0.2mm; prolong: 0.5mm",
    "--framing", "railstb; width: 10mm; space: 3mm",
    "--tooling", "3hole; hoffset: 2.5mm; voffset: 2.5mm; size: 2mm",
    "--fiducials", "3fid; hoffset: 5mm; voffset: 5mm; coppersize: 1mm; opening: 2mm",
    "--text", "simple; text: $LABEL panel; anchor: mt; voffset: 6mm; hjustify: center; vjustify: center",
    "--post", "millradius: 1mm",
    src, "$OUT"]
runpy.run_module("kikit.ui", run_name="__main__")
EOF
rm -r "$TMP"
[[ -s $OUT ]] || { echo "no panel written"; exit 1; }
echo "panel: $OUT"
