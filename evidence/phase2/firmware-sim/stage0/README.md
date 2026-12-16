# Stage 0 host build

The Betaflight host target was fetched and built. It was not flown, so this stage is not passed.

| Item | Value |
| --- | --- |
| Source | https://github.com/betaflight/betaflight.git |
| Commit | `e1187fde5e6404eada0e0538666d2ab79f600f56` |
| Binary | `/tmp/betaflight-sitl/obj/betaflight_2027.6.0_SITL` |
| Make | `make TARGET=SITL` after a serial retry. The first parallel build failed while locking `.git/config` for the submodules. |

The binary only opens UDP links for an external simulator (`--ip`, ports for Gazebo and RealFlight). This checkout has no 6-degree-of-freedom peer that speaks those links. Seed `20261209` was not flown. Hover, failsafe, and the byte-identical rerun were not measured.

Stage 1 is unchanged and is not passed. Renode's timer does not request DMA, and SPI1 and SPI2 are placeholders.
