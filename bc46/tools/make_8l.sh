#!/bin/zsh
# Turn a generation copy into the 8-layer through-via variant (same edits as G2, 14 Dec 2026):
#   F sig / In1 GND / In2 sig / In3 sig / In4 VBAT / In5 sig / In6 GND / B sig, 2 oz inner rules unchanged.
#   tools/make_8l.sh <src id> <new id>     copies gens/<src> to gens/<new> (no cad, fr, log, results) and patches it
set -eu
B46=${0:A:h:h}; S=$B46/gens/$1; G=$B46/gens/$2
[[ -d $S/gen ]] || { echo "no gens/$1"; exit 1; }
[[ -e $G ]] && { echo "gens/$2 exists"; exit 1; }
mkdir -p $G && rsync -a --exclude cad --exclude fr --exclude log --exclude result.json --exclude stranded.json \
  --exclude '__pycache__' --exclude '*.png' --exclude '*.svg' $S/ $G/
cd $G
sed -i '' 's/^COPPER_LAYERS = 6$/COPPER_LAYERS = 8   # 8-layer variant (tools\/make_8l.sh)/' gen/bc46.py
sed -i '' 's/^PLANE_NETS = {"In1.Cu": "GND", "In4.Cu": "VBAT"}$/PLANE_NETS = {"In1.Cu": "GND", "In4.Cu": "VBAT", "In6.Cu": "GND"}   # 8-layer variant/' gen/bc46.py
sed -i '' 's/(\\(padstack "Via\\\[0-5\\\]_/(\\(padstack "Via\\[0-\\d+\\]_/' gen/pcb_build.py
python3 - <<'EOF'
import re
p = "gen/pcb_build.py"; s = open(p).read()
old = 'LAYERS = (("F.Cu", "F_Cu"), ("In1.Cu", "In1_Cu"), ("In2.Cu", "In2_Cu"), ("In3.Cu", "In3_Cu"), ("In4.Cu", "In4_Cu"), ("B.Cu", "B_Cu"))'
new = '''def _layers():                                   # 8-layer variant: from netlist.json copper_layers
    n = json.load(open(os.path.join(OUT, "netlist.json"))).get("copper_layers", 4)
    return tuple((l, l.replace(".", "_")) for l in ["F.Cu"] + ["In%d.Cu" % k for k in range(1, n - 1)] + ["B.Cu"])'''
assert s.count(old) == 1 and s.count("for lname, attr in LAYERS:") == 1
s = s.replace(old, new).replace("for lname, attr in LAYERS:", "for lname, attr in _layers():")
open(p, "w").write(s)
EOF
grep -n "^COPPER_LAYERS\|^PLANE_NETS" gen/bc46.py
grep -c 'Via\\\[0-\\d+\\\]_' gen/pcb_build.py | sed 's/^/via regex patched: /'
grep -n "_layers()" gen/pcb_build.py | head -3
