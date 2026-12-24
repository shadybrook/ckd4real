#!/bin/sh
# Build QUADFC_F722 against the pinned Betaflight checkout (board-sim). Gate: exit 0 and an ELF.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
SRC=${BF_SRC:-$HOME/100xDevs/flight-computer/ckd4real/board-sim/third-party/betaflight}
mkdir -p "$SRC/src/config/configs/CUST/QUADFC_F722"
cp "$ROOT/fw/QUADFC_F722/config.h" "$SRC/src/config/configs/CUST/QUADFC_F722/config.h"
make -C "$SRC" CONFIG=QUADFC_F722 -j"$(sysctl -n hw.ncpu 2>/dev/null || echo 4)" > "$ROOT/fw/QUADFC_F722/build.log" 2>&1 || { tail -30 "$ROOT/fw/QUADFC_F722/build.log"; exit 1; }
ELF=$(find "$SRC/obj" -name '*QUADFC_F722*.elf' -newer "$ROOT/fw/QUADFC_F722/config.h" | head -1)
[ -n "$ELF" ] || { echo "no ELF" >&2; exit 1; }
mkdir -p "$ROOT/fw/QUADFC_F722/out"
shasum -a 256 "$ELF" | sed "s#$SRC/##" > "$ROOT/fw/QUADFC_F722/out/elf.sha256"
"$SRC/tools/arm-gnu-toolchain-13.3.rel1-darwin-arm64-arm-none-eabi/bin/arm-none-eabi-size" "$ELF" | tee "$ROOT/fw/QUADFC_F722/out/size.txt"
echo "BETAFLIGHT $(git -C "$SRC" rev-parse HEAD)" > "$ROOT/fw/QUADFC_F722/out/sources.txt"
