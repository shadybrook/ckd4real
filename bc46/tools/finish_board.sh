#!/bin/sh
# Assembly finishing of a routed board, on a copy (22 Dec 2026). From bc46/:
#   sh tools/finish_board.sh <gen> <routed dir> <out dir> [approved edits.json]      e.g.  esc3 ng_tp fin gens/esc3/r94.json
# Copies gens/<gen>/<routed dir>, applies the edits, fab_finish.py (stack-up, JLC rules, fiducials, silk), silk_labels.py,
# then the DRC under the OLD rules file too: gen/jlc_rules.kicad_dru must add checks, never relax one.
set -e
G=gens/$1; D=$G/$3; [ -e "$D" ] && { echo "$D exists: pick a new name"; exit 1; }
K="$HOME/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/kpy.py"
q() { grep -v "assert\|Debug" || true; }
cp -R "$G/$2" "$D"; rm -f "$D"/*.rf_tmp.*
(cd "$G" && python3 -c "import sys, json; sys.path.insert(0, 'gen'); import bc46; json.dump(bc46.SILK, open('cad/silk.json', 'w'), indent=1)") >/dev/null
[ -n "$4" ] && $K tools/nego_surgery.py "$D/BC46.kicad_pcb" "$4" 2>&1 | q
T=$(mktemp -d); cp "$D/BC46.kicad_dru" "$T/old.dru"
$K tools/fab_finish.py "$D" 2>&1 | q
$K tools/silk_labels.py "$D/BC46.kicad_pcb" "$G/cad/silk.json" "$D/silk_labels.json" 2>&1 | q
cp -R "$D" "$T/b"; cp "$T/old.dru" "$T/b/BC46.kicad_dru"; printf "old rules: "; sh tools/drc.sh "$T/b/BC46.kicad_pcb" "$T/o.json"
printf "new rules: "; sh tools/drc.sh "$D/BC46.kicad_pcb" "$D/drc.json"
rm -rf "$T"
