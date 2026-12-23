#!/bin/zsh
# fc8 (RF template, study/FAB_FACTS.md): route as fc2 was (4 passes, fanout off, 1 Freerouting slot), then the finishers.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route fc8"; nice tools/gen_run.sh fc8 4 > gens/fc8/run.out 2>&1; tail -1 gens/fc8/run.out
echo "[$(date +%H:%M:%S)] finish fc8"; nice tools/finish.sh fc8 100 > gens/fc8/finish.out 2>&1; tail -1 gens/fc8/finish.out
echo "[$(date +%H:%M:%S)] shove fc8"; nice tools/finish_shove.sh fc8 10 > gens/fc8/shove.out 2>&1; tail -1 gens/fc8/shove.out

echo "[$(date +%H:%M:%S)] handroute fc8"; nice python3 tools/handroute.py fc8 fin 2 > gens/fc8/handroute.out 2>&1; tail -1 gens/fc8/handroute.out
echo "[$(date +%H:%M:%S)] fc8_run done"
