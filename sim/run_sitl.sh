#!/bin/sh
# Betaflight SITL closed-loop scenarios (Betaflight's own src/test/sitl/sitl_harness.py, pinned e1187fd).
# The harness's FDM packet is corrected to the firmware's frame conventions by sim/sitl/bf_harness_fixed.py.
# Generic SITL target: tests the flight code QUADFC_F722 runs, not Board C's pins (pinmap_parity covers those).
B=${BF_SRC:-$HOME/100xDevs/flight-computer/ckd4real/board-sim/third-party/betaflight}
BIN=${SITL_BIN:-/tmp/betaflight-sitl/obj/betaflight_2027.6.0_SITL}
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
O="$ROOT/evidence/board-c/sitl"; W=${TMPDIR:-/tmp}/qfc-sitl; mkdir -p "$O" "$W"; : > "$O/summary.txt"
for s in baseline rx_disable rx_land rx_continue rescue rescue_gps_loss rescue_near_home geofence_land geofence_rth \
         mission_takeoff mission_land mission_flight; do
  note=""
  python3 -I "$ROOT/sim/sitl/bf_harness_fixed.py" "$B/src/test/sitl/sitl_harness.py" --binary "$BIN" --scenario "$s" --workdir "$W" > "$O/$s.log" 2>&1; rc=$?
  # The SITL binary occasionally aborts while saving eeprom.bin during provisioning (before any flight).
  # Retry that case once, and say so in the summary; a failure in flight is never retried.
  if [ $rc -ne 0 ] && grep -q "provisioning failed" "$O/$s.log"; then
    mv "$O/$s.log" "$O/$s.provision-crash.log"
    python3 -I "$ROOT/sim/sitl/bf_harness_fixed.py" "$B/src/test/sitl/sitl_harness.py" --binary "$BIN" --scenario "$s" --workdir "$W" > "$O/$s.log" 2>&1; rc=$?
    note=" (retried after a provisioning crash)"
  fi
  echo "$s rc=$rc $(grep -E '=== (PASS|FAIL)' "$O/$s.log" | tail -1)$note" | tee -a "$O/summary.txt"
done
grep -q "rc=[^0]" "$O/summary.txt" && exit 1 || exit 0
