#!/bin/zsh
# fc3 floorplan (study/SPLIT.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc3"; nice tools/gen_run.sh fc3 4 > gens/fc3/run.out 2>&1; tail -1 gens/fc3/run.out
echo "[$(date +%H:%M:%S)] finish fc3"; nice tools/finish.sh fc3 100 > gens/fc3/finish.out 2>&1; tail -1 gens/fc3/finish.out
echo "[$(date +%H:%M:%S)] shove fc3"; nice tools/finish_shove.sh fc3 10 > gens/fc3/shove.out 2>&1; tail -1 gens/fc3/shove.out
echo "[$(date +%H:%M:%S)] fc3_run done"
