#!/bin/zsh
# BC46 split: finish the routed boards (study/SPLIT.md).
#   nohup tools/split_finish.sh fc2 esc1 > gens/split_finish.out 2>&1 &
# 1. Wait for the s4 shoving run (it uses the old tools/drc.sh), then install the original session's current
#    finish.sh, dangling.py and drc.sh (--all-track-errors, dangling clean-up) from gens/fc1/tools.
# 2. For each id, wait for its gens/<id>/result.json (Freerouting done), then tools/finish.sh <id> 100: all opens,
#    as the original session ran g12 (163 -> 99). One at a time: route_grid is CPU heavy.
set -u
cd "$(dirname "$0")/.."
while pgrep -f "finish_shove.sh s4" > /dev/null; do sleep 60; done
for f in finish.sh dangling.py drc.sh; do cmp -s gens/fc1/tools/$f tools/$f || cp gens/fc1/tools/$f tools/$f; done
echo "[$(date +%H:%M:%S)] tools installed"
for ID in "$@"; do
  while [[ ! -f gens/$ID/result.json ]]; do sleep 60; done
  echo "[$(date +%H:%M:%S)] finish $ID"
  nice tools/finish.sh $ID 100 > gens/$ID/finish.out 2>&1
  tail -1 gens/$ID/finish.out
done
echo "[$(date +%H:%M:%S)] split_finish done"
