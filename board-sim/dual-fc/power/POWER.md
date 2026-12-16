# 1S screen and the off-board adapters

11 December 2026. The Gate A contract is still the starting split: the boost and the buck stay off the board. This page does not design either adapter. It records why the Rev C input cannot be called a 1S input.

The numbers are copied from the morning replay at `/Users/chintandedhia/100xDevs/flight-computer/integration/power/evidence/results.json`. The copy in this folder is `evidence/results.json`. This page does not add a run. The model is the existing behavioral 5 V-input circuit, not a battery and not a boost converter.

| Input | Core minimum | IMU minimum | Result |
| --- | ---: | ---: | --- |
| 4.90 V | 3.265 V | 3.251 V | pass |
| 4.35 V | 3.265 V | 3.251 V | pass, outside the 4.90–5.10 V contract |
| 3.30 V | 2.560 V | 2.546 V | fail |
| 3.00 V | 2.280 V | 2.266 V | fail |

The core window used by that replay is the locked 3.185 V to 3.415 V range. 3.30 V and 3.00 V are below it. A raw 1S pack is not connected to the Rev C 5 V pins on the strength of the 4.35 V line.

Motor pins stay the locked interface: four lines, 470 ohm when the lead is 150 pF or less, and the switch default-off. No new connector part number is assigned. The ESC stays off this PCB until the Gate A review puts it on.
