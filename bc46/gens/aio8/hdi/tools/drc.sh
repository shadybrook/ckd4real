#!/bin/sh
# KiCad DRC (errors only, every error per track pair: --all-track-errors) of a BC46 board to JSON, then a one-line summary.
#   sh bc46/tools/drc.sh [board.kicad_pcb] [out.json]
B=${1:-$(dirname "$0")/../cad/BC46.kicad_pcb}
O=${2:-$(dirname "$0")/../cad/drc.json}
~/Applications/KiCad.app/Contents/MacOS/kicad-cli pcb drc --format json --all-track-errors --severity-error -o "$O" "$B" >/dev/null 2>&1
python3 - "$O" <<'PY'
import json, sys, collections
d = json.load(open(sys.argv[1]))
print("DRC violations", len(d["violations"]), dict(collections.Counter(v["type"] for v in d["violations"])),
      "unconnected", len(d["unconnected_items"]))
PY
