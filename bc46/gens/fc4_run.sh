#!/bin/zsh
# fc4 floorplan (study/SPLIT.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc4"; nice tools/gen_run.sh fc4 4 > gens/fc4/run.out 2>&1; tail -1 gens/fc4/run.out
echo "[$(date +%H:%M:%S)] finish fc4"; nice tools/finish.sh fc4 100 > gens/fc4/finish.out 2>&1; tail -1 gens/fc4/finish.out
echo "[$(date +%H:%M:%S)] shove fc4"; nice tools/finish_shove.sh fc4 10 > gens/fc4/shove.out 2>&1; tail -1 gens/fc4/shove.out
echo "[$(date +%H:%M:%S)] fc4_run done"
