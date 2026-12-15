#!/bin/sh
# Fetch the parts of ST's STM32CubeWL that the L1 image builds against, pinned to the commits it was
# tested with, into fw/third_party (git-ignored, ~11 MB). Run once before `make -C fw stm32`.
set -eu
FW=$(cd "$(dirname "$0")/.." && pwd)
TP="$FW/third_party"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

CUBEWL=427a3d5b9c848f2bb519af361b585185398e69fc
SUBGHZ=2d781a694803c695bc29a1308326033210022478
HAL=e38884401956a04dde853ef71934ad3b549c2f63
CMSIS_DEV=71a0b7860e700f7ca11afe4c4afd6cef684ad9bb

get() {   # repo dir commit [sparse paths...]
    repo=$1; dir=$2; rev=$3; shift 3
    git init -q "$TMP/$dir"
    git -C "$TMP/$dir" remote add origin "https://github.com/STMicroelectronics/$repo.git"
    if [ $# -gt 0 ]; then git -C "$TMP/$dir" sparse-checkout set --no-cone "$@"; fi
    git -C "$TMP/$dir" fetch -q --depth 1 --filter=blob:none origin "$rev"
    git -C "$TMP/$dir" checkout -q FETCH_HEAD
}
get STM32CubeWL cubewl $CUBEWL /Drivers/CMSIS/Core/Include /Drivers/CMSIS/Include /Drivers/CMSIS/LICENSE.txt \
    /Utilities/timer /Utilities/misc
get stm32-mw-subghz-phy subghz $SUBGHZ
get stm32wlxx_hal_driver hal $HAL
get cmsis_device_wl cmsis_dev $CMSIS_DEV

rm -rf "$TP"
mkdir -p "$TP/CMSIS/Core/Include" "$TP/CMSIS/Device/Include" "$TP/CMSIS/Device/Source" \
    "$TP/STM32WLxx_HAL_Driver" "$TP/SubGHz_Phy" "$TP/Utilities"
if [ -d "$TMP/cubewl/Drivers/CMSIS/Core/Include" ]; then
    cp "$TMP"/cubewl/Drivers/CMSIS/Core/Include/*.h "$TP/CMSIS/Core/Include/"
else
    cp "$TMP"/cubewl/Drivers/CMSIS/Include/*.h "$TP/CMSIS/Core/Include/"
fi
cp "$TMP/cubewl/Drivers/CMSIS/LICENSE.txt" "$TP/CMSIS/"
cp "$TMP"/cmsis_dev/Include/stm32wle5xx.h "$TMP"/cmsis_dev/Include/stm32wlxx.h \
    "$TMP"/cmsis_dev/Include/system_stm32wlxx.h "$TP/CMSIS/Device/Include/"
cp "$TMP/cmsis_dev/Source/Templates/gcc/startup_stm32wle5xx.s" "$TMP/cmsis_dev/Source/Templates/system_stm32wlxx.c" \
    "$TMP/cmsis_dev/Source/Templates/gcc/linker/STM32WLE5XX_FLASH.ld" "$TP/CMSIS/Device/Source/"
cp "$TMP/cmsis_dev/LICENSE.md" "$TP/CMSIS/Device/"
cp -r "$TMP/hal/Inc" "$TMP/hal/Src" "$TMP/hal/LICENSE.md" "$TP/STM32WLxx_HAL_Driver/"
rm -f "$TP"/STM32WLxx_HAL_Driver/Src/*_template.c
cp -r "$TMP/subghz/radio_driver" "$TMP/subghz/LICENSE.md" "$TP/SubGHz_Phy/"
cp -r "$TMP/cubewl/Utilities/timer" "$TMP/cubewl/Utilities/misc" "$TP/Utilities/"
rm -rf "$TP"/Utilities/*/_htmresc "$TP"/Utilities/*/Release_Notes.html
cat > "$TP/SOURCES.md" <<EOT
# Third-party sources (unmodified copies, fetched by fw/tools/fetch_cube.sh)

| folder | from github.com/STMicroelectronics | commit |
|---|---|---|
| CMSIS/Core | STM32CubeWL Drivers/CMSIS | $CUBEWL |
| CMSIS/Device | cmsis_device_wl | $CMSIS_DEV |
| STM32WLxx_HAL_Driver | stm32wlxx_hal_driver | $HAL |
| SubGHz_Phy | stm32-mw-subghz-phy (radio_driver) | $SUBGHZ |
| Utilities | STM32CubeWL Utilities/timer, misc | $CUBEWL |

Each folder keeps its LICENSE file (BSD-3-Clause / Apache-2.0, ST and Arm).
EOT
echo "fetched into $TP ($(du -sh "$TP" | cut -f1))"
