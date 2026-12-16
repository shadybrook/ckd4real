#!/bin/sh
# Load the hashed Quad-FC ELF into Renode 1.17.1 and run a bounded boot.
# A missing scheduler hit is a recorded result, not a reason to run longer.

set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
RENODE="$ROOT/third-party/Renode.app/Contents/MacOS/renode"
ELF="$ROOT/evidence/quadfc_h743.elf"
HASH=9577be1ec5f97e086c581981c8f655b4b3f8af9585a98bbfd76239c9be069ae9
RESC="$ROOT/evidence/boot.resc"
LOG="$ROOT/evidence/boot.log"
UART="$ROOT/evidence/uart3.log"

got=$(shasum -a 256 "$ELF" | awk '{print $1}')
if [ "$got" != "$HASH" ]; then
  echo "ELF hash $got does not match $HASH" >&2
  exit 1
fi

w0=$(python3 "$ROOT/scripts/elfword.py" "$ELF" 0x08000000)
w4=$(python3 "$ROOT/scripts/elfword.py" "$ELF" 0x08040000)
printf '%s\n' "$w0" > "$ROOT/evidence/elf-words.txt"
printf '%s\n' "$w4" >> "$ROOT/evidence/elf-words.txt"

rm -f "$UART"
cat > "$RESC" << EOF
mach create "quadfc"
machine LoadPlatformDescription @$ROOT/sim/renode/generated/quad-fc.repl
sysbus LoadELF @$ELF
log "MARKER FLASH_0x08000000"
sysbus ReadDoubleWord 0x08000000
log "MARKER FLASH_0x08040000"
sysbus ReadDoubleWord 0x08040000
usart3 CreateFileBackend @$UART
cpu VectorTableOffset 0x08000000
cpu AddHook 0x08043c60 "self.InfoLog('HIT systemInit')"
cpu AddHook 0x080ad580 "self.InfoLog('HIT main')"
cpu AddHook 0x0805b06c "self.InfoLog('HIT tasksInit')"
cpu AddHook 0x00001150 "self.InfoLog('HIT scheduler'); machine.PauseAndRequestEmulationPause()"
log "MARKER PC_BEFORE"
cpu PC
log "MARKER STEP_1ms"
emulation RunFor "0.001"
log "MARKER PC_1ms"
cpu PC
log "MARKER STEP_10ms"
emulation RunFor "0.009"
log "MARKER PC_10ms"
cpu PC
log "MARKER STEP_100ms"
emulation RunFor "0.09"
log "MARKER PC_100ms"
cpu PC
log "MARKER STEP_1s"
emulation RunFor "0.9"
log "MARKER PC_1s"
cpu PC
log "MARKER STEP_10s"
emulation RunFor "9"
log "MARKER PC_10s"
cpu PC
quit
EOF

set +e
python3 - "$RENODE" "$RESC" "$LOG" << 'PY'
import subprocess, sys
renode, resc, log = sys.argv[1:]
with open(log, "w") as out:
    try:
        proc = subprocess.run(
            [renode, "--disable-xwt", "--console", "--plain", resc],
            stdout=out, stderr=subprocess.STDOUT, timeout=180,
        )
        sys.exit(proc.returncode)
    except subprocess.TimeoutExpired:
        out.write("\nWALL_CLOCK_CAP 180s\n")
        sys.exit(124)
PY
rc=$?
set -e
echo "renode_exit $rc"
# The log is the record. A non-zero exit still leaves boot.log for STATUS.
exit 0
