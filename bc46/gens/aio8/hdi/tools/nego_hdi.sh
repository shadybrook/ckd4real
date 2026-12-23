#!/bin/zsh
# Route an HDI 1+6+1 board (tools/to_hdi.py) from nothing: sensitive nets first and locked, then the rest. 23 Dec 2026.
#   zsh tools/nego_hdi.sh <gen id> <start dir> <out dir> [seed] [secs]      writes gens/<id>/<out>, KiCad DRC at the end
set -eu
K=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3; G=gens/$1; W=$G/w_$3; SEED=${4:-5}; SECS=${5:-60}
FR=3V3,3V3_ESC,3V3_VTX,3V3_RF; X=OSD_XI,OSD_XO,VTX_X1,VTX_X2,ESP_XP,ESP_XP2,ESP_XN,BUCK_BOOT,BUCK_FB,BUCK_SW,VTX_LF,VTX_CP,VTX_VT
q() { $K tools/kpy.py $@ 2>&1 | grep -v "assert\|Debug\|^open net" | tail -2; }
rm -rf $W $G/$3; mkdir -p $W; cp -R $G/$2 $W/a; cp -R $G/$2 $W/b
R=$W/nego; clang -O3 -march=native -ffast-math -w -DNL=5 -DBW=46 -o $R tools/nego_hdi.c -lm
sh tools/drc.sh $W/a/BC46.kicad_pcb $W/a/drc.json > /dev/null; q tools/nego_extract.py $W/a/BC46.kicad_pcb $W/a/drc.json $G/cad/netlist.json $W/in1.txt $FR
awk -v x=",$X," '$1=="N" && !index(x, ","$3",") {$7=0} {print}' $W/in1.txt > $W/in1x.txt; cp $W/in1.txt.mov.json $W/in1x.txt.mov.json
nice $R $W/in1x.txt $W/o1 10 $SEED 25 0.3 | tail -1; q tools/hdi_apply.py $W/a/BC46.kicad_pcb $W/in1x.txt $W/o1 $W/b/BC46.kicad_pcb; q tools/lock_nets.py $W/b/BC46.kicad_pcb $X
sh tools/drc.sh $W/b/BC46.kicad_pcb $W/b/drc.json; q tools/nego_extract.py $W/b/BC46.kicad_pcb $W/b/drc.json $G/cad/netlist.json $W/in2.txt $FR
nice $R $W/in2.txt $W/o2 $SECS $SEED 25 0.3 | grep -v "^it\|^start"; cp -R $W/b $G/$3; q tools/hdi_apply.py $W/b/BC46.kicad_pcb $W/in2.txt $W/o2 $G/$3/BC46.kicad_pcb
$K tools/dangling.py $G/$3/BC46.kicad_pcb 2>/dev/null | tail -1; sh tools/drc.sh $G/$3/BC46.kicad_pcb $G/$3/drc.json; q tools/xtal_len.py $G/$3/BC46.kicad_pcb
