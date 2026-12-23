# BC46 reference layouts (14 Dec 2026)

Boards from our research (docs/BOARD_C_AIO_COST_STUDY.md, research/*.md) and one open-source ESC whose KiCad files
are public. Use: what to copy into BC46's floorplan and rules. No placement change comes from this note; the owner
decides.

## 1. The boards

| Board | Class | Integrated | Size, mount | Source |
|---|---|---|---|---|
| HDZero Gamma 45A AIO | 3-6S, 2.5-4" | G473 FC + ICM42688, 4 x 45 A AM32 (AT32F421), ESP32 + SX1280 ELRS. No analog VTX or OSD | 33 x 33 mm, 25.5 mm M2, 8.4 g | retail spec sheets |
| BETAFPV G473 AIOs (Air G4, Matrix) | 1S whoop | G473 FC, 4 x 5-12 A ESC, ELRS, VTX (analog or P1 HD) | Matrix P1 HD 30.5 x 30.5, 25.5 mount | BETAFPV pages; our FC pin map source (reference/BETAFPVG473_V3_config.h) |
| HGLRC Specter F411 2-4S 12A | 2-4S, 2-3" | F411 FC, 4 x 12 A BLHeli_S, ELRS | 32 x 32 mm, 25.5 mm M2, 5.6 g | retail listings |
| Flywoo GOKU F405 HD 12A | 1-2S | F405 FC, 4 x 12 A, ELRS | 30 x 30 mm, 25.5 mm M2, 4.9 g | retail listings |
| **OpenESC-30x30** (incutec / OpenDrone) | 2-8S | 4 x 60 A AM32 ESC only (no FC), board-level current sense | 41.6 x 42.5 mm, 30.5 mm mount | open KiCad project, CERN-OHL-S-2.0 |
| BC42-HD (Codex, bc42/) | 2-4S | as BC42 plus a digital VTX port | 46 x 46 mm, 30.5 mm M3 | read only; 227 opens, clean (commit d7e0043) |
| **BC46** (this board) | 2-4S, 4" | G473 FC, 4 x 10 A AM32, ELRS, analog VTX + OSD, baro, 16 MB flash, buck + 4 LDOs | 46 x 46 mm, 30.5 mm M3 | bc46/ |

**The commercial AIOs fit similar stacks into 30-33 mm because they leave things out.**
- None has an analog VTX and an OSD chip together with 2-4S ESCs.
- Gamma drops video entirely.
- They use 25.5 mm M2 mounting, so the holes take less room.

BC46 carries the most functions of any board here, which is why it needs 46 mm.

## 2. OpenESC-30x30: the one layout we can read in full

From its README and AGENTS.md, and the published top and bottom renders:

- **Stack-up and rules:**
  - 6 layers, 1.6 mm, 2 oz outer and 1 oz inner;
  - 0.09 mm track and clearance (0.16 mm on the 2 oz outer layers);
  - **0.35 / 0.20 mm vias**.
- **Per channel:** AT32F421**G8U7** (QFN-28, 4 x 4 mm, 0.4 mm pitch) + NSG2065Q driver (QFN-24) + six 5 x 6 mm
  DFN FETs. The channel is drawn once in the schematic and instantiated four times.
- **Floorplan:**
  - **Power on the perimeter:** the FETs ring the board edge on both sides, each channel's six in its corner
    quadrant. The motor phases leave as castellated pads along the two side edges. The battery pads are on one
    edge, with the shunts beside them.
  - **Controllers in the centre:** the four MCU and driver pairs sit in a 2 x 2 grid on the bottom, each next to
    its quadrant. The FC connector is at the top edge, centred.
  - **Ceramic bulk in the middle:** 52 1206 caps on the top, in two columns either side of a central GND / VBAT
    strip of vias.
- **Current sense:** board level only (one INA186 across 0.1 mOhm). There is no per-motor sense.
- **Power tree:** buck to 10 V for the drivers, and an LDO from 10 V to 3V3 for the MCUs.

## 3. What this means for BC46

| Idea | BC46 today | Gain | Cost / risk | Call |
|---|---|---|---|---|
| **0.35 / 0.20 mm signal vias, 0.09 mm inner rules** | 0.45 / 0.25 vias; 0.10 mm outer, 0.15 mm inner | Biggest routing lever: each via takes 40 % less area, and inner channels get wider. QFN escapes fit 0.5 mm pitch with room | Needs JLC 6-layer capability and price confirmed (0.20 drill, 0.075 mm annular ring); hole-to-copper rules recomputed | **Owner decision**: fab rule |
| AT32F421**G8U7** (QFN-28 4 x 4) for the ESC MCUs | AT32F421K8U7 (QFN-32 5 x 5), pinout from AM32 SEQURE_4IN1_F421 | About 9 mm² less per MCU plus a smaller escape ring | Schematic and AM32 target change (OpenESC runs AM32 on the G8U7 with the PB4 bootloader; our pin map must be redone); 0.4 mm pitch escape needs the smaller vias | Later, only with the via change |
| Power on the perimeter, controllers in a central 2 x 2 grid (quadrants) | Two ESC columns down the side edges; ESC MCUs in strips near the rear and front | Short gate loops; MCU signal escapes in open centre copper | Full stage 4 re-placement; the FC also needs the centre, so the grid must share it with the G473 and gyro | Decide after the 46 mm routing result |
| Board-level current sense only | Already board level (INA186 + shunt); per-ESC CUR pins tied to 10k | none | none | Done |
| Bulk ceramic bank in the middle of the power path | 10 uF 50 V per cell plus the electrolytic on the battery leads | Lower ripple at the FETs | Area | Keep ours: 10 A rating |

**License note.** OpenESC is CERN-OHL-S-2.0, a strongly reciprocal licence. Reading it for ideas is fine.
Copying its layout or footprints into BC46 would make BC46 a derivative, which must then be published under the
same licence if it is distributed. We copy nothing from it.

## Sources
- [OpenESC-30x30 repository](https://github.com/OpenDrone-hw/OpenESC-30x30) (README, AGENTS.md, images/front.png, images/back.png)
- [HDZero Gamma 45A AIO](https://www.getfpv.com/drone-brands/hdzero/hdzero-gamma-aio-g473-fc-45a-am32-esc-elrs-rx.html)
- [HGLRC Specter F411 12A 2-4S AIO](https://www.getfpv.com/electronics/flight-controllers/hglrc-specter-aio-f411-fc-12a-2-4s-blheli-s-esc-elrs-rx.html)
- [Flywoo GOKU F405 HD 12A AIO](https://www.getfpv.com/electronics/flight-controllers/aio-all-in-one-fc/flywoo-goku-hd-f4-v2-aio-f405-fc-12a-1-2s-4-in-1-esc-w-built-in-elrs-icm42688-25x25.html)
- [BETAFPV Matrix 1S P1 HD](https://betafpv.com/products/matrix-1s-brushless-flight-controller-aio-p1-hd-vtx)
