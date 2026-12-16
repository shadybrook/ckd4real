# What the open defects mean for flight

11 December 2026. No new processor, motion sensor, or regulator is justified. The release candidate remains `rev-c/rework/cad/Quad-FC-RevC.kicad_pro`. This note does not edit it.

## Simulator limits, not missing parts

- S1. The ICM-42688-P, BMP390, and W25Q128 are already on the schematic. Renode's `STM32H7_SPI` refused a Python peripheral, so the firmware never read their IDs. That is a missing simulator adapter.
- S2, virtual half. A real H743 timer requests DMA. This model does not. The pins are not shown to be wrong. The 470 ohm resistors still assume an ESC lead of 150 pF or less.
- S3. CMSIS writes memory-protection region 16. The model needed a seventeenth zeroed slot. The PCB was not changed.
- S4. USART3 is the CRSF receiver. An empty file during a boot with no receiver attached is expected. USB is the console.

## Not a respin yet

- F4. 5.133 V against a 5.10 V ceiling comes from a behavioral model with an assumed loop, during the step. The vendor switching run did not finish. The 330 ohm preload did not fix it. A different regulator waits on the named receiver and GNSS absolute-maximum ratings, or on a capacitor change plus a rerun.
- F5. 24.32 ns against 20 ns starts from an 18 ns driver edge plus 50 pF, 54 ohm, and a 3 m cable. The pair on the board is 9.2 mm and matched. USB configures the board on the bench. It is not in the airborne control loop. A lower-capacitance protection diode is the only part swap to consider, and only after a real cable fails to enumerate.

## First flight, without a new chip

- S5. `CW0_DEG` is still a placeholder. A wrong alignment can flip the aircraft on arm. The CAD read is in `gyro-align.md`. The current-meter scale waits for the shunt on the aircraft.
- S6. Keep the 100 kilohm bleeders. The 3 kilohm value changes the scale. The protection switch is already on the board. The check is the ESC-on, computer-off bench.

## Before an order

- F1 and F2 are the empty manufacturing package and the unreleased bill of materials.
- F3 is the unmeasured Aking bay. It is the only open item that can force a new outline, and only after calipers. C72 is about 3.1 mm tall; plate gap is part of this same measurement, not a new electrical defect.

The off-board ESC, BEC, receiver, and GNSS are not on this board. Replacing the flight-computer chip does not create them. The first physical gate after a board exists is still propellers off.
