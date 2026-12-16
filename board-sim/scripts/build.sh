#!/bin/sh
# Build QUADFC_H743 from the pinned Betaflight commit into this folder.
# Leaves rev-c, cad/, and evidence/phase2 untouched.

set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
COMMIT=e1187fde5e6404eada0e0538666d2ab79f600f56
SRC="$ROOT/third-party/betaflight"
CFG="$ROOT/target/QUADFC_H743/config.h"

if [ ! -d "$SRC/.git" ]; then
  if [ -d /tmp/betaflight-sitl/.git ]; then
    git clone --shared /tmp/betaflight-sitl "$SRC"
  else
    git clone https://github.com/betaflight/betaflight.git "$SRC"
  fi
fi
git -C "$SRC" checkout --detach "$COMMIT"

# Hydrate one submodule at a time. A parallel update locks .git/config.
# src/config is replaced by the Betaflight config submodule, so the board
# file is copied in after that.
if [ -d "$SRC/src/config" ] && [ ! -e "$SRC/src/config/.git" ]; then
  rm -rf "$SRC/src/config"
fi
git -C "$SRC" submodule update --init -- src/config
git -C "$SRC" submodule update --init -- lib/modules/dronecan/libcanard
git -C "$SRC" submodule update --init -- lib/modules/mavlink

mkdir -p "$SRC/src/config/configs/CUST/QUADFC_H743"
cp "$CFG" "$SRC/src/config/configs/CUST/QUADFC_H743/config.h"

# Betaflight 2027.6.0 requires Arm GNU toolchain 13.3.1. Homebrew's compiler is newer.
make -C "$SRC" arm_sdk_install
make -C "$SRC" CONFIG=QUADFC_H743 -j"$(sysctl -n hw.ncpu 2>/dev/null || echo 4)"

ELF=$(find "$SRC/obj" -name '*QUADFC_H743*.elf' -print | head -1)
if [ -z "$ELF" ]; then
  echo "ELF not found under $SRC/obj" >&2
  exit 1
fi
mkdir -p "$ROOT/evidence"
cp "$ELF" "$ROOT/evidence/quadfc_h743.elf"
shasum -a 256 "$ROOT/evidence/quadfc_h743.elf" | tee "$ROOT/evidence/elf.sha256"
echo "BETAFLIGHT $COMMIT" | tee "$ROOT/evidence/sources.txt"
arm-none-eabi-gcc --version | head -1 | tee -a "$ROOT/evidence/sources.txt"
