#!/bin/zsh
# BC46 generation runner (study/GOALS.md, plan 14 Dec 2026).
#   tools/gen_run.sh <id> --init        copy bc46 (no cad*, gens) to gens/<id>/ for editing
#   tools/gen_run.sh <id> [passes]      build, gates, Freerouting screen (default 4 passes), merge, DRC,
#                                       then gens/<id>/result.json
# FR_EXTRA="--router.hole_clearance_um=250" adds Freerouting options (Generation 4 on).
# FR_SLOTS=n allows n Freerouting jobs at once (default 2). REUSE_DSN=1 skips build, gates and DSN and re-routes the
# existing fr/board.dsn (same layout, other router settings).
# Run from bc46/. At most 2 Freerouting jobs at once on this machine (8 cores, 8 GB): slots are lock dirs.
set -u
B46=${0:A:h:h}
ID=$1; G=$B46/gens/$ID
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PY=($PY $B46/tools/kpy.py)   # an array: $PY expands to both words (nice $PY works); tools/kpy.py: os._exit after the script, no KiCad 10 exit crash
export KICAD_FPLIB=~/Applications/KiCad.app/Contents/SharedSupport/footprints
FR=~/100xDevs/flight-computer/tools/freerouting-2.6.0/freerouting-cli
SLOTS=$B46/gens/.frslots; mkdir -p $SLOTS

if [[ ${2:-} == --init ]]; then
  [[ -e $G ]] && { echo "gens/$ID exists"; exit 1; }
  mkdir -p $G && rsync -a --exclude 'cad*' --exclude gens --exclude '__pycache__' $B46/ $G/
  echo "copied to $G"; exit 0
fi
PASSES=${2:-4}
[[ -d $G/gen ]] || { echo "run --init first"; exit 1; }
cd $G; mkdir -p log fr; T0=$(date +%s)
step() { echo "[$(date +%H:%M:%S)] $*" | tee -a log/steps.log; }

if [[ -z ${REUSE_DSN:-} ]]; then
step build
nice -n 10 python3 gen/build.py --stage pcb > log/build.log 2>&1 || { step "BUILD FAILED"; }
grep -q "^EXIT 0\|placed .* footprints" log/build.log || true
step extract+gates
$PY gen/pcb_build.py extract cad BC46 > log/extract.log 2>&1
for c in check_rf_isolation check_placement_local; do $PY loop/$c.py cad/BC46.kicad_pcb > log/$c.log 2>&1; done
for c in check_model_parity check_bf_config; do $PY loop/$c.py > log/$c.log 2>&1; done
$PY loop/check_esc_current.py > log/check_esc_current.log 2>&1
sh tools/drc.sh cad/BC46.kicad_pcb cad/drc_placed.json > log/drc_placed.log 2>&1
if [[ -f gen/pre_dsn.sh ]]; then                           # Generation 7: per-generation step before the DSN (ESC template)
  step "pre-dsn hook"
  zsh gen/pre_dsn.sh > log/pre_dsn.log 2>&1 || { step "PRE-DSN HOOK FAILED"; exit 1; }
  sh tools/drc.sh cad/BC46.kicad_pcb cad/drc_placed.json > log/drc_placed.log 2>&1
fi
cp cad/BC46.kicad_pcb fr/placed.kicad_pcb

step dsn
$PY gen/pcb_build.py dsn cad BC46 > log/dsn.log 2>&1 && cp cad/board.dsn fr/board.dsn
else
step "reuse fr/board.dsn"; [[ -f fr/board.dsn && -f fr/placed.kicad_pcb ]] || { step "no fr/board.dsn or placed board"; exit 1; }
cp fr/placed.kicad_pcb cad/BC46.kicad_pcb                  # merge starts from the placed board, not a routed one
fi

step "waiting for a Freerouting slot"
SLOT=""
while [[ -z $SLOT ]]; do
  for s in $(seq 1 ${FR_SLOTS:-2}); do mkdir $SLOTS/$s 2>/dev/null && { SLOT=$s; echo $ID > $SLOTS/$s/owner; break; }; done
  [[ -z $SLOT ]] && sleep 30
