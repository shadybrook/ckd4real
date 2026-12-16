# Gate stop after the two sense placements

10 December 2026. The active board was not replaced.

- Sense placement A had no back-side courtyard for the ADG7421F with 1 mm clearance. Record: `repack/sense-a/README.md`.
- Sense placement B had no front courtyard for that switch inboard of the left edge, including with 0402 dividers. Record: `repack/sense-b/README.md`.
- The motor corridor, the 470 Ω change, the TMUX1511, and the AP7361C via field did not start.
- `board-geometry.json` was not written. USB, DShot, and IMU SPI stay `geometry missing`. DShot is not scored from a length this board does not have.
- The 512-draw hash `eac667aaa4e8660cf288984049d6525d7949b64c0a7b94afd29380db53e222a5` is unchanged. 470 Ω was not fitted, so the set was not retired and `--official` was not run.
- Installation stays at the 180° yaw that clears the frame screen. J2 was not moved.

## Firmware

Stage 1 stays stopped. Renode's timer does not request DMA, and SPI1 and SPI2 are placeholders. No timer-DMA patch was built in this pass, so Stage 1 is not passed. The coverage note is `evidence/phase2/firmware-sim/stage1/renode-coverage.md`.

Stage 0 needs Betaflight's host build and the 6-degree-of-freedom model from `evidence/phase2/sim-review/FIRMWARE_SIM_PLAN.md`. That host build is not in this checkout, so Stage 0 was not run and is not passed.
