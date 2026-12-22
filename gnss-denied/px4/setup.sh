#!/usr/bin/env bash
# Fetch and build PX4 v1.18.0 with its built-in simulator (SIH): no Gazebo, no graphics card. About 5 minutes on 4 cores.
set -euo pipefail
PX4_DIR=${PX4_DIR:-/home/user/px4/px4-autopilot}
VENV=${PX4_VENV:-$(dirname "$PX4_DIR")/venv}
mkdir -p "$(dirname "$PX4_DIR")"
[ -d "$PX4_DIR/.git" ] || GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 --branch v1.18.0 https://github.com/PX4/px4-autopilot "$PX4_DIR"
[ -d "$VENV" ] || uv venv -p python3.13 "$VENV"
uv pip install -q -p "$VENV/bin/python" -r "$PX4_DIR/Tools/setup/requirements.txt" pymavlink numpy
cd "$PX4_DIR"
git submodule update --init --depth 1 src/modules/mavlink/mavlink src/lib/events/libevents src/lib/heatshrink/heatshrink src/lib/cdrstream/cyclonedds \
  src/lib/cdrstream/rosidl src/modules/uxrce_dds_client/Micro-XRCE-DDS-Client src/drivers/gps/devices src/lib/crypto/libtomcrypt src/lib/crypto/libtommath src/lib/crypto/monocypher
for s in src/modules/mavlink/mavlink src/modules/uxrce_dds_client/Micro-XRCE-DDS-Client src/lib/events/libevents src/lib/cdrstream/cyclonedds src/drivers/gps/devices; do
  git -C "$s" submodule update --init --recursive --depth 1
done
PATH="$VENV/bin:$PATH" VIRTUAL_ENV="$VENV" make px4_sitl_sih -j"${JOBS:-$(nproc)}"
echo "ready: $VENV/bin/python agp_backdoor.py --mode 1 --vio"
