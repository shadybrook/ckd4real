#!/bin/bash
# stretch.sh FIRST: wait for all 3,600 pictures, run the VIO, judge, save the paths
cd /home/user/ltc_vio; f=$1; D=/home/user/ltc/2022-06-10-10-42-22/images; PY=/home/user/gd-vel/gnss-denied/.venv/bin/python
for i in $(seq 1 700); do n=0; for k in $(seq $f 5 $((f+17995))); do [ -f $D/$k.png ] && n=$((n+1)); done; [ $n = 3600 ] && break; sleep 10; done
[ $n = 3600 ] || { echo "$f: only $n pictures"; exit 1; }
$PY prep.py $f $((f+18000)) 5 s$f && ./run s$f/estimator_config.yaml s$f/imu.txt s$f/images.txt s$f/init.txt s$f/out.txt > s$f/log.txt 2>&1; tail -1 s$f/log.txt; $PY judge.py s$f/out.txt; $PY save.py s$f $f
