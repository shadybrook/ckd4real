#!/bin/sh
# sh gens/esc40/trial.sh <base dir> <name> <floor file> <anneal secs> <seed> [grow] [nego secs]: anneal, place, DRC, route from nothing
. gens/esc40/env.sh; B=gens/esc40/$1; N=$2; T=gens/esc40/t_$N; mkdir -p $T
for f in BC46.kicad_dru BC46.kicad_pro BC46.kicad_prl fp-lib-table sym-lib-table netlist.json; do cp $B/$f $T/; done; [ -d $T/BC46.pretty ] || cp -R $B/BC46.pretty $T/
(cd $B && python3 ../tools/mkextra.py ${6:-0.08}) > $T/extra.txt; [ "$3" = "-" ] || cat $3 >> $T/extra.txt
nice gens/esc40/tools/pa $B/model.txt $T/extra.txt $T/pl.txt $4 $5 ${T0:-8} $START
kp tools/shrink_esc.py place $B/BC46.kicad_pcb $T/pl.txt $T/BC46.kicad_pcb
sh tools/drc.sh $T/BC46.kicad_pcb $T/drc.json; python3 gens/esc40/tools/viol.py $T/drc.json | cut -c1-230 | head -12
