#!/bin/zsh
# Room for signal vias: the share of the board where a 0.35 / 0.20 via is legal next to pads, power copper and holes, both faces.
# It predicts routability before any routing (23 Dec 2026): FC 53 %, ESC 35 % (both route to 0), all-in-one 22 % (never routes).
#   sh tools/viaroom.sh <gen id> <dir in gens/<id>/ with BC46.kicad_pcb, unrouted or stripped> <free,nets>
# Prints the total and an 8 x 8 map (% per cell). Run it on a board whose signal routing is stripped (tools/nego_strip.py).
set -eu
K=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3; D=gens/$1/$2; T=$(mktemp -d)
sh tools/drc.sh $D/BC46.kicad_pcb $T/drc.json; $K tools/kpy.py tools/nego_extract.py $D/BC46.kicad_pcb $T/drc.json $D/netlist.json $T/in.txt ${3:-} > $T/log 2>&1
N=$(head -1 $T/in.txt | wc -w); S=$(sed -n 2p $T/in.txt | cut -d' ' -f2)
clang -O3 -march=native -ffast-math -w -DNL=$(( N - 1 )) -DBW=$S -o $T/v tools/nego2.c -lm; NEGO_VIAROOM=$T/vr $T/v $T/in.txt /dev/null 1
python3 - $T/vr $S <<'PY'
import collections, sys
S = float(sys.argv[2]); q = S / 8; c = collections.Counter()
for l in open(sys.argv[1]):
    x, y = map(float, l.split()); c[int(x // q), int(y // q)] += 1
for y in range(8):
    print("  " + " ".join("%3d" % round(100 * c[x, y] * .0025 / q / q) for x in range(8)))
PY
rm -rf $T
