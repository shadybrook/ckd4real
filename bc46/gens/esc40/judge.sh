#!/bin/zsh
# zsh gens/esc40/judge.sh <dir under gens/esc40> [secs] [seed] [price cap] [history]: one router run on a placement, no KiCad afterwards; prints what stays open
. gens/esc40/env.sh; D=gens/esc40/$1; J=$D/judge; mkdir -p $J
kp tools/nego_extract.py $D/BC46.kicad_pcb $D/drc.json $D/netlist.json $J/in.txt 3V3_ESC > $J/ex.log
[ -x $J/n ] || clang -O3 -march=native -ffast-math -w -DNL=4 -DBW=40 -o $J/n tools/nego.c -lm
nice $J/n $J/in.txt $J/out.txt ${2:-60} ${3:-1000} ${4:-15} ${5:-1.5} > $J/log
echo "$1: $(tail -1 $J/log) | $(grep 'still open' $J/log | sed 's/still open: //' | tr '\n' ' ')"
