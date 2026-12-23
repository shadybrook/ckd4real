#!/bin/zsh
# fc5 floorplan (study/SPLIT.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc5"; nice tools/gen_run.sh fc5 4 > gens/fc5/run.out 2>&1; tail -1 gens/fc5/run.out
echo "[$(date +%H:%M:%S)] finish fc5"; nice tools/finish.sh fc5 100 > gens/fc5/finish.out 2>&1; tail -1 gens/fc5/finish.out
echo "[$(date +%H:%M:%S)] shove fc5"; nice tools/finish_shove.sh fc5 10 > gens/fc5/shove.out 2>&1; tail -1 gens/fc5/shove.out
echo "[$(date +%H:%M:%S)] fc5_run done"
