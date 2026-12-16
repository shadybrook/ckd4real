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
| USB configuration | present | Earlier Rev B audit: GCT USB4105 and USBLC6-2SC6, separate from the 5 V flight supply. M1 recorded the USB pair lengths. There is no fabricator stack-up, so this is not an eye. The J1 front courtyard crosses the right board edge by 1.075 mm. [Geometry](m1-baseline/cad-geometry.txt). |
| Boot, reset, and SWD | present | Earlier Rev B audit: BOOT0 pulldown, SWDIO, SWCLK, NRST, and target voltage. Option bytes remain a bring-up check. |
| Four motor signals | present | Earlier Rev B audit: 33 Ω series resistors, 100 kΩ pulldowns, keyed signal connector, telemetry RX. That 33 Ω part sources 32 mA with the weak driver bound and 88 mA with a stiff pin. 470 Ω holds the short at 6.95 mA and the 1.25 µs pulse inside ±10% up to 150 pF. 180 Ω and 220 Ω extend the lead to 330 pF. A 470 pF lead is not covered. [Lead limit](../sim-review/motor-lead/README.md). |
| Battery voltage sense | electrically estimated / layout open | Divider and ADG7421F fault behavior match the saved sweep, and ±25.2 V faults stay off the ADC pins. The protected route stopped with seven opens. Pack voltage stays off the active ADC pad until a repacked copy routes clean. [Sense comparison](../sim-review/sense/comparison.csv). |
| Current sense | electrically estimated / layout open | Same front end and the same stopped route as the battery sense. ESC scaling stays uncalibrated. [Sense comparison](../sim-review/sense/comparison.csv). |
| Core 3.3 V and isolated reservoir | added | Earlier Rev B audit: fuse, reverse-polarity MOSFET, charge limit, LM66100, 330 µF reservoir, AP7361C-33FGE-7. The diagnostic envelope holds the core window through the 650 µs dip with 0.477 V of dropout headroom. The U-DFN via field is still a layout note. [Redesign](../sim-review/REDESIGN.md). |
| Receiver and GNSS 5 V | added | Earlier Rev B audit: TPS630701 and independent TPS2553 switches. The diagnostic envelope holds 4.80–5.10 V through the dips, the load step, and a one-port short. The 2 A BEC clamp is touched during the dip, so current margin stays unqualified. [Accessory results](../sim-review/accessory/results.csv). |
| Connector and motor-line protection | electrically estimated / layout open | TMUX1511 default-off holds the ESC pin at 10 mV, and the 3.6 V powered-off leakage is 2.00 µA. The route stopped with nine opens, all on that switch. Place it in a reserved corridor. Do not run a fourth route of the present resistor strip. [Motor results](../sim-review/motor/results.csv). |
| Keyed CRSF and separate GNSS connectors | present | Earlier Rev B audit: JST GH pin order, TX/RX crossed in the harness. Mating pinout is rechecked when the modules are fixed. |
| MSP video link | present | USART2 on PD5 and PD6. The transmitter connects by signal and ground only. Its power stays off this board, from the battery side or its own regulator. No video regulator is added. The video system, the ground receiver, and the screen are not chosen. |
| Status LED | added | Earlier Rev B audit: PE3, 1 kΩ, red LED. Board file not re-read here. |
| Buzzer | added | Earlier Rev B audit: switched return, reset pulldown, flyback diode, branch fuse. Board file not re-read here. |
| Analog OSD and camera | omitted with a reason | There is no analog OSD chip. Adding one is a board change and needs a signature. The digital video link is the MSP row above, with transmitter power off-board. |
| Ground, bypass, and USB routing | added | Earlier Rev B audit: L2 ground, L3 core 3.3 V, local bypass, paired USB data. Lengths are now recorded. Impedance and the eye wait for a fabricator stack-up. |
| Bring-up test points | added | Earlier Rev B audit: ground, 5 V input, reservoir, 3.3 V, IMU rail, NRST, SWD, and M1–M4. TP10 and TP11 stay disconnected from pack and ESC sense until the sense candidate routes clean. |

## What is still open

- Battery sense, current sense, and connector protection are layout open until a clean routed copy exists. The sense-back copy has 36 opens and 5 parity discrepancies after the zone refill. It does not replace `cad/`.
- The U-DFN thermal number uses the datasheet reference board, not the 46 mm copper. The via field is recorded when it is on the board. No junction temperature is invented for this outline.
- The 3 A BEC figure is an estimated source contract. A bench measurement on a built board replaces it. Layout and manufacturing files do not wait for that capture.
- USB, DShot, and IMU SPI lengths were read on 10 December 2026. DShot is still the fitted 33 Ω parts; the locked value is 470 Ω. No stack-up is recorded, so none of the three is an electrical pass. [Geometry](m1-baseline/cad-geometry.txt).
- IMU center distances on the verified board: 12.065 mm from U1, 14.017 mm from L1, and 9.821 mm from U5. The IMU stays where it is.
- The 5 V load table and the ESC/BEC rule are [LOAD_TABLE.md](LOAD_TABLE.md) and [BEC_SELECTION.md](BEC_SELECTION.md). The windows are unchanged. Receiver, GNSS, buzzer, and ESC currents are blank until those parts are named.

This file is the traceability checklist. A signature is required before a locked number changes and before an order. It is not required before a repack, a simulation, or a manufacturing-file export.
