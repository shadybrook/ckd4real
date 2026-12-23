# BC45 stage 4: placement (12 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


The board is 40 × 40 mm with a 30.5 mm M3 mount (owner decision; see `STAGE4_FIT.md` for why 32 mm failed).
It has 4 layers for now. PLAN.md allows 6 if 4-layer routing fails twice.

## Floorplan (top view, front edge y = 0)

| Area | Top | Bottom |
|---|---|---|
| Four corners | M3 holes | M3 holes |
| Left and right edges | Motor pads, 3 per ESC, directly over that ESC's transistors | ESC power stage: 3 × SiZ340DT in a column along the edge, FD6288 gate driver beside it |
| Front edge | USB-C (centre) | Front ESC processors moved inward: the USB-C shell tabs block the bottom |
| Rear edge | Battery pads, shunt, current sense; 5 V buck rear-right | Rear ESC processors |
| Front-right | ELRS: SX1281, ESP32-C3, TCXO, U.FL | ESC 2 |
| Rear-left | VTX: RTC6705, SE5004L, filter, U.FL | ESC 3 |
| Centre | Gyro (BMI270) at (20, 21.5); flight-controller MCU in front of it; OSD rear-right of centre | TVS, 3V3_ESC regulator |

ESC n drives Betaflight motor n: 1 rear-right, 2 front-right, 3 rear-left, 4 front-left.

## How parts are placed (`gen/bc45.py` `PLACE`, `NEAR`; `gen/pcb_build.py`)

- **Hinted parts:** 54 parts (ICs, transistors, connectors, pads) have a hint (x, y, rotation, side). The
  four ESC cells are generated from one pattern. A floorplan check stops the build if a hinted reference
  no longer holds the part it was written for.
- **Anchored parts:** every other part is pulled toward the pad of the IC it serves. That is its non-GND
  net with the fewest pins, on the IC written most recently before it in the netlist, so each decoupling
  capacitor lands at its own IC.
- **Placer changes this stage:**
  - side hints;
  - anchor side tried first, then the other side directly under or over it;
  - largest parts first;
  - a last whole-board pass;
  - every part's distance from its anchor written to `cad/placement_report.json`.

## rf_isolation gate (`loop/check_rf_isolation.py`)

These minimums were set before the first placement was seen. They are engineering estimates (ASSUME), not
datasheet numbers; bench tests decide in the end. Distances are centre to centre in the board plane, both
sides counted.

| Pair | Minimum | Why |
|---|---|---|
| SE5004L PA – BMI270 | 12 mm | 5.8 GHz PA (up to 26 dBm) next to the MEMS front end |
| SX1281 – BMI270 | 10 mm | 2.4 GHz radio |
| ESP32-C3 – BMI270 | 8 mm | digital noise |
| SE5004L – SX1281 | 20 mm | VTX desensing the ELRS receiver |
| RTC6705 – SX1281 | 15 mm | VTX synthesiser |
| U.FL VTX – U.FL ELRS | 20 mm | antenna feeds at opposite corners |
| Buck (LMR33630, 3.3 µH) – radios and gyro | 8 mm | 2 MHz switch node |
| SiZ340DT – BMI270 | 8 mm | ESC switching under the gyro |
| SiZ340DT – SX1281 / RTC6705 | 6 mm | ESC switching under a radio |

## Results so far (12 Dec 2026, placement not yet passing)

| Run | Placed | rf_isolation | placement_local fails (of 164) |
|---|---|---|---|
| Largest parts first | 418 | 1 fail (RTC6705 4.2 mm from an ESC transistor; moved inward) | 107 |
| All tiers first | 270–322, stopped | - | - |
| Anchors, then RF / crystal / gate drive first | 418 | PASS | 77 |
| + those parts keep their IC's side out to 10 mm | 418 | PASS | **67** (42 decoupling, 17 gate drive, 8 RF) |

Courtyards fill 69% of the top and 50% of the bottom. Failed runs ran out of gaps large enough for an 0402, not
out of area. The one-part-at-a-time greedy placer is at its limit here.

