#!/bin/sh
# Betaflight host unit tests for the modules Board C relies on, in the pinned checkout (e1187fd).
# macOS: the Command Line Tools search an incomplete libc++ folder first, so point at the SDK's copy.
B=${BF_SRC:-$HOME/100xDevs/flight-computer/ckd4real/board-sim/third-party/betaflight}
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
O="$ROOT/evidence/board-c/unit-tests"; mkdir -p "$O"; : > "$O/summary.txt"
export CPLUS_INCLUDE_PATH="$(xcrun --show-sdk-path)/usr/include/c++/v1"
for t in pid_unittest flight_failsafe_unittest flight_failsafe_rescue_unittest arming_prevention_unittest \
         rx_crsf_unittest rc_controls_unittest scheduler_unittest sensor_gyro_unittest \
         sensor_gyro_init_unittest dshot_bitbang_frame_unittest osd_unittest; do
  make -C "$B" "test_$t" > "$O/$t.log" 2>&1; rc=$?
  res=$(grep -E "^\[  (PASSED|FAILED)  \]" "$O/$t.log" | tr '\n' ' ')
  echo "$t rc=$rc $res" | tee -a "$O/summary.txt"
done
grep -q "rc=[^0]" "$O/summary.txt" && exit 1 || exit 0
