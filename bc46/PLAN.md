> **BC45** is a fork of BC42 (owner, 12 Dec 2026), taken from commit 9f0a7b4 at the 45 × 45 mm, 6-layer,

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.

> 1 oz outer / 2 oz inner design of stage 5. BC42 itself moved to another session on a 46 × 46 mm line; nothing
> here writes to bc42/. Names inside this folder were changed from BC42 to BC45 when it was copied.

# BC45: 2–4S all-in-one flight controller (plan, 11 Dec 2026)

BC45 is a separate sub-project. **All work happens inside `bc45/`.** Board C files, `hw/`, `loop/`,
`fw/` and `model/` are read-only references: anything reused is copied into `bc45/` first.

**Status:** stage 0 agreed (11 Dec 2026). Stage 1 is in `study/STAGE1.md`. **The owner approved the ESC re-rating on 11 Dec 2026:** SiZ340DT half-bridges, 12 A continuous per motor, 20 A bursts up to 3 s (superseded 12 Dec 2026 by stage 3, below). **Stage 2 (schematic) passes its gates (12 Dec 2026):** ERC 0 errors, net parity 0, pin map and Betaflight config gates PASS; see `study/STAGE2.md`. **Stage 3 (models) passes, 12 Dec 2026:** power tree, ngspice transients (2S–4S LiHV, 30 V spikes) and ESC worst case all pass; fixes: 47 Ω gate supply, 1 µF bootstrap. Owner decisions: Wi-Fi antenna dropped; ESC rated 10 A continuous / 15 A for 4 s (2S: 8.5 / 11 A). See `study/STAGE3.md`. **Stage 4 fit study (12 Dec 2026, `study/STAGE4_FIT.md`):** the stage 2 parts need 118 % of a 32 mm board (library courtyards). Owner chose to shrink hard first; after every stocked shrink the parts still needed 102 % (courtyards) / 117 % (JLC spacing table) of 32 mm, so the **owner chose one 40 × 40 mm board, 30.5 mm M3 mount** (12 Dec 2026). The shrinks stay.

## 1. Owner decisions (11 Dec 2026, chat)

| Decision | Choice |
|---|---|
| Class | 2–4S, 2.5–3 inch quads (toothpick / cinewhoop / 3-inch freestyle) |
| Integration | Full 5-in-1: flight controller + four 10 A ESCs (15 A bursts) + ELRS receiver + analog VTX + OSD |
| Video | Analog 5.8 GHz VTX on the board, parts chosen by JLC stock |
| Receiver | Serial ELRS on the board: ESP32-C3 + SX1281, its own ELRS firmware |

## 2. Requirements (draft; locked in `requirements.json` once you agree)

| Item | Target | Why |
|---|---|---|
| Input | 2–4S LiPo (6.0–16.8 V), survives 30 V braking spikes | 3-inch packs; spike margin as on Board C |
| ESC | 4 × 10 A continuous, 15 A bursts up to 4 s on 3–4S (2S: 8.5 A, 11 A bursts); re-rated 12 Dec 2026 on the stage 3 worst-case model, SiZ340DT half-bridges, AM32 `SEQURE_4IN1_F421` firmware, bidirectional DShot, NTC temperature limit | 3-inch motors average about 5–8 A; see `study/STAGE1.md` section 6 |
| Mount | 30.5 × 30.5 mm M3, board 40 × 40 mm (owner, 12 Dec 2026; was 25.5 mm / 32 mm, which the parts cannot fit: `study/STAGE4_FIT.md`) | Fits frames with a 30.5 mm stack; check the chosen 3-inch frame has room for 40 mm |
| MCU | STM32G473CEU6 | Pin map copied from Betaflight's flown `BETAFPVG473_V3` AIO target (the Board C lesson: copy a board that flies) |
| Gyro | BMI270 | $2.39, 23,666 in stock; ICM-42688-P is $24.75 |
| OSD | AT7456E on SPI2 | Same position as BETAFPVG473_V3's MAX7456 |
| VTX | RTC6705 + 5.8 GHz PA, driven by Betaflight's own RTC6705 driver (soft SPI, as `MLTYPHF4`), 25–200 mW, U.FL/MMCX antenna | No separate VTX processor to write firmware for |
| ELRS | ESP32-C3 + SX1281 on UART3 (CRSF), U.FL antenna | Same UART as BETAFPVG473_V3 |
| Power | 5 V 3 A buck (camera, VTX PA, ELRS); separate 3.3 V LDOs for FC and radios | ESP32-C3 Wi-Fi peaks would disturb the gyro supply if shared |
| Logging | 16 MB flash, SPI3 | Same as BETAFPVG473_V3 |
| Programming | SWD pads for the FC and for each of the 4 ESC MCUs; ESP32-C3 boot pad | **JLC does not flash firmware.** AM32 needs a one-time bootloader flash with an ST-Link (about $5), then updates through Betaflight |

## 3. Parts, checked against JLC stock on 11 Dec 2026

