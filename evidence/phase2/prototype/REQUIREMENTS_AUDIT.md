# Rev B requirements audit

Status: **unsigned**. The open layout rows block Phase 3. This audit does not re-open the KiCad board. `cad/Quad-FC-RevB` is not in this checkout, so no row below is a fresh ERC or DRC result. Rows marked present or added repeat the earlier Rev B audit and point at the diagnostic evidence in this repo. A later read of the board can confirm them. It cannot be claimed from this file.

Allowed statuses are present, added, electrically estimated / layout open, and omitted with a reason.

| Function | Status | Evidence |
| --- | --- | --- |
| Flight MCU, four bidirectional ESC timers, and one spare timer pad | present | Earlier Rev B audit: STM32H743VIT6, PC6–PC9 on TIM3, PD12 spare on TP18. Board file not re-read here. |
| IMU and vibration control | present | Earlier Rev B audit: ICM-42688-P, dedicated SPI, local 4.7 Ω and 4.7 µF filter. The accessory envelope uses the 3.4 µF effective filter value from that model. [Accessory results](../sim-review/accessory/results.csv). |
| Barometer | present | Earlier Rev B audit: BMP390 on I²C1 at 0x76. Board file not re-read here. |
| External compass | present | Earlier Rev B audit: compass on the GNSS connector only. Module pull-ups and levels stay unconfirmed until the module is chosen. |
| Blackbox | present | Earlier Rev B audit: W25Q128 on SPI2, separate from the IMU. A later WSON package is only a floorplan option for the motor-switch corridor. |
| USB configuration | present | Earlier Rev B audit: GCT USB4105 and USBLC6-2SC6, separate from the 5 V flight supply. USB eye geometry is not in this checkout. [Signal check](signal-checks.json). |
| Boot, reset, and SWD | present | Earlier Rev B audit: BOOT0 pulldown, SWDIO, SWCLK, NRST, and target voltage. Option bytes remain a bring-up check. |
| Four motor signals | present | Earlier Rev B audit: 33 Ω series resistors, 100 kΩ pulldowns, keyed signal connector, telemetry RX. That 33 Ω part sources 32 mA with the weak driver bound and 88 mA with a stiff pin. The replacement for a short lead is 470 Ω, which holds the short at 6.95 mA and keeps a 1.25 µs pulse inside ±10% at an assumed 100 pF. A longer lead is not covered. [Series sweep](../sim-review/motor-series/README.md). |
| Battery voltage sense | electrically estimated / layout open | Divider and ADG7421F fault behavior match the saved sweep, and ±25.2 V faults stay off the ADC pins. The protected route stopped with seven opens. Pack voltage stays off the active ADC pad until a repacked copy routes clean. [Sense comparison](../sim-review/sense/comparison.csv). |
| Current sense | electrically estimated / layout open | Same front end and the same stopped route as the battery sense. ESC scaling stays uncalibrated. [Sense comparison](../sim-review/sense/comparison.csv). |
| Core 3.3 V and isolated reservoir | added | Earlier Rev B audit: fuse, reverse-polarity MOSFET, charge limit, LM66100, 330 µF reservoir, AP7361C-33FGE-7. The diagnostic envelope holds the core window through the 650 µs dip with 0.477 V of dropout headroom. The U-DFN via field is still a layout note. [Redesign](../sim-review/REDESIGN.md). |
| Receiver and GNSS 5 V | added | Earlier Rev B audit: TPS630701 and independent TPS2553 switches. The diagnostic envelope holds 4.80–5.10 V through the dips, the load step, and a one-port short. The 2 A BEC clamp is touched during the dip, so current margin stays unqualified. [Accessory results](../sim-review/accessory/results.csv). |
| Connector and motor-line protection | electrically estimated / layout open | TMUX1511 default-off holds the ESC pin at 10 mV, and the 3.6 V powered-off leakage is 2.00 µA. The route stopped with nine opens, all on that switch. Place it in a reserved corridor. Do not run a fourth route of the present resistor strip. [Motor results](../sim-review/motor/results.csv). |
| Keyed CRSF and separate GNSS connectors | present | Earlier Rev B audit: JST GH pin order, TX/RX crossed in the harness. Mating pinout is rechecked when the modules are fixed. |
| Spare UART | present | Earlier Rev B audit: USART2 on PD5/PD6 solder pads. Preserve the pads during the repacks. |
| Status LED | added | Earlier Rev B audit: PE3, 1 kΩ, red LED. Board file not re-read here. |
| Buzzer | added | Earlier Rev B audit: switched return, reset pulldown, flyback diode, branch fuse. Board file not re-read here. |
| Video, analog OSD, and camera | omitted with a reason | Video power, an on-board OSD, and a VTX add heat and noise on the 46 mm board. Serial control can use the spare UART later. Aircraft control, CRSF, and GNSS stay independent. |
| Ground, bypass, and USB routing | added | Earlier Rev B audit: L2 ground, L3 core 3.3 V, local bypass, paired USB data. Impedance and the eye stay for Phase 3, after geometry is read from the board. |
| Bring-up test points | added | Earlier Rev B audit: ground, 5 V input, reservoir, 3.3 V, IMU rail, NRST, SWD, and M1–M4. TP10 and TP11 stay disconnected from pack and ESC sense until the sense candidate routes clean. |

## What blocks the signature

- Battery sense, current sense, and connector protection are layout open.
- The U-DFN thermal number uses the datasheet reference board, not the 46 mm copper.
- The accessory dip touches the modeled 2 A BEC clamp. A measured BEC waveform is still required before that current margin is qualified.
- USB, DShot, and IMU SPI have no geometry in this checkout. Their checkers record `geometry missing` and cannot pass. [Signal checks](signal-checks.json).

Phase 3 does not start from this unsigned audit.
