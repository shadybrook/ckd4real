# fc40: the flight-controller board at 40 x 40 mm (23 Dec 2026)

Same netlist and parts as `gens/fc9`, same 30.5 mm M3 holes.

## Idea
fc9's holes sit 7.75 mm from its edges and at 40 mm they sit 4.75 mm in. Aligned on the holes, the 40 mm outline is fc9's
board minus a 3 mm rim, and almost every part is already inside it. So nothing is re-floorplanned: the whole board is
shifted -3, -3 mm, the rim parts move in, and the board is routed again from nothing.

`tools/shrink_fc.py <board> <old netlist> <spec.json> <out>` does the shift, outline, zones, group moves and fixed copper;
`gens/fc40/go.sh <spec> <tag>` = place, USB, power at 0.5 mm (`gens/fc40/wide.py`), then `tools/nego.py`.

## What moved (40 mm frame, spec `gens/fc40/b.json`)
- J1 USB-C with the edge; its shell front was 0.54 mm inside the edge on fc9, now flush (0.04 mm in).
- SX1281 group (U17, Y5, L5-L7, C83-C87, C90-C94, J3) 1.0 mm down as a block, with its RF copper; C88 / C89 beside Y5.
- Baro group (U12, C34, R21, R22, R23) from between USB-C and MCU to the right side, next to the I2C pads.
- J4 turned 180 degrees: mouth really faces the left edge (fc9 faces inward). R2, R3, R10-R13 now behind its pins.
- U9, D3, R17, R18, C12 nudged round the USB-C pads; FL1 0.14 and J2 0.44 mm up; edge pads P* to the new edges.
- Not touched relative to the holes: MCU, HSE crystal and its hand-designed copper, gyro, ESP32, OSD, VTX synthesiser and PA,
  attenuator, buck, LDOs, flash.

## Log
| Run | Change | Opens (KiCad) | DRC |
|---|---|---|---|
| p0 | first placement | 251 (unrouted) | 0 |
| r_a | first route, 2 rounds x 60 s; LDO_IN on B.Cu across the lane above the MCU | 15 | 0 |
| r_b | USB-C at the true edge, LDO_IN kept out of that lane | 9 | 0 |
| r_b2 | five more rounds on r_b | 3 | 0 |
| r_c = ng_zero | LED D4 + R15 out of the MCU-gyro gap, C82 to its LED D5, fixed exit for U8 pin 35 (3V3) | **0** | 0 |
| r_d | ground guard beside VTX_PAOUT (rf_feed coplanar 22 % -> 30 %, floor 28 %) | **0** | 0 |

**r_c and r_d are not the result, although every gate passes on r_d.** The router had taken the ESP32 crystal node ESP_XP2 from
4.5 mm to 23.6 mm and OSD_XO from 4.8 to 8.5 mm, and no gate measures crystal trace length. From spec `e.json` on, the crystal,
loop-filter and switch-node copper of fc9 is kept and locked before routing ("keep").
