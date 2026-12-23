#!/bin/zsh
# esc2 (study/SPLIT.md): esc1 with the esc2 power copper (gen/esc_copper). Route as esc1 / fc2 (4 passes, fanout off,
# 1 Freerouting slot), then the finishers and the hand-route pass.
set -u
cd "$(dirname "$0")/.."
export FR_EXTRA="--router.fanout.enabled=false" FR_SLOTS=1
echo "[$(date +%H:%M:%S)] route esc2"; nice tools/gen_run.sh esc2 4 > gens/esc2/run.out 2>&1; tail -1 gens/esc2/run.out
echo "[$(date +%H:%M:%S)] finish esc2"; nice tools/finish.sh esc2 100 > gens/esc2/finish.out 2>&1; tail -1 gens/esc2/finish.out
echo "[$(date +%H:%M:%S)] shove esc2"; nice tools/finish_shove.sh esc2 10 > gens/esc2/shove.out 2>&1; tail -1 gens/esc2/shove.out
echo "[$(date +%H:%M:%S)] handroute esc2"; nice python3 tools/handroute.py esc2 fin 2 > gens/esc2/handroute.out 2>&1; tail -1 gens/esc2/handroute.out
echo "[$(date +%H:%M:%S)] esc2_run done"