done
step "freerouting slot $SLOT, $PASSES passes"
nice -n 10 $FR -de fr/board.dsn -do fr/board.ses -mp $PASSES -mt 6 \
  --router.automatic_neckdown=false --router.optimizer.enabled=false ${=FR_EXTRA:-} > fr/fr.log 2>&1
rm -rf $SLOTS/$SLOT

step merge+drc
cp fr/board.ses cad/board.ses
$PY gen/pcb_build.py merge cad BC46 > log/merge.log 2>&1
sh tools/drc.sh cad/BC46.kicad_pcb cad/drc.json > log/drc.log 2>&1
$PY loop/check_esc_current.py > log/check_esc_current_routed.log 2>&1

step result
python3 - $ID $T0 <<'EOF'
import json, re, sys, os, collections, time
gid, t0 = sys.argv[1], int(sys.argv[2])
def rd(p):
    return open(p).read() if os.path.exists(p) else ""
def last(p, pat):
    m = re.findall(pat, rd(p)); return m[-1] if m else None
r = {"id": gid, "wall_min": round((time.time() - t0) / 60, 1), "fr_extra": os.environ.get("FR_EXTRA", ""), "reuse_dsn": bool(os.environ.get("REUSE_DSN"))}
b = rd("log/build.log")
r["erc"] = last("log/build.log", r"ERC errors: (\d+)"); r["parity"] = last("log/build.log", r"Net parity errors: (\d+)")
r["qfn_escapes"] = last("log/build.log", r"QFN escapes: (\d+) pins")
r["parts"] = last("log/build.log", r"placed (\d+) footprints")
for c in ("check_rf_isolation", "check_placement_local", "check_model_parity", "check_bf_config"):
    v = re.findall(r"^[a-z_ ]*(?:check_)?[a-z_]+: .*?(PASS|FAIL(?: \(\d+\))?)\s*$", rd("log/%s.log" % c), re.M)
    r[c] = v[-1] if v else "NO VERDICT"
e = rd("log/check_esc_current.log")
r["esc_current_placed"] = last("log/check_esc_current.log", r"esc_current: .*?(PASS|FAIL \(\d+\))")
r["vbat_plane_A"] = last("log/check_esc_current.log", r"VBAT planes spreading\s+([\d.]+) A")
r["esc_current_routed"] = last("log/check_esc_current_routed.log", r"esc_current: .*?(PASS|FAIL \(\d+\))")
r["drc_placed"] = last("log/drc_placed.log", r"DRC violations (\d+)")
fr = rd("fr/fr.log")
r["fr_pass_unrouted"] = [int(x) for x in re.findall(r"Auto-routing pass #\d+ .*?\((\d+) unrouted", fr)]
r["fr_fanout"] = last("fr/fr.log", r"escaped pins: (\d+/\d+)")
r["fr_fanout_s"] = last("fr/fr.log", r"Fanout stage completed: .*?completed in ([\d.]+) seconds")
r["fr_pass_s"] = [float(x) for x in re.findall(r"Auto-routing pass #\d+ .*?completed in ([\d.]+) seconds", rd("fr/fr.log"))]
r["fr_preexisting_violations"] = last("fr/fr.log", r"has (\d+) pre-existing clearance")
if os.path.exists("cad/drc.json"):
    d = json.load(open("cad/drc.json"))
    r["unconnected"] = len(d["unconnected_items"])
    r["violations"] = dict(collections.Counter(v["type"] for v in d["violations"]))
    nets = {re.search(r"\[([^\]]+)\]", x["items"][0]["description"]).group(1) for x in d["unconnected_items"]
            if re.search(r"\[([^\]]+)\]", x["items"][0]["description"])}
    r["open_nets"] = len(nets)
json.dump(r, open("result.json", "w"), indent=1)
print(json.dumps(r))
EOF
step done
