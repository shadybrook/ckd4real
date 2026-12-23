# Board C (QFC-C) bring-up checklist

**Tier T3** in `DESIGN_STANDARDS.md` §11. The owner works on the bench; Claude reviews the logs and photos you supply. **Props stay off until step 9.** Work through the steps in order and don't skip one that fails. The "If it fails" column says where to look first.

Record every measurement in `evidence/board-c/bringup/<date>.md`, with photos where a step says so.

**Equipment you need:**
- multimeter
- current-limited bench supply, 0–30 V, current limit adjustable down to 50 mA
- USB-C cable
- 8-pin JST-SH ESC harness and an ESC
- 4 motors with props removed
- ELRS receiver
- DJI, Walksnail or HDZero VTX
- GPS module

Optional:
- 2 A electronic load
- thermocouple or IR thermometer
- oscilloscope

## Before ordering (in JLC's web viewer)

1. **Gerbers.** Upload `hw/board-c/fab/QFC-C_gerbers.zip` to JLC's viewer. Check for 4 copper layers, a 36.0 × 36.0 mm outline, and 4 non-plated 3.2 mm holes at the 30.5 mm square.
2. **Assembly files.** Upload `bom_jlc.csv` and `cpl_jlc.csv`, then **check the rotation of every part in the placement preview.** Footprint types whose zero rotation often differs at JLC (from `ORDER_NOTES.json`):
   - LQFP-64 (U1): pin-1 dot
   - LGA-14 (U2): pin-1 mark
   - LGA-10 (U7, BMP581): pin-1 dot top-left
   - SOIC-8 (U3)
   - PowerPAD SO-8 (U4)
   - SOT-23-5 (U5)
   - SOT-23 (D4, D5, Q1)
   - SOT-23-6 (U6)
   - SOD-123 (D2, D3): cathode bar
   - SMB (D1): cathode toward VBAT
   - LED (D6)
   - crystal (Y1)
   - JST-SH (J2, J3)
   - USB-C (J1)
   - inductor (L1)

   Any part marked (B) sits on the bottom side.
3. **Order options:** Standard PCBA, both sides, ENIG, 1.6 mm, 1 oz outer copper, JLC's default 4-layer stack.

## Bench steps

