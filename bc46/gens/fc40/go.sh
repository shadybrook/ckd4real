#!/bin/sh
# gens/fc40/go.sh <spec.json> <tag> [rounds] [secs] [seed]: place, USB, power at 0.5 mm, then tools/nego.py from nothing. From bc46/.
SPEC=$1; T=$2; G=gens/fc40
sh $G/place.sh $SPEC p_$T || exit 1
python3 $G/wide.py fc40 p_$T w_$T USB_DP,USB_DM | tail -2
python3 $G/wide.py fc40 w_$T w_$T ${PNETS:-VBAT,LDO_IN,VBUS,V5} --w ${PW:-0.5} --avoid "${AVOID:-15.4,8.0,26.5,20}" | tail -4
[ -n "$PLACE_ONLY" ] && exit
caffeinate -i nice python3 tools/nego.py fc40 w_$T --rounds ${3:-3} --secs ${4:-60} --jobs 2 --free 3V3,3V3_VTX,3V3_RF --seed ${5:-1}
rm -rf $G/r_$T; cp -R $G/ng_best $G/r_$T
