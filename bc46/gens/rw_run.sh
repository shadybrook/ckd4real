#!/bin/zsh
# Windowed rip-up on both best boards, one after the other (21 Dec 2026).
cd "$(dirname "$0")/.."
python3 tools/ripup_window.py fc7 hr --margins 1.5,3 --rounds 3 --passes 4 > gens/fc7/rw.log 2>&1
python3 tools/ripup_window.py esc2 hr --margins 1.5,3 --rounds 3 --passes 4 > gens/esc2/rw.log 2>&1
echo done
