# Fabrication gates

10 December 2026. This map lives in `board-sim` so Codex can read it without a change to the Rev C review or to `evidence/phase2/prototype/FAB_CHECKLIST.md`. A virtual boot does not close any row below. No order is placed from this page.

## Still required before an order

| Gate | State | What would close it |
| --- | --- | --- |
| Fabrication files | Empty. Copper, mask, silk, paste, drills, outline, pick-and-place, stack-up, assembly drawing, and hashes are absent from the phase-2 checklist. | One export from a single clean checkout, each file hashed. |
| Bill of materials | Unreleased. STM32H743VIT6, ICM-42688-P, BMP390, W25Q128JVSIQ, AP7361C-33FGE-7, TPS630701, TPS2553DBVR, LM66100, ADG7421F, and TMUX1511 are candidates marked not released. | Manufacturer, orderable part number, checked footprint, quantity, source, date, and a second source for the critical parts. |
| Frame fit | Unmeasured. The AkingFPV 4-inch page says 180 mm wheelbase. Body inner width, plate gap, bottom-plate thickness, prop clearance, and arm-bolt positions are blank. The Rev C candidate is about 46 mm with 30.5 mm M3 holes. The signed outline in this checkout is 47.200 × 46.000 mm. | Caliper measurements of the frame in hand, written into the blank cells. |
| Accessory power | Open. The correction candidate still reached 5.133 V on the simultaneous load step against a 5.10 V ceiling. A later sensitivity study only passes that screen with extra assumed capacitance. TI's PSpice trial of an adjustable TPS63070 stopped at 0.365 ms and is not a pass. | A vendor or bench trace of the fixed TPS630701, plus the chosen BEC, showing the receiver and GNSS rails inside their window. |
| USB | Open. The slow host-to-device corner is still 24.32 ns against a 20 ns screen. Device-to-host modeled edges passed under assumed slew and load. Orientations A and B are the same circuit in that model. | Stack-up from the fabricator, then eye and enumeration in both plug orientations. |
| Sensing | Not a copper order by itself. The locked 100 kΩ bleeders stay until an unpowered ADC measurement with the ESC powered. The 3.0 kΩ candidate changes the divider scale. | That bench measurement, then one scale change in firmware if the pin voltage requires it. |
| Motors on the real board | Not started. DShot in Renode still has no timer DMA request, so this folder has no motor trace. The 470 Ω series resistors assume an ESC lead of 150 pF or less. | A bit-exact virtual trace, then propellers-off pulse checks on a built board. |
| Propellers-off bring-up | Not available. It starts only after a physical board: unpowered continuity, current-limited 5 V, SWD, USB, sensor reads, then motor direction with propellers removed. | Those measurements, each with an instrument and a stop condition. |

## What this folder can and cannot say

The ELF and the Renode load test the H743 image and the virtual platform. They do not measure the bay, the regulator, the USB pair, or a fabricated board. Clearing the boot log does not move any row above to passed.
