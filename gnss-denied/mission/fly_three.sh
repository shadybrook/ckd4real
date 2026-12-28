#!/usr/bin/env bash
# One plan, three ways at once (A, B, D). Usage: fly_three.sh PLAN SITE SEED OUTDIR
cd "$(dirname "$0")"; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OPENCV_LOG_LEVEL=ERROR; i=0; mkdir -p "$4"
for w in A B D; do timeout 3000 "${PY:-../.venv/bin/python}" fly.py --plan "$1" --site "$2" --way $w --start d --seed "$3" --instance $i --out "$4/$w" > "$4/$w.txt" 2>&1 & i=$((i+1)); done; wait
