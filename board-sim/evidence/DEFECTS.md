# Defect records

11 December 2026. This is the full known list. Each record has a requirement, the observed fact, the evidence, and whether it blocks a fabrication export. Nothing here is an order, a Gerber export, or a signature. `cad/`, `evidence/phase2/`, and `rev-c/` were not modified.

## Blocks a fabrication export

### F1. No manufacturing package

- Requirement: copper, mask, silk, paste, drills, outline, pick-and-place, stack-up, assembly drawing, and hashes from one checkout.
- Observed: every fabrication-file row in `evidence/phase2/prototype/FAB_CHECKLIST.md` is absent.
- Evidence: that checklist, section "Fabrication files still empty."
- Blocks export: yes.

### F2. Bill of materials unreleased

- Requirement: manufacturer, orderable part number, checked footprint, quantity, source, date, and a second source for each critical part.
- Observed: STM32H743VIT6, ICM-42688-P, BMP390, W25Q128JVSIQ, AP7361C-33FGE-7, TPS630701, TPS2553DBVR, LM66100, ADG7421F, and TMUX1511 are candidates marked not released.
- Evidence: `evidence/phase2/prototype/FAB_CHECKLIST.md`, candidate-parts table.
- Blocks export: yes.

### F3. Frame not measured

- Requirement: body inner width, plate gap, and arm-bolt positions of the AkingFPV 4-inch frame before an order.
- Observed: the 180 mm wheelbase is the product page only. Those three cells are blank. The Rev C candidate is about 46 mm. The signed outline in this checkout is 47.200 × 46.000 mm.
- Evidence: `evidence/phase2/prototype/frame-fit.md`.
- Blocks export: yes. Software cannot close this record.

### F4. Accessory rail step

- Requirement: the receiver and GNSS rails stay inside 4.80–5.10 V.
- Observed: the simultaneous load step reached 5.133 V. Extra capacitance clears that screen only inside the behavioral model. TI's PSpice run of an adjustable TPS63070 stopped at 0.365 ms and is not a pass.
- Evidence: `rev-c/fixes/REVIEW.md` and `rev-c/continuation/REVIEW.md`.
- Blocks export: yes, until the disposition below is signed, or the port capacitance is changed and the case is rerun.

### F5. USB edge screen

- Requirement: the slow host-to-device edge finishes within 20 ns.
- Observed: 24.32 ns. The test source edge is already 18 ns into 50 pF, 54 ohm, and a 3 m cable. The pair on the board is 9.2 mm and matched. Orientations A and B are the same circuit in that model.
- Evidence: `rev-c/simulation/REVIEW.md` and `rev-c/continuation/REVIEW.md`.
- Blocks export: yes, until the disposition below is signed, or the protection-device capacitance is changed and the case is rerun.

## Does not block a fabrication export

### S1. Sensors unread in simulation

- Requirement: the virtual chip reads gyro `0x47`, barometer `0x60` at I2C `0x76`, and flash `EF 40 18`.
- Observed: the scheduler hook fires. A Python peripheral is refused. `SPI.GenericSpiFlash` does register at `@ spi1`, and it does not return gyro register `0x75` = `0x47`. No CLI `status` line exists.
- Evidence: `board-sim/evidence/boot.md`, `board-sim/evidence/attach.log`, and `board-sim/evidence/spi-slave.md`.
- Blocks export: no.

### S2. No virtual DShot

- Requirement: a timer DMA request produces a bit-exact frame on PC6–PC9, with the bit period within ±5% of 3.33 µs.
- Observed: Renode's timer does not request DMA. The 470 ohm motor resistors still assume an ESC lead of 150 pF or less.
- Evidence: `board-sim/sim/dma_gate.md`.
- Blocks export: no. It blocks a propellers-on motor test after a board exists.

### S3. Seventeenth protection region

- Requirement: the H743 implements memory-protection regions 0–15.
- Observed: CMSIS `SystemInit` also writes region 16. The model aborted until the platform was given 17 slots. That slot is zeros only. The PCB was not changed.
- Evidence: `board-sim/evidence/boot.md`.
- Blocks export: no.

### S4. Empty serial log

- Requirement: a captured serial transcript if a command-line result is claimed.
- Observed: USART3 produced an empty file. No command-line text was captured.
- Evidence: `board-sim/evidence/uart3.log`.
- Blocks export: no.

### S5. Gyro rotation and current scale

- Requirement: the ICM-42688-P alignment and the current-meter scale match the built board.
- Observed: the firmware target uses `CW0_DEG` and Betaflight's default current scale. Neither has been measured.
- Evidence: `board-sim/target/QUADFC_H743/config.h`.
- Blocks export: no. They block a correct first firmware config on a built board.

### S6. Sense bleeders

- Requirement: the ADC bleeders stay at the locked 100 kilohm until an unpowered measurement with the ESC powered.
- Observed: a 3.0 kilohm candidate pulls the modeled leakage under 50 mV and changes the divider scale.
- Evidence: `evidence/phase2/prototype/LOCKED_RATINGS.md` and `rev-c/fixes/REVIEW.md`.
- Blocks export: no, if the first board keeps 100 kilohm and the measurement waits for that bench.

## Unsigned dispositions

These sentences are not a signature. A person still has to accept or reject them.

### F4, unsigned

The DC window stays 4.80–5.10 V after the accessory rails have settled. The 5.133 V result is a transient finding from the simultaneous load step. It waits on the absolute-maximum ratings of the receiver and GNSS modules that have not been chosen. It is not signed.

### F5, unsigned

The 24.32 ns result is the slow driver-plus-cable corner: an 18 ns source edge, 50 pF, 54 ohm, and a 3 m cable. It is not a length failure of the 9.2 mm pair. It is not signed.

## Release candidate

The release candidate is the DRC-clean Rev C board at `rev-c/rework/cad/Quad-FC-RevC.kicad_pro`. KiCad 10 reported 0 board violations, 0 opens, and 0 schematic parity errors on that file. ERC still has 0 errors and 4 inherited warnings. This folder does not copy or modify that project. The board remains on the review hold written in `rev-c/rework/README.md`.

F1 stays empty until F3, F4, and F5 each have a signed disposition. Exporting Gerbers from that unsigned hold would create a package the fabrication checklist still forbids.

## After the export decision

S1 and S2 stay on the simulator list. The next simulator change, when it is scheduled, is an SPI peripheral that `STM32H7_SPI` can register. The timer-DMA patch stays behind that registration. Neither item is part of this export decision.
