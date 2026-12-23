#!/bin/sh
# sh gens/esc40/put.sh <base> <placement> <extra> <name>: polish (hard rules at full weight), place, DRC, via room
. gens/esc40/env.sh; B=gens/esc40/$1; T=gens/esc40/t_$4; mkdir -p $T
for f in BC46.kicad_dru BC46.kicad_pro BC46.kicad_prl BC46.kicad_sch BC46.kicad_sym fp-lib-table sym-lib-table netlist.json; do cp $B/$f $T/; done; [ -d $T/BC46.pretty ] || cp -R $B/BC46.pretty $T/
cp $3 $T/extra.txt; PA_W=1 PA_R=0.05 nice gens/esc40/tools/pa $B/model.txt $T/extra.txt $T/pl.txt ${5:-25} 7 1.0 $2
kp tools/shrink_esc.py place $B/BC46.kicad_pcb $T/pl.txt $T/BC46.kicad_pcb | grep -v ": 4$"
sh tools/drc.sh $T/BC46.kicad_pcb $T/drc.json; python3 gens/esc40/tools/viol.py $T/drc.json | cut -c1-230 | head -12
nice zsh tools/viaroom.sh esc40 t_$4 3V3_ESC 2>&1 | grep -v "assert\|Debug\|^DRC"
