#!/bin/zsh
# esc2 finishers (the first esc2_run.sh pass broke on a tools/kpy wrapper bug, fixed 20 Dec 2026): finish, shove, hand-route.
set -u
cd "$(dirname "$0")/.."
echo "[$(date +%H:%M:%S)] finish esc2"; nice tools/finish.sh esc2 100 > gens/esc2/finish.out 2>&1; tail -1 gens/esc2/finish.out
echo "[$(date +%H:%M:%S)] shove esc2"; nice tools/finish_shove.sh esc2 10 > gens/esc2/shove.out 2>&1; tail -1 gens/esc2/shove.out
echo "[$(date +%H:%M:%S)] handroute esc2"; nice python3 tools/handroute.py esc2 fin 2 > gens/esc2/handroute.out 2>&1; tail -1 gens/esc2/handroute.out
echo "[$(date +%H:%M:%S)] esc2_fin done"
