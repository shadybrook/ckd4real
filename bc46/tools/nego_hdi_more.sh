#!/bin/zsh
# Another pass on an HDI board: only its open nets (and what they collide with) are routed again. Kept if no worse.
#   zsh tools/nego_hdi_more.sh <gen id> <dir> <out dir> [seed] [secs]
set -eu
K=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3; G=gens/$1; W=$G/w_$3
rm -rf $W $G/$3; mkdir -p $W; cp -R $G/$2 $G/$3
clang -O3 -march=native -ffast-math -w -DNL=5 -DBW=46 -o $W/nego tools/nego_hdi.c -lm
sh tools/drc.sh $G/$2/BC46.kicad_pcb $G/$3/drc.json > /dev/null; $K tools/kpy.py tools/nego_extract.py $G/$2/BC46.kicad_pcb $G/$3/drc.json $G/cad/netlist.json $W/in.txt 3V3,3V3_ESC,3V3_VTX,3V3_RF 2>&1 | grep "open net\|extracted"
nice $W/nego $W/in.txt $W/o ${5:-40} ${4:-7} 25 0.3 | grep -v "^it"; $K tools/kpy.py tools/hdi_apply.py $G/$2/BC46.kicad_pcb $W/in.txt $W/o $G/$3/BC46.kicad_pcb 2>&1 | grep applied
$K tools/dangling.py $G/$3/BC46.kicad_pcb 2>/dev/null | tail -1; sh tools/drc.sh $G/$3/BC46.kicad_pcb $G/$3/drc.json