| Function | Part | LCSC | JLC stock | 1-pc price |
|---|---|---|---|---|
| MCU | STM32G473CEU6 | C1342773 | 936 | $9.77 |
| Gyro | BMI270 | C2836813 | 23,666 | $2.39 |
| OSD | AT7456E | C82351 | 15,172 | $3.73 |
| VTX modulator | RTC6705 | C913074 | **0, pre-order, about 11 days, minimum 9** | $0.99 |
| VTX PA | to select in stage 1 | – | – | – |
| ELRS MCU | ESP32-C3FH4 | C2858491 | 9,487 | $2.19 |
| ELRS radio | SX1281IMLTRT | C2151551 | 11,054 | $3.49 |
| ESC MCU × 4 | AT32F421K8U7 | C2965611 | 4,194 | $0.82 |
| Gate driver × 4 | JSM6288Q (FD6288Q compatible) | C19077370 | 62,188 | $0.48 |
| MOSFET × 12 (dual N, 30 V) | AON7934, or YJQ3622A (30 A) | C485677 | 114,948 | $0.23 |
| Barometer (optional) | BMP581 | C5362283 | 18,580 | $2.21 |
| Flash | W25Q128JVSIQ | C97521 | 72,726 | $2.15 |
| 5 V buck | LMR33630 (proven on Board C) or smaller | C544370 | in stock | $1.00 |

## 4. The loop (Board C's method, extended)

Every candidate is generated from `bc45/gen/bc45.py` and must pass every gate before promotion. **No
threshold is loosened to pass.**

**Board C gates, carried over:**
- ERC/DRC/parity
- courtyards
- JLC DFM
- power trace width
- outline and mount
- BOM orderable
- electrical replay
- pin map
- virtual boot
- model parity
- fab package reproducible

**New gates for BC45:**

| Gate | What it checks |
|---|---|
| `stock` | Every critical part is in stock for 10 boards, or on pre-order with its lead time recorded |
| `esc_current` | Motor-phase and battery copper carry 20 A within a stated temperature rise (IPC-2221, 2 oz outer) |
| `esc_thermal` | Per-FET conduction + switching loss at the rating (10 A continuous, 15 A for 4 s; 2S 8.5 / 11 A), maximum RDS(on), estimated junction temperature below 110 °C (`model/esc_worst.py`) |
| `rf_feed` | 2.4 GHz and 5.8 GHz feeds are 50 Ω per JLC's stack-up calculator, short, over unbroken ground, with via fences, and nothing else routed under them |
| `rf_isolation` | Minimum distances: VTX PA to gyro, ELRS radio to VTX, switching nodes to radios |
| `programming` | SWD reachable for the FC and all four ESC MCUs; ESP32-C3 boot and UART pads; flashing steps written down |
| `layout_review` | Board C's L19 measurements, scripted: no tracks on the ground plane, buck hot loop, ESC hot loops, pad positions |
| `firmware` | Betaflight builds for the BC45 target; AM32 target config chosen; ELRS target identified |

## 5. Stages and exit criteria

| Stage | Output | Exit criterion |
|---|---|---|
| 0. Plan | This file, `requirements.json`, folder and copied tools | You agree to section 2 |
| 1. Part study | Datasheet pin maps for G473 (48-pin), VTX PA choice, MOSFET loss model, ESC reference circuit (AM32 + FD6288 is a common, documented combination) | Every pin assigned; part choices justified with datasheet numbers |
| 2. Schematic | Generated netlist + ERC | ERC clean; pin-map gate vs the Betaflight target passes |
| 3. Power and ESC models | ngspice: 2–4S buck sweep, 5 V/3.3 V under radio bursts; ESC loss and temperature model | Models pass at worst case |
| 4. Placement | Floorplan: ESC power stage on one side, radios at opposite corners, gyro centred away from both | `rf_isolation` passes before routing starts |
| 5. Routing | Own router + Freerouting. 6 layers, 2 oz on every layer (owner, 12 Dec 2026, study/STAGE5.md) | DRC 0/0/0, all gates pass |
| 6. Firmware | Betaflight target (G473), virtual boot in Renode with BMI270 + AT7456E models | Boots, finds the gyro, OSD and flash |
| 7. Review | Layout-review measurements, renders, explainer | Nothing open except owner sign-off |
| 8. Fab package | Gerbers, BOM, CPL, ORDER_NOTES, bring-up checklist with a flashing guide | Reproduces byte-for-byte from a fresh clone |

## 6. What simulation cannot prove (honest list)

- **RF performance:** VTX output power, ELRS range, antenna match. They need a bench test with a
  receiver, or an RF power meter.
- **Real ESC behaviour:** MOSFET temperature under props, and motor desync.
- **Rules:** the legal VTX power and channel limits in India are your responsibility. The firmware
  default will be the lowest power.

So BC45 r1 is a **prototype**. Its bring-up proves the ESC on a bench supply with current limiting, then
radios, then flight.

## 7. Lessons from Board C applied from the first commit

1. **Copy a flown pin map.** BETAFPVG473_V3 for the MCU, MLTYPHF4 for the RTC6705 pins.
2. **Check stock and price on day one.** The gyro alone cost $22 more than needed on Board C.
3. **Keep the ground plane solid.** Restrict the router's layers in the DSN from the start (L19).
4. **Place power parts first,** each with a two-pin target and rotation by pad-net match (L19).
5. **Pad pitch ≥ courtyard + clearance** (1.6 mm for 1.0 mm pads) (L19).
6. **Use real DC-bias curves for ceramic capacitors** (L19).
7. **Give sensors and radios their own corners** before routing (L19).
8. **Size vias at 0.3 mm** to avoid JLC's small-drill surcharge.
9. **One heavy job at a time.** The machine has 8 GB of RAM.
10. **Never trust a pass you did not read.** Gates print their evidence (L9).

**Stage 4 status (12 Dec 2026): placement done.** All 418 parts are placed on the 40 × 40 mm board.
- The ESC cell and the VTX / ELRS RF paths are hand-placed; the ESC cell is tiled ×4.
- placement_local and rf_isolation PASS.
- KiCad DRC: no placement errors.
- Stage 2-3 gates re-run: PASS.
- Next: stage 5, routing (study/STAGE4.md).
