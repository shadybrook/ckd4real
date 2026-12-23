#!/bin/zsh
# BC46 split, first routing (study/SPLIT.md): FC then ESC, one Freerouting job at a time (this fork's limit).
#   nohup tools/split_run.sh > gens/split_run.out 2>&1 &
# Per board: tools/gen_run.sh <id> 4 with fanout off (the s4 settings, so results compare with the all-in-one),
# then tools/finish.sh, then tools/finish_shove.sh. Before the first finisher, the s4 shoving run (started on the
# old drc.sh) must have ended; then the original session's current finish.sh, dangling.py and drc.sh
# (--all-track-errors, dangling clean-up) are installed here from gens/fc1/tools, where they were copied.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
for ID in fc1 esc1; do
  echo "[$(date +%H:%M:%S)] route $ID"
  nice tools/gen_run.sh $ID 4 > gens/$ID/run.out 2>&1
  tail -1 gens/$ID/run.out
  while pgrep -f "finish_shove.sh s4" > /dev/null; do sleep 60; done
  for f in finish.sh dangling.py drc.sh; do cmp -s gens/fc1/tools/$f tools/$f || cp gens/fc1/tools/$f tools/$f; done
  echo "[$(date +%H:%M:%S)] finish $ID"
  nice tools/finish.sh $ID 6 > gens/$ID/finish.out 2>&1; tail -1 gens/$ID/finish.out
  echo "[$(date +%H:%M:%S)] shove $ID"
  nice tools/finish_shove.sh $ID 10 > gens/$ID/shove.out 2>&1; tail -1 gens/$ID/shove.out
done
echo "[$(date +%H:%M:%S)] split_run done"
