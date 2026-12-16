# Board-sim status

10 December 2026. This file is the handoff. It does not change Rev C, the CAD, or the phase-2 evidence Codex is using.

## Built

Betaflight `e1187fde5e6404eada0e0538666d2ab79f600f56` (2027.6.0), config `QUADFC_H743`, Arm GNU toolchain 13.3.1.

ELF: `evidence/quadfc_h743.elf` (local; gitignored)

SHA-256: `9577be1ec5f97e086c581981c8f655b4b3f8af9585a98bbfd76239c9be069ae9`

`size` reported text 571353, data 8588, bss 109837. The first load segment is at `0x08000000` (664 bytes). The main executable segment is at `0x08040000` (548328 bytes) and the flash segments stay inside the first 1 MB, which is Renode's `flashBank1`.

Sensor identification model: `python3 sim/sensors/test_ids.py` printed `sensor ids ok`.

Platform overlay: `scripts/make-repl.py` removed the SPI1 and SPI2 tags and added `SPI.STM32H7_SPI` at `0x40013000` and `0x40003800`. The file that loaded is regenerated from the Renode 1.17.1 package. Output is `sim/renode/generated/quad-fc.repl`.

## Boot

Renode 1.17.1 (`1.17.1+20261123gite91f8232b`) loaded the ELF. The words at `0x08000000` and `0x08040000` match the file. The CPU took the reset vector at `0x080AD4E1` only after `VectorTableOffset` was set to `0x08000000`, because address 0 is ITCM in this platform.

With 17 MPU regions, `SystemInit` got past the clear loop. The log shows `HIT main`, `HIT tasksInit`, and `HIT scheduler`. USART3 stayed empty, so there is no CLI text. Details are in [boot.md](boot.md).

The sensor models were not accepted. `STM32H7_SPI` has no registration interface for a Python peripheral, so gyro, flash, and barometer IDs were not read by the firmware. Timer DMA is not passed. See `sim/dma_gate.md`. No DShot trace, no ESC model, no hover. Fabrication gates in [FABRICATION_GATES.md](FABRICATION_GATES.md) are unchanged.

Gyro alignment is `CW0_DEG` because the part's rotation is unmeasured. The current-meter scale is Betaflight's default, not a measurement of this shunt.

## Flight meaning

What each open defect means for a respin or a first flight is in [FLIGHT_MEANING.md](FLIGHT_MEANING.md). The gyro pin-1 CAD read is in [gyro-align.md](gyro-align.md). `GYRO_1_ALIGN` was not changed.

## Defects and fabrication

The full list is [DEFECTS.md](DEFECTS.md). F1 through F5 block a fabrication export. S1 through S6 do not. F4 and F5 have unsigned dispositions in that file. They are not signed.

The release candidate is `rev-c/rework/cad/Quad-FC-RevC.kicad_pro`. It is not copied here. Gerbers stay unexported until F3, F4, and F5 are signed. [FABRICATION_GATES.md](FABRICATION_GATES.md) is unchanged, and no row there is passed.

The meaning of each defect for flight is in [FLIGHT_MEANING.md](FLIGHT_MEANING.md). Pin 1 of U2 faces the FRONT label; `GYRO_1_ALIGN` was not changed ([gyro-align.md](gyro-align.md)). `STM32H7_SPI` registered a flash model and not a gyro ID ([spi-slave.md](spi-slave.md)). The first-board choices are in [DECISIONS.md](DECISIONS.md): the 5.133 V step and the 24.32 ns USB edge are accepted, and the frame target is a typical 36 mm 4-inch stack. This placement spans about 42 mm, so factory files of a 36 mm outline were not generated. The virtual gyro returned `0x47` once (`evidence/gyro-whoami.log`). Timer DMA was not reopened.
