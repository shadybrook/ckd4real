# Rev B requirements audit

Status: **unsigned**. The open layout rows block a manufacturing release. Milestone M1 re-read `cad/Quad-FC-RevB` on 10 December 2026. ERC has 0 errors and 4 strap warnings. DRC, opens, and schematic parity are 0. The reports are in [m1-baseline](m1-baseline/). Rows that still cite the earlier audit are marked that way.

Allowed statuses are present, added, electrically estimated / layout open, and omitted with a reason.

| Function | Status | Evidence |
| --- | --- | --- |
| Flight MCU, four bidirectional ESC timers, and one spare timer pad | present | Earlier Rev B audit: STM32H743VIT6, PC6–PC9 on TIM3, PD12 spare on TP18. Board file not re-read here. |
| IMU and vibration control | present | Earlier Rev B audit: ICM-42688-P, dedicated SPI, local 4.7 Ω and 4.7 µF filter. The accessory envelope uses the 3.4 µF effective filter value from that model. [Accessory results](../sim-review/accessory/results.csv). |
| Barometer | present | Earlier Rev B audit: BMP390 on I²C1 at 0x76. Board file not re-read here. |
| External compass | present | Earlier Rev B audit: compass on the GNSS connector only. Module pull-ups and levels stay unconfirmed until the module is chosen. |
| Blackbox | present | Earlier Rev B audit: W25Q128 on SPI2, separate from the IMU. A later WSON package is only a floorplan option for the motor-switch corridor. |
| USB configuration | present | GCT USB4105 and USBLC6-2SC6, separate from the 5 V flight supply. The owner signed an outline change on 10 December 2026. The right Edge.Cuts line is now x = 135.200 mm. The J1 courtyard ends at x = 135.075 mm, 0.125 mm inside that edge. Parts were not moved. There is no fabricator stack-up, so this is not an eye. DRC on the copy: 0 violations, 0 opens, 0 parity misses. |
| Boot, reset, and SWD | present | Earlier Rev B audit: BOOT0 pulldown, SWDIO, SWCLK, NRST, and target voltage. Option bytes remain a bring-up check. |
| Four motor signals | present | R1 to R4 are 470R in the same 0603 footprints, at x = 122.8 mm. The committed file had 33R. A short through 33 Ω is 32.2 mA on the weak pin model and 87.9 mA on a stiff pin, both above the 20 mA absolute maximum. 470 Ω holds those shorts at 6.12 mA and 6.95 mA for a lead of 150 pF or less. 180 Ω and 220 Ω stay the alternatives up to 330 pF. [Lead limit](../sim-review/motor-lead/README.md). |
| Battery voltage sense | omitted with a reason | Deferred to Rev C by owner signature on 10 December 2026. The divider and ADG7421F behavior stay in the saved sweep. Three floorplans found no clear rectangle, so the circuit is not on this board. Pack voltage stays off the ADC pads. Bring-up cannot read battery voltage until Rev C. [Sense comparison](../sim-review/sense/comparison.csv). |
| Current sense | omitted with a reason | Deferred with the battery sense. ESC scaling stays uncalibrated. Bring-up cannot read current until Rev C. [Sense comparison](../sim-review/sense/comparison.csv). |
| Core 3.3 V and isolated reservoir | added | Earlier Rev B audit: fuse, reverse-polarity MOSFET, charge limit, LM66100, 330 µF reservoir, AP7361C-33FGE-7. The diagnostic envelope holds the core window through the 650 µs dip with 0.477 V of dropout headroom. The U-DFN via field is still a layout note. [Redesign](../sim-review/REDESIGN.md). |
| Receiver and GNSS 5 V | added | Earlier Rev B audit: TPS630701 and independent TPS2553 switches. The diagnostic envelope holds 4.80–5.10 V through the dips, the load step, and a one-port short. The 2 A BEC clamp is touched during the dip, so current margin stays unqualified. [Accessory results](../sim-review/accessory/results.csv). |
| Connector and motor-line protection | electrically estimated / layout open | TMUX1511 default-off holds the ESC pin at 10 mV, and the 3.6 V powered-off leakage is 2.00 µA. One placement in a corridor away from R1 to R4, at (92.5, 103.5), overlapped neighboring courtyards and is an extra footprint. It is not on `cad/`. The old resistor-strip routes stay closed. [Motor results](../sim-review/motor/results.csv). |
| Keyed CRSF and separate GNSS connectors | present | Earlier Rev B audit: JST GH pin order, TX/RX crossed in the harness. Mating pinout is rechecked when the modules are fixed. |
| MSP video link | present | USART2 on PD5 and PD6. The transmitter connects by signal and ground only. Its power stays off this board, from the battery side or its own regulator. No video regulator is added. The video system, the ground receiver, and the screen are not chosen. |
| Status LED | added | Earlier Rev B audit: PE3, 1 kΩ, red LED. Board file not re-read here. |
| Buzzer | added | Earlier Rev B audit: switched return, reset pulldown, flyback diode, branch fuse. Board file not re-read here. |
| Analog OSD and camera | omitted with a reason | There is no analog OSD chip. Adding one is a board change and needs a signature. The digital video link is the MSP row above, with transmitter power off-board. |
| Ground, bypass, and USB routing | added | Earlier Rev B audit: L2 ground, L3 core 3.3 V, local bypass, paired USB data. Lengths are now recorded. Impedance and the eye wait for a fabricator stack-up. |
| Bring-up test points | added | Earlier Rev B audit: ground, 5 V input, reservoir, 3.3 V, IMU rail, NRST, SWD, and M1–M4. TP10 and TP11 stay disconnected from pack and ESC sense. Sense is deferred to Rev C. |

## What is still open

- Battery sense and current sense are deferred to Rev C. The owner signed that deferral on 10 December 2026. T3 bring-up does not include a battery-voltage reading or a current reading. The sense-back copy, with 36 opens, does not replace `cad/`. Connector protection is still layout open.
- The U-DFN thermal number uses the datasheet reference board, not the 46 mm copper. The via field is recorded when it is on the board. No junction temperature is invented for this outline.
- The 3 A BEC figure is an estimated source contract. A bench measurement on a built board replaces it. Layout and manufacturing files do not wait for that capture.
- USB, DShot, and IMU SPI lengths were read on 10 December 2026. R1 to R4 are now 470R. No stack-up is recorded, so none of the three is an electrical pass. The USB pair is still a geometry report, not an eye.
- The right outline is x = 135.200 mm. KiCad 10.0.8 on that copy: 0 DRC violations, 0 opens, 0 parity misses, and 4 ERC warnings. The report is [edge-470/drc.json](../../../repack/edge-470/drc.json).
- IMU center distances on the verified board: 12.065 mm from U1, 14.017 mm from L1, and 9.821 mm from U5. The IMU stays where it is.
- The 5 V load table and the ESC/BEC rule are [LOAD_TABLE.md](LOAD_TABLE.md) and [BEC_SELECTION.md](BEC_SELECTION.md). The windows are unchanged. Receiver, GNSS, buzzer, and ESC currents are blank until those parts are named.

This file is the traceability checklist. A signature is required before a locked number changes and before an order. It is not required before a repack, a simulation, or a manufacturing-file export.
