#!/bin/sh
# sh gens/esc40/base.sh <dir>: the 40 mm board with only the rigid copper, plus the annealer's model and ties
. gens/esc40/env.sh; D=gens/esc40/$1; mkdir -p $D; S=gens/esc3/ng_tp
for f in BC46.kicad_dru BC46.kicad_pro BC46.kicad_prl BC46.kicad_sch BC46.kicad_sym fp-lib-table sym-lib-table; do cp $S/$f $D/; done; [ -d $D/BC46.pretty ] || cp -R $S/BC46.pretty $D/
kp tools/shrink_esc.py base $S/BC46.kicad_pcb $D/BC46.kicad_pcb $D/model.txt
cp $D/netlist.json gens/esc40/cad/netlist.json
(cd $D && python3 ../tools/mkextra.py ${2:-0.08} > extra.txt)
sh tools/drc.sh $D/BC46.kicad_pcb $D/drc.json; python3 gens/esc40/tools/viol.py $D/drc.json $D/model.txt | cut -c1-250 | head
kp loop/check_esc_current.py $D/BC46.kicad_pcb | grep -v "^PASS  [QE]"