| # | Step | Pass if | If it fails |
|---|---|---|---|
| 1 | **Look and photograph** both sides under magnification | No solder bridges on U1 (0.5 mm pitch), U4's pad soldered, D1/D2/D3 cathode bands as on `assembly_top.pdf` / `assembly_bottom.pdf`, J1 shell legs soldered | Bridges: flux and wick. Wrong diode orientation: stop and send a photo. |
| 2 | **Measure resistance, unpowered** (meter on Ω, black probe to GND pad P2) | VBAT > 10 kΩ after the caps charge (the divider is 11 kΩ). V5 > 1 kΩ. VDD > 1 kΩ. VBUS > 10 kΩ. No rail under 100 Ω | Under 100 Ω means a short. Check D1 orientation, the C15/C16 1206 parts, and U4's pad. |
| 2b | **ESC harness pinout**: meter the cable against J2 pin 1 → 8 = GND, VBAT, CUR, TLM, M1, M2, M3, M4 | Matches | **Don't plug in an ESC whose cable differs.** Re-pin the cable; the board can't be changed. |
| 3 | **USB only** (no battery): plug in USB-C | VDD (pad P23) = 3.20–3.40 V. V5 (pad P16) < 0.3 V, which proves USB never back-feeds the 5 V rail or the ESC. LED D6 lights only after the firmware runs. | VDD 0 V: check D3, then U5. V5 ≈ 4.5 V: D2 is reversed. |
| 4 | **Flash firmware.** Short P22 to P23 (BOOT0 high) while plugging in USB. Flash with `fw/QUADFC_F722` and Betaflight Configurator's DFU, then reconnect and run CLI `status` | DFU device appears. `status` lists `GYRO=ICM42688P` (or ICM42605 if that part was fitted) and `BARO=BMP581`, no `I2C errors`, and the flash at 16 MB (`flash_info`) | No DFU: check BOOT0, the crystal (Y1 on the bottom) and the USB data lines (U6). No gyro: SPI1 (U2 orientation). No baro: U7 orientation (pin-1 dot top-left), its pads, R21; with U7 off, check the breakout's wiring to P7/P8/P11/P12. No flash: U3. *The virtual boot proved the gyro path; flash ID is checked first here (evidence/board-c/virtual-boot/LIMITS.md).* |
| 5 | **Battery power from a bench supply**, current limit 200 mA, into P1 (+) and P2 (−). Unplug USB. Step through 6.0 V, then 16.8 V, then 25.2 V | Idle current < 120 mA at 6 V and < 50 mA at 25 V. V5 = 4.90–5.10 V at each step. VDD 3.20–3.40 V | Current at the limit: power off and check D1 orientation and U4. V5 high: check R4/R5 (100k / 24.9k). |
| 5b | **5 V load**: raise the limit to 1.5 A and load V5 (pads P3/P4) with 2.0 A for 10 minutes at 6.0 V and at 25.2 V | V5 ≥ 4.75 V under load. U4 and L1 under 85 °C (board in still air) | Sags or runs hot: send a photo and the reading. TI's Eq. 6 needs 47.8 µF effective at the worst case; five 22 µF give 54.7 µF on Samsung's DC-bias curve (LESSONS L19). The model's minimum is 4.795 V. This step confirms both on real parts. |
| 5c | **Barometer** (USB, Sensors tab) | Altitude reading is steady to about ±0.3 m on the bench and rises about 1 m when you lift the board 1 m. Cover U7 with open-cell foam before flight: prop wash and sunlight on the sensor read as altitude noise | Noisy: check the foam and that nothing touches the sensor lid. Flat zero: baro not detected, back to step 4. |
| 6 | **Calibrate** | Gyro alignment: the arrow on the bottom silkscreen points forward, toward the VTX connector J3. Mount the board that way, then tilt the nose down in Configurator. The 3D model must move the same way, or set `align_board_*` / `gyro_1_align` and record the value here. VBAT: the meter reading and OSD agree within 0.05 V (`vbat_scale` 110 nominal). Current scale: leave the ESC's value | Wrong axis: change only the firmware alignment; the board is fine. |
| 7 | **Motors, props OFF**, ESC on battery. Enable bidirectional DShot600. Motor tab: spin each motor at 5 % | Each motor spins in the right position (Betaflight motor order) and reports RPM. No DShot errors (`dshot_telemetry_info` error rate < 1 %) | Wrong order: remap with `resource MOTOR`. No RPM: ESC firmware (BLHeli_32/AM32/Bluejay) and the TLM wire. Errors: send a scope trace of M1 (470 Ω series, 150 pF lead limit). |
| 8 | **Peripherals** (the spare UART pads P13–P15 sit 1 mm from the barometer U7: fine iron tip, quick joints, no hot air there): ELRS on P3–P6 (UART2, CRSF), the VTX on J3 (UART1, MSP DisplayPort), GPS on P7–P12 (UART3) | Sticks move in the Receiver tab. OSD shows in goggles. GPS gets a fix with ≥ 6 satellites outdoors | Swap TX/RX at the pad, then check Ports-tab settings. |
| 9 | **First flight** (T4): failsafe test first (receiver off → disarm and drop or land), then a tethered or low hover | Failsafe triggers within 1 s. Hover is stable. Blackbox records to flash | Stop and send the blackbox log. |

## What simulations already covered, and what only the bench can show

| Item | Simulation evidence | Bench step |
|---|---|---|
| Pins and buses match the firmware | `loop/check_pinmap.py`: 42 checks, mutation-tested | 4, 7, 8 |
| Firmware boots, gyro and barometer detected | Renode `sim/board-c/boot.py` (`evidence/board-c/virtual-boot/result.json`) | 4 |
| Flash identified | Tool-limited in Renode (LIMITS.md) | 4 |
| 2–6S power, 35 V spike | `model/bec_6s.py` (ESTIMATED) | 5, 5b |
| DShot timing and bidirectional RPM | none (not simulable here) | 7 |
| Flight control loop | SITL scenarios (`evidence/board-c/sitl/`) | 9 |
| USB signal quality, thermals | none | 3, 5b |
