#!/bin/sh
# gens/fc40/place.sh <spec.json> <out dir> [source dir]: placed 40 mm board from fc9/ng_tp (or [source]) + DRC. From bc46/.
K="$HOME/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/kpy.py"
G=$(dirname "$0"); D=$G/$2; SRC=${3:-gens/fc9/ng_tp}
rm -rf "$D"; mkdir -p "$D"
for f in BC46.kicad_pro BC46.kicad_dru BC46.kicad_sch BC46.kicad_sym fp-lib-table sym-lib-table netlist.xml; do cp "$SRC/$f" "$D/"; done
cp -R "$SRC/BC46.pretty" "$D/"; cp $G/cad/netlist.json "$D/"
$K tools/shrink_fc.py $SRC/BC46.kicad_pcb gens/fc9/cad/netlist.json "$1" "$D/BC46.kicad_pcb" 2>&1 | grep -v assert
sh tools/drc.sh "$D/BC46.kicad_pcb" "$D/drc.json"
