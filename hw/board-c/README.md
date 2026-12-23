# Board C: 4" flight controller, 2–6S, STM32F722 (generated)

Everything here is generated from `hw/gen/board_c.py` by `hw/gen/build.py`. Don't edit the KiCad files by hand: change the netlist or the generator and regenerate, so every fix lives in the source.

```
python3 hw/gen/build.py --board c --out loop/out/board-c/gNN   # schematic + ERC, placement, fan-out, Freerouting, merge, silkscreen
# --router own : route_grid.py instead (experimental; see loop/LESSONS.md L18). Promoted board: g11f (Freerouting).
python3 loop/run_checks.py --board c --cand loop/out/board-c/gNN
```

When a candidate passes, copy it here. Routing isn't deterministic (LESSONS L15), so this folder holds the copper that passed.

- 36 × 36 mm, 4 layers. Layers: F.Cu signal + GND pour, In1 GND plane, In2 signal + VDD pour, B.Cu signal + GND pour.
- 30.5 mm M3 mount.
- 89 footprints, 21 of them on the bottom side. Two-sided assembly means JLC Standard PCBA, not Economic.
- Battery comes in on ESC connector pin 2 or the P1/P2 pads. The input stage is an SMBJ28A TVS, then 2 × 10 µF 50 V, then the LMR33630B buck to 5 V / 2 A. 5 V feeds an AP2112K 3.3 V LDO through a Schottky diode. USB powers only the LDO, through its own Schottky, and never back-feeds VBAT.
- Pin map: `fw/QUADFC_F722/PINMAP.md`. BOM: `hw/board-c/bom/parts.csv`, with JLC part numbers and stock checked on 11 Dec 2026.
- **Barometer: Bosch BMP581 (U7) on I²C1 at 0x47, in its own corner at the top-left** (23 mm from the buck regulator). JLC stock 18,609 (C5362283, checked 11 Dec 2026); BMP390, BMP280, SPL06 and DPS310 had none. Footprint from the Bosch land pattern, with no copper pour, vias or solder mask under the sensor. It is an LGA, so it needs reflow (JLC, an Indian assembler, or home hot air or a hotplate), not an iron. Iron-only fallback: leave U7 off and wire a BMP280, BMP388/390 or DPS310 breakout to the GNSS pads P7 (5 V), P8 (GND), P11 (SCL), P12 (SDA). Use a breakout with its own 3.3 V regulator. The firmware auto-detects any of them.
- **ESC connector pinout:** GND, VBAT, CUR, TLM, M1–M4. Check it against the ESC harness before first power.
- **JST-SH current:** the connector is rated 1 A per pin. On 2S, with a high 5 V load plus the VTX, feed the battery through P1/P2 instead.
- **Silkscreen.** Every solder pad is labelled from the FC's side (T2 = FC UART2 TX): 11 labels on top and 11 on the back behind their pads where the top is crowded. The forward arrow (toward J3, the VTX connector) and "QFC-C r1 2-6S" are on the back. `fab/pads_top.svg` and `fab/pads_bottom.svg` (bottom as seen from below) are the wiring reference.
- **Gyro alignment.** `GYRO_1_ALIGN` is `CW0_DEG` by default, not yet derived from TDK's axis drawing (TDK's site refused the download on 11 Dec 2026). It is firmware only; BRINGUP step 6 sets it against the arrow.

