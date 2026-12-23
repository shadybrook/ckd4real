#!/bin/zsh
# fc6 floorplan (study/SPLIT.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc6"; nice tools/gen_run.sh fc6 4 > gens/fc6/run.out 2>&1; tail -1 gens/fc6/run.out
echo "[$(date +%H:%M:%S)] finish fc6"; nice tools/finish.sh fc6 100 > gens/fc6/finish.out 2>&1; tail -1 gens/fc6/finish.out
echo "[$(date +%H:%M:%S)] shove fc6"; nice tools/finish_shove.sh fc6 10 > gens/fc6/shove.out 2>&1; tail -1 gens/fc6/shove.out
echo "[$(date +%H:%M:%S)] fc6_run done"
