#!/bin/sh
# gens/fc40/warm.sh <start dir> <spec.json> <tag> [rounds] [secs] [seed] : move parts on a routed board, drop what clashes, re-route. From bc46/.
K="$HOME/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/kpy.py"
G=gens/fc40; D=$G/m_$3; rm -rf $D; cp -R $G/$1 $D
$K tools/shrink_fc.py $G/$1/BC46.kicad_pcb $G/cad/netlist.json $2 $D/BC46.kicad_pcb 2>&1 | grep -v assert
$K $G/clear.py $D/BC46.kicad_pcb 2>&1 | grep -v assert
[ -n "$WNETS" ] && python3 $G/wide.py fc40 m_$3 m_$3 $WNETS --w ${PW:-0.5} | tail -3
sh tools/drc.sh $D/BC46.kicad_pcb $D/drc.json
[ -n "$PLACE_ONLY" ] && exit
caffeinate -i nice python3 tools/nego.py fc40 m_$3 --rounds ${4:-3} --secs ${5:-50} --jobs ${JOBS:-2} --free 3V3,3V3_VTX,3V3_RF --seed ${6:-1}
rm -rf $G/r_$3; cp -R $G/ng_best $G/r_$3
