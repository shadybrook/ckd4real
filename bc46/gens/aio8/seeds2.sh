#!/bin/zsh
# usage: seeds2.sh <base dir> <prefix> <secs> <seeds...>   two at a time
b=$1; p=$2; t=$3; shift 3
for s in $@; do
  while (( $(jobs -r | wc -l) >= 2 )); do sleep 0.5; done
  zsh tools/nego_hdi_more.sh aio8 $b $p$s $s $t > ../$p$s.log 2>&1 &
done; wait
for s in $@; do echo "$p$s: $(grep 'still open\|conflicts\|RESULT' ../$p$s.log | tr '\n' ';' | cut -c1-260) $(tail -1 ../$p$s.log)"; done
