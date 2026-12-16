# 5 V input load table

10 December 2026. The input contract is unchanged: 4.90–5.10 V in normal operation, from a source that can supply 3 A. The 3 A figure stays ESTIMATED until a built board is measured. The video transmitter is not on this table. Its power is off-board.

The named on-board parts draw their current from the 3.3 V rail, which comes from the 5 V input through the AP7361C. Receiver, GNSS, compass, and the external buzzer are on the accessory 5 V path. Their modules are not chosen, so those currents are blank.

| Load | Where it connects | Datasheet current | Source | Label |
| --- | --- | --- | --- | --- |
| Receiver | `V5_RX` |  | Module not chosen | ASSUMED |
| GNSS and compass | `V5_GNSS` |  | Module not chosen. The compass is on the GNSS connector | ASSUMED |
| External buzzer | `BUZ_5V`, fed from `V5_ACC` through F2 |  | The schematic labels it "External 5 V buzzer". No buzzer part is on the board. F2 is the fuse, not the load | ASSUMED |
| Status LED, D1 LTST-C190KRKT, through R22 1 kΩ from `VDD` | 3.3 V GPIO, so the 5 V input sees it through the linear regulator | Datasheet gives Vf 1.60 V minimum to 2.40 V maximum at 20 mA. It gives no typical Vf and no current for this resistor | Lite-On DS-22-99-0151, revision H, 9 April 2021, electrical characteristics | The circuit current is not a datasheet row |
| IMU, ICM-42688-P | 3.3 V rail | 0.88 mA typical, 6-axis low-noise mode | TDK DS-000347 table 3. Conditions in that table: VDD = VDDIO = 1.8 V, 25 °C | ESTIMATED at 3.3 V, because the cited point is 1.8 V |
| Barometer, BMP390 | 3.3 V rail | 3.2 µA typical at 1 Hz, ultra-low-power, pressure and temperature. Peak 660 µA typical during a pressure measurement | Bosch BST-BMP390-DS002, revision 1.7, table 1 and table 2 | The flight sample rate is not selected |
| Blackbox flash, W25Q128JV | 3.3 V rail | Read current 12 mA typical and 20 mA maximum at 104 MHz | Winbond W25Q128JV revision M, 24 December 2024, section 9.4 ICC3. Conditions: 3.0 V, 25 °C, checkerboard pattern | Active read, not a continuous average |
| Flight MCU, STM32H743VIT6 | 3.3 V rail |  | The run mode is not selected, so no IDD figure is entered | ASSUMED |

The blank rows are the loads that can approach the 3 A contract. The cited on-board figures are milliamps. Their sum is not a comparison with 3 A, and this table does not pass the contract. The accessory envelope's 2.81 A dip remains the separate ESTIMATED source figure in [LOCKED_RATINGS.md](LOCKED_RATINGS.md). It is not a row of this table.
