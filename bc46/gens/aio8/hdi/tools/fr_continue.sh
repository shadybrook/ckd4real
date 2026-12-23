#!/bin/zsh
# Freerouting continuation (16 Dec 2026, study/SPLIT.md): give Freerouting a routed board to finish, with its own
# copper movable, so its rip-up and push-and-shove can rework what is there (the earlier DSNs protected every wire).
#   tools/fr_continue.sh <gen id> <start dir> [passes, default 10]
# Works in gens/<id>/frc/ (a copy of the start dir). Steps: drop the outer GND pours (pours_after); pcb_build dsn;
# tools/dsn_unprotect.py (only the placed board's builder copper stays protected); Freerouting with the generation's
# settings (fanout off, optimizer and neck-down off) in one of this fork's slots; pcb_build merge (re-pours, gives
# builder vias their size back); dangling clean-up; DRC. frc/continue.json: kept only if fewer unconnected and no
# more violations of any type than the start dir; else the start dir stays the result.
set -u
cd "$(dirname "$0")/.."
ID=$1; START=$2; PASSES=${3:-10}
G=gens/$ID; W=$G/frc
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PY=($PY $PWD/tools/kpy.py)   # an array: $PY expands to both words (nice $PY works); tools/kpy.py: os._exit after the script, no KiCad 10 exit crash
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
FR=~/100xDevs/flight-computer/tools/freerouting-2.6.0/freerouting-cli
SLOTS=gens/.frslots; mkdir -p $SLOTS
rm -rf $W; cp -R $G/$START $W; rm -f $W/continue.json $W/shove.json
$PY - $W <<'EOF_POURS'
import json, os, sys, pcbnew
out = sys.argv[1]
nl = json.load(open(os.path.join(out, "netlist.json")))
b = pcbnew.LoadBoard(os.path.join(out, "BC46.kicad_pcb"))
drop = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() == 1
        and nl.get("pours_after", {}).get(b.GetLayerName(z.GetLayer())) == z.GetNetname()]
for z in drop:
    b.Remove(z)
b.Save(os.path.join(out, "BC46.kicad_pcb"))
print("dropped %d outer GND pours" % len(drop)); sys.stdout.flush(); os._exit(0)
EOF_POURS
nice $PY $G/gen/pcb_build.py dsn $W BC46 2>&1 | grep "^wrote" || exit 1
nice $PY tools/dsn_unprotect.py $W/board.dsn $G/fr/placed.kicad_pcb 2>&1 | grep "^builder" || exit 1
SLOT=""
while [[ -z $SLOT ]]; do
  mkdir $SLOTS/1 2>/dev/null && { SLOT=1; echo "$ID-frc" > $SLOTS/1/owner; }
  [[ -z $SLOT ]] && sleep 30
done
echo "[$(date +%H:%M:%S)] freerouting, $PASSES passes"
nice -n 10 $FR -de $W/board.dsn -do $W/board.ses -mp $PASSES -mt 6 --router.automatic_neckdown=false \
  --router.optimizer.enabled=false --router.fanout.enabled=false > $W/fr.log 2>&1
rm -rf $SLOTS/$SLOT
[[ -s $W/board.ses ]] || { echo "no session written"; tail -5 $W/fr.log; exit 1; }
echo "[$(date +%H:%M:%S)] merge"
nice $PY gen/pcb_build.py merge $W BC46 2>&1 | grep -E "builder vias|merged" || exit 1
nice $PY tools/dangling.py $W/BC46.kicad_pcb 2>&1 | grep dangling
sh tools/drc.sh $G/$START/BC46.kicad_pcb $W/drc_start.json > /dev/null
sh tools/drc.sh $W/BC46.kicad_pcb $W/drc.json
python3 - $W/drc_start.json $W/drc.json $W/continue.json <<'EOF_CMP'
import json, sys, collections
a, b = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
cnt = lambda d: collections.Counter(v["type"] for v in d["violations"])
r = {"unconnected_before": len(a["unconnected_items"]), "unconnected_after": len(b["unconnected_items"]),
     "violations_before": dict(cnt(a)), "violations_after": dict(cnt(b)), "more_violations_by_type": dict(cnt(b) - cnt(a))}
r["accepted"] = r["unconnected_after"] < r["unconnected_before"] and not r["more_violations_by_type"]
json.dump(r, open(sys.argv[3], "w"), indent=1); print(json.dumps(r))
EOF_CMP
