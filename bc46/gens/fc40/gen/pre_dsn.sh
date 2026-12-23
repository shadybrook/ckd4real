#!/bin/zsh
# fc8 (21 Dec 2026, study/FAB_FACTS.md): the VTX RF chain is routed first and locked (tools/rf_template.py), then
# netclass RF_50 (0.20 mm, the Default clearance) on the RF nets and a 0.20 mm gap from them to the GND pour (the
# grounded coplanar gap), then extract again so route_in.json and the later steps see that copper.
cd "$(dirname "$0")/.."
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
$PY ../../tools/kpy.py ../../tools/rf_template.py . || exit 1
python3 - <<'PYEOF'
import json, re
nets = sorted(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open("gen/bc46.py").read(), re.M).group(1)))
p = "cad/BC46.kicad_pro"; d = json.load(open(p)); ns = d["net_settings"]
base = next(c for c in ns["classes"] if c["name"] == "Default")
ns["classes"] = [c for c in ns["classes"] if c["name"] != "RF_50"] + [dict(base, name="RF_50", track_width=0.2)]
ns["netclass_patterns"] = [q for q in ns["netclass_patterns"] if q.get("netclass") != "RF_50"] + [{"netclass": "RF_50", "pattern": n} for n in nets]
json.dump(d, open(p, "w"), indent=2)
r = "cad/BC46.kicad_dru"; t = open(r).read()
if "rf_50_gap" not in t:
    open(r, "a").write("\n# RF_50 grounded coplanar gap to the GND pour (fc8, study/FAB_FACTS.md)\n(rule rf_50_gap (condition \"A.NetClass == 'RF_50' && B.Type == 'Zone'\")\n  (constraint clearance (min 0.2mm)))\n")
print("RF_50 netclass on %d nets, rf_50_gap rule" % len(nets))
PYEOF
$PY ../../tools/kpy.py gen/pcb_build.py extract cad BC46
