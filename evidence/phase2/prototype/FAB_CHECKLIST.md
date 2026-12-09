# Rev B prototype checklist

Status: not a release. The KiCad board is not in this checkout, so this file has no Gerbers, no drill hashes, and no released bill of materials. The rows below are the package a later clean export has to fill. No order is placed from this file.

## Candidate parts

These are candidates from the Rev B design and the diagnostic review. Each released row still needs a manufacturer, an exact orderable part number, a checked footprint, a quantity, a purchase source and date, and a second source for the critical parts.

| Function | Candidate | Footprint to confirm | Released |
| --- | --- | --- | --- |
| Flight MCU | STM32H743VIT6 | LQFP-100 | no |
| IMU | ICM-42688-P | LGA-14 | no |
| Barometer | BMP390 | LGA-10 | no |
| Blackbox flash | W25Q128JVSIQ | SOIC-8, or WSON only if the motor corridor needs it | no |
| Core regulator | AP7361C-33FGE-7 | U-DFN3030-8 with the via field below | no |
| Accessory converter | TPS630701 | RNM0015A | no |
| Port and charge switches | TPS2553DBVR | SOT-23-6 | no |
| Reservoir ideal diode | LM66100 | SC-70 | no |
| Sense switch | ADG7421F | CP-10-16 | no |
| Motor isolation | TMUX1511 | RWB | no |

The SOT-223 AP7361C land is not a candidate. On the datasheet reference board it reaches about 130 °C at 70 °C ambient.

## Layout notes that travel with the board

- Under the U-DFN exposed pad, place a via field into the ground plane. The 70 °C/W figure is the 2 × 2 inch datasheet board, not this 46 mm board. The flight-board junction temperature stays unqualified until that copper is in the design and the dissipation from [the accessory envelope](../sim-review/accessory/results.csv) is applied to it.
- Fit 470 Ω in series with each motor line, in place of the 33 Ω parts, when the ESC lead is the short 100 pF case. A stiff-pin short then stays at 6.95 mA, inside the 8 mA ordinary GPIO current, and a 1.25 µs pulse stays inside ±10%. A 470 pF or 1 nF lead misses that pulse window and needs its own sweep before those resistors are fitted. [Series sweep](../sim-review/motor-series/README.md).
- Pack voltage and the ESC current lead stay off TP10 and TP11 until the sense candidate has zero opens and zero parity discrepancies.

## Fabrication files still empty

A later export from one clean checkout fills every line. None of these files exist in this checkout.

| File | Required content | Present |
| --- | --- | --- |
| Copper, mask, silk, and paste | Every intended layer, both sides | no |
| Drills | Plated and non-plated files separated | no |
| Board outline | 46.00 × 46.00 mm maximum, 30.50 mm mounting | no |
| Pick and place | One row per fitted part, polarity checked | no |
| Stack-up | The chosen fab's stack-up, including the USB reference | no |
| Assembly drawing | Orientation, pin 1, and the reservoir polarity | no |
| Hashes | Trace from the release commit to each file | no |

## Propellers-off bring-up

Do this on a built board only after the package above is filled and you decide to order. Each line needs an instrument, a stimulus, an expected reading, and a stop condition before it is a procedure.

1. Unpowered continuity: no short from the 5 V input to ground, and no pack voltage on the ADC pads.
2. Current-limited 5 V at the input. Measure the input, the reservoir, the 3.3 V rail, and the IMU rail before connecting a receiver or GNSS module.
3. SWD attach, then USB enumerate. Confirm the recovery path with the propellers off.
4. Read the IMU and the barometer. Record the axis map.
5. Four motor directions and the failsafe, propellers removed. A motor command during reset or during a fault is a stop.
6. Later, and still not a fabrication step: EMI, vibration with the grommets fitted, receiver-loss recovery, thermal behavior in prop wash, and a measured motor step.

No order is placed from this file.
