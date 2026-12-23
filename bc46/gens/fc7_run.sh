#!/bin/zsh
# fc7 floorplan (study/SPLIT.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc7"; nice tools/gen_run.sh fc7 4 > gens/fc7/run.out 2>&1; tail -1 gens/fc7/run.out
echo "[$(date +%H:%M:%S)] finish fc7"; nice tools/finish.sh fc7 100 > gens/fc7/finish.out 2>&1; tail -1 gens/fc7/finish.out
echo "[$(date +%H:%M:%S)] shove fc7"; nice tools/finish_shove.sh fc7 10 > gens/fc7/shove.out 2>&1; tail -1 gens/fc7/shove.out

echo "[$(date +%H:%M:%S)] handroute fc7"; nice python3 tools/handroute.py fc7 fin 2 > gens/fc7/handroute.out 2>&1; tail -1 gens/fc7/handroute.out
echo "[$(date +%H:%M:%S)] fc7_run done"