**Next:** a cluster placer. Pack each IC with its own passives (decoupling, crystal, RF path, gate drive) into one
block on that IC's side, then place the blocks. placement_local should then pass by construction.

Fixed during placement (KiCad DRC):
- The buck's through-hole pad shorted an ESC MCU on the bottom. Through-hole parts now reserve both sides.
- Motor and battery pads now sit 0.35 mm from the edge (rule 0.3).
- SE5004L thermal vias are now 0.3 mm (KiCad's stock footprint uses 0.2 mm).
- The TPS7A20 centre pad was dropped, as TI allows; its pads broke the 0.15 mm clearance.

## Cluster placer (built 12 Dec 2026, owner go-ahead)

`gen/pcb_build.py` changes:
1. **Cluster regions.** Each anchor IC claims free 0.5 mm cells nearest to it, on either side, until it holds
   1.8 × its parts' courtyard area. Its parts look inside that region first.
2. **Eviction pass, up to 4 rounds.** It starts from exactly the parts gate placement_local fails; the gate code
   is split into a per-part check (`loop/check_placement_local.py` `Ctx.check`, same result as before: 67).
   A part moves only to a spot where the gate passes for it, and may evict only parts with no placement rule
   (pull-ups, dividers); those are re-placed elsewhere. An eviction that leaves an evicted part nowhere to go is
   undone.

| Run | placement_local fails (of 164) | rf_isolation |
|---|---|---|
| Before the cluster placer | 67 | PASS |
| Regions, first version | 83 | PASS |
| Regions with quotas | 74 | PASS |
| + eviction, gate-checked | **64** (33 decoupling, 20 gate drive, 8 RF, 3 crystal) | PASS |

**Finding.** For 56 parts no spot within 8 mm of the IC passes the gate, even after evicting every unruled part:
the space is held by the ICs and by other ruled parts. Clearest case: every gate resistor in all four ESCs
fails. Each ESC's gate-drive parts (6 gate R, 3 bootstrap D and C, driver supply) must fit a ~2.6 × 12 mm strip
between the FD6288 and its three SiZ340DT, and a part-by-part placer cannot pack that strip.

**Next:** hand-place one ESC cell's gate drive as a fixed pattern around the driver (as the FETs already are),
moving the driver inward if the pattern needs it, and tile it to all four ESCs. Then do the same for the VTX and
ELRS RF chains. That should clear about 30 gate-drive and ESC decoupling failures plus the 11 RF and crystal
ones; the remaining decoupling failures then get space near the MCUs.

## Hand-placed ESC cell (12 Dec 2026, owner go-ahead)

`gen/bc45.py` `ESC_PATTERN`: one ESC cell's 21 parts placed by hand around its FD6288 on the bottom side:
- FETs in a column at the board edge, motor pads above them on the top.
- Bootstrap capacitors at x 32.05, beside the VB / PH pins.
- High-side gate resistors at x 33.2, level with each gate pad.
- Low-side gate resistors in a row in front of the LO pins.
- Bootstrap diodes behind and in front of the driver.
- VDRV decoupling (1 µF, 10 µF) left of the VDRV pin.

The pattern is moved rigidly to the other cells; a mirror would swap pinouts on the same side.

| ESC | Transform of ESC 1 | Note |
|---|---|---|
| 2 | moved 12.2 mm to the front | phase rows reversed; phase order on a BLDC is only a label |
| 4 | turned 180° about the board centre | |
| 3 | ESC 2 turned 180° | |

The pattern keeps clear of D1 and U4 (centre spine) and of U2's thermal vias in every cell. `_esc_role_ref` finds
each role's part by its nets and stops the build if a role matches anything but exactly one part.

Moves this needed:
- Front ESC MCUs to (28.5, 4.5) and (11.5, 4.5), between the corner hole and the USB-C shell.
- Rear ESC MCUs to (22.4, 35.4) and (15.9, 35.4).
- VTX PA U15 to (11.0, 33.2) and its U.FL J2 to the rear edge: U15's thermal vias sat on ESC 3's gate-drive
  strip.

Placer fixes found on the way:
- A through-hole part now blocks the other side only around its plated pads, plus 0.35 mm (full courtyard
  before). Holes still block both sides fully.
- Fan-out vias keep 0.35 mm web from any plated hole (DRC hole_to_hole).

| | placement_local fails (of 164) | rf_isolation | KiCad DRC (placement errors) |
|---|---|---|---|
| Before the ESC pattern | 64 | PASS | — |
| **With the ESC pattern** | **11**: 0 gate drive, 0 ESC decoupling | **PASS** | **0** |

The remaining DRC items are unrouted fan-out vias, KiCad library notes and 3 text notes.

**Left (11):**
- RF paths (7): VTX J2 6.8 mm from FL1; VTX PA feed C58; attenuator R40; ELRS match C92 / C93; ESP32 LNA
  termination R48 / C81.
- MCU crystal load capacitor C29: on the bottom, crystal on top.
- Decoupling (3): C12 and C13 at regulator U3, and C83 at SX1281 VR_PA (4.1 mm, rule 4).

**Next:** hand-place the VTX and ELRS RF chains as fixed patterns, the same way.

## Hand-placed RF paths (12 Dec 2026, owner go-ahead): placement gates PASS

`gen/bc45.py` `RF_PATTERN` / `RF_PATTERN_B` (top side unless noted). Each role is found by value plus exact net
set; the build stops on anything but one match. Two shared-rail cases are documented in the code: U3's own caps,
and the pair of identical 3V3_RF bulk caps.

**VTX.** RTC6705 U14 turned 180° so its PA output faces the SE5004L U15. Between them, in the 4.4 mm strip:
- the PA feed (bias L2, bypass C58, feed R39) in a row under the output pins;
- a column at x 7.6 down to PA_IN: DC block C59, attenuator series R41 and coupling C60, with the 56 Ω shunts
  R40 / R42 beside it.

The filter FL1 sits at PA_OUT and the U.FL J2 on the rear edge behind it. U15 pinned at (11.0, 32.2).

**ELRS.** SX1281 U17 turned 180° so RFIO faces down. ESP32 U16 moved 3 mm inward to (27.5, 16.5), opening four
rows between them. The match snakes RFIO → L6 → RF1 (C91) → L7 ∥ C92 → RF2 (C93) → C94 → J3, and C90 sits at
RFIO. Also in these rows: C83 (VR_PA bypass) at its pin, and the ESP32 LNA termination C81 + R48 plus the
crystal series L4 in the last row.

**Other parts.**
- U3 caps C12 / C13 on either side of U3.
- HSE_IN load C29 between Y1 and U8, on the crystal's side.
- 3V3_RF bulk C20 on the bottom under the ESP32, in the strip ESC 2's cell leaves free.

| Gate | Result |
|---|---|
| placement_local | **PASS**, 164 parts checked (64 → 11 → 0) |
| rf_isolation | **PASS** (closest pair: ESC 3 FET vs RTC6705 at 6.3 mm, minimum 6.0) |
| KiCad DRC | no placement errors. Left: 199 library notes, unrouted fan-out vias, 2 text-size notes, 1 silk-over-pad (Q1 silk on P17; JLC clips silk on pads) |
| ERC / net parity | 0 / 0 |
| Stage 2-3 gates (re-run) | pin map (`study/check_pinmap_fc.py`), bf_config, model_parity, power_tree, power_sim, esc_worst: all PASS |

Note: `loop/check_pinmap.py`, which `loop/run_checks.py` imports, is still the Board C copy
(fw/QUADFC_F722). BC45's pin map is checked by `study/check_pinmap_fc.py`. Wire that into run_checks before
stage 7.

**Stage 4 placement is done.** Next is stage 5, routing (4 layers; PLAN allows 6 if 4 fails twice).
