#!/bin/zsh
# Short-gap finisher (Generation 7): connect the opens Freerouting left, without touching its copper.
#   tools/finish.sh <gen id> [max open length mm, default 6]
# Works in gens/<id>/fin/ (a copy of gens/<id>/cad). Steps:
#   1. drop the outer GND pours (pours_after) so they do not block new tracks; apply re-adds and refills them;
#   2. pcb_build extract: every existing track and via is fixed copper for route_grid;
#   3. route_grid --only <nets with an open no longer than the limit>; only new copper, no rip-up of old;
#   4. pcb_build apply, DRC; fin/finish.json compares with cad/drc.json.
# Dangling vias and tracks are deleted first (room for routing) and after the prune (tools/dangling.py).
# The board in fin/ is the result; cad/ is left as it was.
set -u
cd "$(dirname "$0")/.."
ID=$1; LIM=${2:-6}
G=gens/$ID
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PY=($PY $PWD/tools/kpy.py)   # an array: $PY expands to both words (nice $PY works); tools/kpy.py: os._exit after the script, no KiCad 10 exit crash
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
[[ -f $G/cad/BC46.kicad_pcb ]] || { echo "no $G/cad/BC46.kicad_pcb"; exit 1; }
rm -rf $G/fin; cp -R $G/cad $G/fin
sh tools/drc.sh $G/cad/BC46.kicad_pcb $G/fin/drc_before.json > /dev/null      # same DRC settings before and after
$PY tools/dangling.py $G/fin/BC46.kicad_pcb 2>&1 | grep "dangling removed"   # frees room before routing
NETS=$(python3 - $G/fin/drc_before.json $LIM <<'PY'
import json, re, sys, math
d = json.load(open(sys.argv[1])); lim = float(sys.argv[2]); nets = set()
for u in d["unconnected_items"]:
    a, b = u["items"]
    if math.hypot(a["pos"]["x"] - b["pos"]["x"], a["pos"]["y"] - b["pos"]["y"]) <= lim:
        m = re.search(r"\[([^\]]+)\]", a["description"])
        if m and m.group(1) != "GND":
            nets.add(m.group(1))
print(",".join(sorted(nets)))
PY
)
echo "nets with an open <= $LIM mm: $NETS"
$PY - $G/fin <<'PY'
import json, os, sys, pcbnew
out = sys.argv[1]
nl = json.load(open(os.path.join(out, "netlist.json")))
b = pcbnew.LoadBoard(os.path.join(out, "BC46.kicad_pcb"))
drop = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() == 1
        and nl.get("pours_after", {}).get(b.GetLayerName(z.GetLayer())) == z.GetNetname()]
for z in drop:
    b.Remove(z)
b.Save(os.path.join(out, "BC46.kicad_pcb"))
print("dropped %d outer GND pours" % len(drop)); sys.stdout.flush(); os._exit(0 if drop else 1)   # os._exit: KiCad 10 pcbnew can segfault in Py_FinalizeEx (16 Dec 2026)
PY
[[ $? -eq 0 ]] || { echo "no outer GND pours dropped"; exit 1; }
nice $PY $G/gen/pcb_build.py extract $G/fin BC46 || exit 1
# Hole rule (0.25 mm hole to copper) as copper clearance: existing vias look 0.51 mm wide to the router (0.10 + 0.25
# - 0.10 outer clearance, + 0.01), new vias are routed 0.40 wide (0.20 + 0.15 = 0.35 from centre to other copper) and
# written back at their real size; Power/Rail keep the 0.15 mm class clearance on the outer layers as in KiCad.
python3 - $G/fin/route_in.json <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for v in d["vias"]:
    v["d"] = max(v["d"], round(v["drill"] + 2 * (0.25 - 0.10) + 0.01, 3))
d["sig_real"] = list(d["signal_via"]); d["signal_via"] = [max(0.40, d["signal_via"][0]), d["signal_via"][1]]
d["outer_rules"] = dict(d.get("outer_rules") or {}, class_clearance=0.15)
json.dump(d, open(sys.argv[1], "w"))
PY
nice python3 gen/route_grid.py $G/fin --only "$NETS" --rounds 2 --max-expand 300000 | tail -3
python3 - $G/fin/route_in.json $G/fin/route_out.json <<'PY'
import json, sys
real = json.load(open(sys.argv[1]))["sig_real"]; r = json.load(open(sys.argv[2]))
for v in r["vias"]:
    v["d"] = real[0]
json.dump(r, open(sys.argv[2], "w"))
PY
$PY $G/gen/pcb_build.py apply $G/fin BC46 || exit 1
# Prune: any new track or via named in a DRC violation the routed board did not have is deleted; repeat.
for k in 1 2 3 4; do
  sh tools/drc.sh $G/fin/BC46.kicad_pcb $G/fin/drc.json
  $PY - $G/cad/BC46.kicad_pcb $G/fin/BC46.kicad_pcb $G/fin/drc_before.json $G/fin/drc.json <<'PY'
import json, sys, pcbnew
old = {t.m_Uuid.AsString() for t in pcbnew.LoadBoard(sys.argv[1]).GetTracks()}
b = pcbnew.LoadBoard(sys.argv[2])
key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
before = {key(v) for v in json.load(open(sys.argv[3]))["violations"]}
bad = set()
for v in json.load(open(sys.argv[4]))["violations"]:
    if key(v) not in before:
        bad |= {i["uuid"] for i in v["items"]}
gone = [t for t in b.GetTracks() if t.m_Uuid.AsString() in bad and t.m_Uuid.AsString() not in old]
for t in gone:
    b.Remove(t)
if gone:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(sys.argv[2])
print("prune: removed %d new items" % len(gone))
sys.stdout.flush(); __import__("os")._exit(0 if gone else 3)   # skip the pcbnew teardown segfault
PY
  [[ $? -eq 3 ]] && break
done
$PY tools/dangling.py $G/fin/BC46.kicad_pcb 2>&1 | grep "dangling removed"       # stubs the prune left behind
sh tools/drc.sh $G/fin/BC46.kicad_pcb $G/fin/drc.json
python3 - $G/fin/drc_before.json $G/fin/drc.json $G/fin/finish.json <<'PY'
import json, sys, collections
a, b = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
va, vb = {key(v) for v in a["violations"]}, {key(v) for v in b["violations"]}
r = {"unconnected_before": len(a["unconnected_items"]), "unconnected_after": len(b["unconnected_items"]),
     "violations_before": dict(collections.Counter(v["type"] for v in a["violations"])),
     "violations_after": dict(collections.Counter(v["type"] for v in b["violations"])),
     "new_violations": dict(collections.Counter(k[0] for k in vb - va))}
json.dump(r, open(sys.argv[3], "w"), indent=1); print(json.dumps(r))
PY
