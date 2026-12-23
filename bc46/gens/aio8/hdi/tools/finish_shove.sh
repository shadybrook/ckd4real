#!/bin/zsh
# Shoving finisher (Generation 7 test, study/GEN7_TESTS.md): the scripted stand-in for a person dragging a track
# and pushing its neighbours aside. Run after tools/finish.sh, on its result.
#   tools/finish_shove.sh <gen id> [max open length mm, default 10]
# Works in gens/<id>/fin2/ (a copy of gens/<id>/fin). gen/route_grid.py in repair mode: the nets with an open no
# longer than the limit are routed again from their pads, and any other net's existing copper in their way may be
# ripped up and routed again ("victims"); planes and pads stay fixed. Then the same hole-rule handling, apply,
# DRC and prune as tools/finish.sh. fin2/shove.json says whether the result beats fin/: fewer unconnected and no
# more DRC violations of any type, or it is rejected (fin/ stays the result).
set -u
cd "$(dirname "$0")/.."
ID=$1; LIM=${2:-10}
G=gens/$ID
# SHOVE_SRC / SHOVE_DST (default fin / fin2) pick the folders; SHOVE_NETS (comma list) replaces the open-length
# selection; SHOVE_ALLOW_TARGET=1 lets a protected net be a target (it stays protected as a victim). For
# tools/handroute.sh, which routes one net per try (16 Dec 2026).
SRC=${SHOVE_SRC:-fin}; DST=${SHOVE_DST:-fin2}
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PY=($PY $PWD/tools/kpy.py)   # an array: $PY expands to both words (nice $PY works); tools/kpy.py: os._exit after the script, no KiCad 10 exit crash
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
[[ -f $G/$SRC/drc.json ]] || { echo "no $G/$SRC/drc.json: run tools/finish.sh first"; exit 1; }
rm -rf $G/$DST; cp -R $G/$SRC $G/$DST; rm -f $G/$DST/shove.json    # never read a copied, stale verdict
NETS=${SHOVE_NETS:-$(python3 - $G/$SRC/drc.json $LIM <<'PY'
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
)}
echo "nets routed again (open <= $LIM mm): $NETS"
$PY - $G/$DST <<'PY'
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
nice $PY $G/gen/pcb_build.py extract $G/$DST BC46 || exit 1
python3 - $G/$DST/route_in.json <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for v in d["vias"]:
    v["d"] = max(v["d"], round(v["drill"] + 2 * (0.25 - 0.10) + 0.01, 3))
d["sig_real"] = list(d["signal_via"]); d["signal_via"] = [max(0.40, d["signal_via"][0]), d["signal_via"][1]]
d["outer_rules"] = dict(d.get("outer_rules") or {}, class_clearance=0.15)
json.dump(d, open(sys.argv[1], "w"))
PY
# repair mode with our own target list (route_grid's repair_set would add every power net below its width floor)
# SHOVE_PROTECT=1 (default, 16 Dec 2026): power, rail and plane nets are neither targets nor victims, so their copper
# stays as it is. Without it (fc2 / esc1 fin2, s4) VBAT as a target lost its tracks and 3V3 / 3V3_ESC / V5 as
# victims were not routed back: opens went up (esc1 32 -> 56, VBAT 14 and 3V3_ESC 22 islands).
SHOVE_PROTECT=${SHOVE_PROTECT:-1} nice python3 -c "
import json, os, sys
sys.path.insert(0, 'gen')
import route_grid as rg
targets = sorted(set(sys.argv[1].split(',')) - {''})
if os.environ.get('SHOVE_PROTECT') == '1':
    d = json.load(open(os.path.join(sys.argv[2], 'route_in.json')))
    keep = set(d['power_nets']) | set(d['rail_nets']) | set(d['plane_nets'].values())
    print('protected (not targets, not victims): %s' % sorted(keep), flush=True)
    print('targets dropped as protected: %s' % sorted(set(targets) & keep), flush=True)
    if os.environ.get('SHOVE_ALLOW_TARGET') != '1':
        targets = [t for t in targets if t not in keep]
    _victims = rg.Router.victims
    rg.Router.victims = lambda self, *a: {v for v in _victims(self, *a) if self.nname[v] not in keep}
# SHOVE_MAX_VICTIMS=k (tools/handroute.py): only a target may rip up other nets, at most k for one blocked path,
# and the nets it ripped up must route again without ripping up anyone (no chain: one net took 35 down with it).
k = int(os.environ.get('SHOVE_MAX_VICTIMS', '0') or 0)
if k:
    tset = set(targets)
    _v2 = rg.Router.victims
    def _capped(self, net, *a):
        if self.nname[net] not in tset:
            return set()
        v = _v2(self, net, *a)
        return v if len(v) <= k else set()
    rg.Router.victims = _capped
    print('victims capped: %d per blocked path, targets only' % k, flush=True)
rg.repair_set = lambda *a: targets
sys.argv = ['route_grid.py', sys.argv[2], '--repair', '--rounds', '2', '--max-expand', '300000']
sys.exit(rg.main())
" "$NETS" $G/$DST > $G/$DST/route.log 2>&1
grep -E "^(protected|targets dropped|victims capped)" $G/$DST/route.log; grep -v "^  " $G/$DST/route.log | tail -6
python3 - $G/$DST/route_in.json $G/$DST/route_out.json <<'PY'
import json, sys
real = json.load(open(sys.argv[1]))["sig_real"]; r = json.load(open(sys.argv[2]))
for v in r["vias"]:
    if abs(v["d"] - 0.40) < 1e-6:
        v["d"] = real[0]
json.dump(r, open(sys.argv[2], "w"))
print("replaced nets: %d (targets plus ripped-up victims)" % len(r["replace_nets"]))
PY
$PY $G/gen/pcb_build.py apply $G/$DST BC46 || exit 1
for k in 1 2 3 4; do
  sh tools/drc.sh $G/$DST/BC46.kicad_pcb $G/$DST/drc.json
  $PY - $G/$SRC/BC46.kicad_pcb $G/$DST/BC46.kicad_pcb $G/$SRC/drc.json $G/$DST/drc.json <<'PY'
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
python3 - $G/$SRC/drc.json $G/$DST/drc.json $G/$DST/shove.json <<'PY'
import json, sys, collections
a, b = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
cnt = lambda d: collections.Counter(v["type"] for v in d["violations"])
new = dict(cnt(b) - cnt(a))
r = {"unconnected_before": len(a["unconnected_items"]), "unconnected_after": len(b["unconnected_items"]),
     "violations_before": dict(cnt(a)), "violations_after": dict(cnt(b)), "more_violations_by_type": new}
r["accepted"] = r["unconnected_after"] < r["unconnected_before"] and not new
json.dump(r, open(sys.argv[3], "w"), indent=1); print(json.dumps(r))
PY
