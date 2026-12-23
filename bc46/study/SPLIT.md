# BC46 split: FC board + 4-in-1 ESC board (owner, 15 Dec 2026)

**Decision:** split off the ESC, rather than going to an 8-layer HDI single board (`study/COST_HDI_VS_SPLIT.md`).

**Owner choices:**
- both boards 46 × 46 mm, with the same 30.5 mm M3 holes;
- an 8-pin JST-SH 1.0 link in the standard 4-in-1 pinout;
- both boards on today's 6-layer stack: 1 oz outer, 2 oz inner.

The all-in-one stays buildable as the record (BC46_PART=aio, the default). Its netlist, schematic, BOM and
model-parity file are byte-identical to before the switch.

## How it is built
`gen/bc46.py`, setting `BC46_PART` = aio / fc / esc (or a one-line `gen/board_part` in a generation copy):
- Every part is built as before.
- A final section keeps each board's set, adds J4, and filters every derived table (placement hints, power copper,
  model parity, silk) to that set.
- References are unchanged, so a ref means the same part on every board.

**ESC board, 209 fitted parts, 31 BOM lines:**
- the four ESC blocks (188);
- R1 shunt, U1 INA186 and C1, D1 TVS;
- U4 3V3_ESC LDO with C14/C15/C16;
- battery, phase and ESC SWD pads;
- J4;
- **a copy of the LMR33630 5 V buck block.** The 8-pin carries no 5 V, and U4 is fed from V5.
- The INA186 VS pin and C1 move from 3V3 to 3V3_ESC.

**FC board, 174 fitted parts, 75 BOM lines:** everything else (MCU, gyro, flash, baro, OSD, VTX + PA, ELRS, USB, its own
buck, LDOs, DShot series resistors, VBAT divider, CURR_ADC filter, FC pads) and J4.

**J4:** JST SM08B-SRSS-TB, LCSC C160407 (42,952 in stock, 1 A per pin); second source XYECONN C54582896.

| Pin | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | MP |
|---|---|---|---|---|---|---|---|---|---|
| Net | VBAT | GND | CURR_OUT | TLM, not connected | E1_DSHOT | E2_DSHOT | E3_DSHOT | E4_DSHOT | GND |

- TLM is reserved: AM32 telemetry rides on bidirectional DShot.
- **Placement:** ESC at (9.4, 17.7) on the top face, rotation 90; FC at (6.3, 17.7) on the bottom face, rotation 270.
  This is the closest pair of free spots on the placed boards (0.3 mm margin, clear of the hole keepouts), 3.1 mm
  apart. Both cable entries face the left edge.
- A 1:1 SH cable connects pin n to pin n.

**Firmware is unchanged:** AM32 target SEQURE_4IN1_F421; Betaflight motor pins, current scale (INA186A3, 0.25 mΩ,
ibata_scale 250) and vbat_scale.

## Checks
- **split_parity** (`loop/check_split.py`, new): PASS. It joins the fc and esc netlists through J4 and compares them
  with the aio netlist: 1195 pins, no lost pin, no open, no short.
  - Allowed differences: two copies of V5 and the buck nets, INA VS and C1 on 3V3_ESC, J4 new.
  - Tested on two broken copies: E1_DSHOT left off J4, and CURR_OUT swapped for another net. Both FAIL.
- **J4 current** (`model/split_link.py`): FC VBAT pin worst case 0.823 A (VTX 200 mW, 2S at 6.0 V) against 1 A:
  PASS, margin 0.18 A. 5 V accessories on the FC pads (a long LED strip, a GPS) are not in the budget and could
  exceed it.
- **rf_isolation on the FC:** it now takes the ESC board as a second argument, in-plane distances, no credit for the
  stack gap. PASS: ESC FET Q5 is 18.3 mm from the gyro (8 mm minimum), and Q9 is 8.9 mm from the RTC6705 (6 mm
  minimum).
- **esc_current: gate bug found and fixed** (stricter).
  - The battery GND entry pads were picked with `p.GetSize().x > 2.0` in nm, so every GND pad counted, including the
    FC's 1 mm GND pads 17 mm away.
  - The plane check then started 17 mm out, and the GND plane next to the battery pad was never measured.
  - Fixed with `T(...)`. The all-in-one placed board now reads FAIL (14), and the ESC board gives identical
    numbers: the split changed nothing in the power copper.
  - **Open on both boards, before and after the split:**
    - 12 FET GND terminals (3–5 vias, 5.8–9.6 A of 10 A);
    - VBAT plane spreading (29.4 A of 40 A at r 5.2 mm);
    - GND plane spreading (13.8 A of 40 A at r 3.4 mm).
  - **Not loosened.** The ESC board has room now that the FC parts are gone.

## Routing results
4 Freerouting passes, fanout off, the same settings as s4 (all-in-one: 153 unconnected, 27 hole errors, 85.7 min
at 10 passes; s6 at 4 passes: 177 / 93 open nets).

| Gen | Board | Change | Pass unrouted (1–4) | Unconnected / open nets | DRC violations | Wall | Gates |
|---|---|---|---|---|---|---|---|
| fc1 | FC | first split | 87, 89, 75, 77 | 75 / 44 | 0 | 7.4 min | rf_isolation FAIL (2) alone, PASS with the ESC board; placement_local, model_parity, bf_config PASS |
| fc2 | FC | In4 = V5 (was VBAT) | 73, 70, 68, 64 | **62 / 41** | 3 (one V5 via 0.138 mm from U5 pad 7, min 0.15) | 5.6 min | as fc1 |
| esc1 | ESC | first split | 64, 72, 66, 64 | 46 / 37 | 22 (13 clearance + 9 hole_clearance, in the ESC template copper) | 19.5 min | rf_isolation FAIL (9) alone, PASS with fc2; placement_local, model_parity, bf_config PASS; esc_current FAIL (14) |

- **fc1: confirmed, it halves the opens** (75 vs 153), with 0 DRC errors and 7.4 min instead of 85.7.
- **V5 is the largest open net:** 21 of 75. It is 22 of 153 on the all-in-one. Power-class tracks cannot reach every
  V5 pad.
- **fc2 hypothesis:** on the FC, In4 carries V5 instead of VBAT. VBAT fed only the buck (0.82 A); it becomes one track
  from J4. The same stack-up.
- **fc2: confirmed.** V5 opens 21 -> 9, total 75 -> 62. VBAT is now 3 of the opens (one track from J4 to the buck).
- **esc1:** Freerouting reported 285 pre-existing clearance violations (its own stricter rule); KiCad DRC finds 22, all
  already on the board before routing, none added by the router.

## Finisher (tools/finish.sh, LIM 100), 16 Dec 2026

| Gen | Unconnected routed -> finished | DRC violations after | New violations | Dangling stubs removed after (fixed tool) |
|---|---|---|---|---|
| fc2 | 62 -> **41** | 3 (unchanged) | 0 | 0 |
| esc1 | 46 -> **32** | 22 (unchanged) | 0 | 7 tracks |

All-in-one baseline: g12 + the same finisher, 99 unconnected. Each split board is at a third to under half of that.
Neither board is done: the goal is 0 unconnected and DRC 0. Decision point (stop and report to the owner if a board
is still above 40 opens after the finishers): esc1 is under it (32); fc2 is just over it (41), so fc2 goes to the owner
before any more passes.

**esc_current on esc1, routed vs finished: FAIL (14) both, unchanged.** The finisher did not cut the planes (on g12 it
did: 14 -> 15). VBAT spreading 27.6 A both; GND spreading 31.9 -> 32.7 A; E2_PH_A stitch 38.4 -> 42.7 A (23 vias). No
via keep-out is needed. The 14 failures are the ESC power copper design: 12 FET GND terminals at 9.1-9.6 A against
10 A (5 vias each), and VBAT / GND plane spreading at the battery entry under 40 A. A copper design fix for the owner;
thresholds unchanged.

**Tool bug found and fixed (16 Dec 2026): tools/dangling.py ran only one round.** In KiCad 10, after ZONE_FILLER runs,
pcbnew's SWIG types break: the next Tracks() returns a bare SwigPyObject. Round 2 threw, then Python segfaulted in
Py_FinalizeEx (macOS crash reports 01:09, 01:12, 01:13). Round 1's save was always intact, so no board was damaged,
but later rounds never ran. Fix: each round runs in a fresh process that ends with os._exit. finish.sh and
finish_shove.sh steps whose exit codes steer the script (GND pour drop, prune) also end with os._exit, so a teardown
crash cannot turn exit 3 into 139. Verified on esc1: 7 stubs removed, 0 new DRC violations, unconnected 32 -> 32, no
crash. Boards before the fix are kept as fin/BC46.pre_dangling.kicad_pcb.


## Shoving finisher (tools/finish_shove.sh, opens <= 10 mm), 16 Dec 2026: rejected on both boards

| Gen | Unconnected fin -> fin2 | DRC violations fin -> fin2 | Rip-ups | Wall | Result |
|---|---|---|---|---|---|
| fc2 | 41 -> 52 | 3 -> 3 | 403 | 20.0 min | rejected, fin/ stays |
| esc1 | 32 -> 56 | 22 -> 5 (clearance 13 -> 1, hole_clearance 9 -> 4) | 262 | 12.9 min | rejected, fin/ stays |

- Same outcome as the all-in-one trial s4 (118 -> 192, DRC 28 -> 0): it reroutes what it rips up cleanly but cannot
  reroute all of it, so opens go up.
- esc1's leftovers are mostly power nets the router ripped up as victims: 3V3_ESC 22 islands, VBAT 14. On fc2 they are
  spread over 38 signal nets (USB_DM / USB_DP 4 each).
- esc1 fin2 is the first result that cleared most of the template-copper violations (22 -> 5), which says those
  violations come from tracks that can be routed legally. The opens make it unusable as a result.
- Both fin2 boards are kept for reference. esc_current was not rerun, because neither fin2 replaces fin/.

## Shoving finisher with power nets protected (SHOVE_PROTECT=1), 16 Dec 2026

Power, rail and plane nets are neither targets nor rip-up victims (on esc1 VBAT was a target and the In4 plane net; on
fc2 3V3 was the most ripped victim, 17 times). Checked from route_out.json: no protected net was replaced on either board.

| Gen | Unconnected fin -> fin2 | DRC violations | Replaced nets / rip-ups | Wall | Result |
|---|---|---|---|---|---|
| fc2 | 41 -> 51 | 3 -> 3 | 59 / 272 | 8.2 min | rejected, fin/ stays |
| esc1 | 32 -> **22** | 22 -> 22, 0 new | 30 / 73 | 2.1 min | **accepted: esc1/fin2 is the result** |

- esc1/fin2 then had 3 dangling stubs removed (tools/dangling.py): DRC 22, unconnected 22, 0 new violations.
  esc_current on it: FAIL (14), the same 14 as the routed board, VBAT spreading 27.6 A and GND 32.7 A unchanged; every
  phase B-F stitch passes (38.4-47.0 A against 10 A).
- esc1's 22 opens: VBAT 3, GND 2, 6 phase nets 1 each, VBAT_IN 1, 10 gate/drive nets 1 each, E1_DSHOT 1.
- fc2: it fixes 11 opens (BOOT0 2, ESP_*, UART1, VBAT_ADC, FLASH_MISO, ...) but breaks 21 on signal victims, among them
  USB_DM 4, HSE_OUT 2, NRST 2, LED_5V 2. Signal-net rip-up is still too costly on the FC, where the MCU fan-out is dense.
- fc2 stays at 41 (just over the 40-opens decision point): owner decision on the next step.
- fc2 hand-finishing list: `study/FC2_FIX_LIST.md` (tools/open_fixlist.py, read-only): 4 missing vias (2 of them
  via-in-pad at U8.46 and U3.6), 11 tracks with a clear straight run, 26 with none (longest: M3_FC and M2_FC from J4's
  DShot resistors to the MCU, LDO_IN and VBAT).

## Scripted quick fixes on fc2 (tools/quickfix.py + quickfix_run.py), 16 Dec 2026

- **fc2: 41 -> 40 unconnected, kept as gens/fc2/fin3** (DRC 3, unchanged; 0 new violations; no dangling stubs). The one fix:
  VBAT, a single via with an F.Cu and a B.Cu leg (the open near the buck at board (29, 40)).
- The fix list's 15 "quick" opens were optimistic: it checked the track line only. With via sites checked (clear on all
  four signal layers, 0.25 mm from every hole, no via-in-pad, outside the J2 / J3 / U12 no-via areas) none of the other
  14 has a legal site within 1.3 mm of an end or a one-via / one-bend path within 1.5 mm of the run. Near the MCU and
  the radios, USB, VTX and SWD tracks and their vias fill every layer.
- First run of the planner missed the U12 no-via area (it lives in the footprint, not the board): its I2C_SCL candidate
  was rejected by DRC (items_not_allowed), so the accept rule worked; the planner now reads footprint rule areas too.
- study/FC2_FIX_LIST.md regenerated from fin3 with the via-site results: 4 missing vias (no legal site), 0 clear runs,
  10 clear runs with no via site, 26 with no clear run. No quick fix is left on fc2: each open needs a neighbour moved.

## fc3 floorplan (16 Dec 2026)

fc2's opens all sat in the band between the MCU, the ESP32 and the SX1281; the top area below the gyro (left by
the ESC MCUs) was empty. fc3 (`BC46_FC_FLOOR=fc3` or a one-line `gen/fc_floor`, in gen/bc46.py's FC section; default
stays fc2) moves three groups, everything else as fc2:
- OSD U13 from (30.0, 28.0) to (24.15, 36.2), into the empty area between U5 and the buck U2;
- ESP32 U16 with its pin parts C81 / R48 / L4 and bulk C20 (bottom) by (+0.8, +3.5): a channel under the SX1281 match;
- gyro U10 by (0, +1.5).
Placement gates as fc2: placement_local PASS, DRC placed 0, model_parity and bf_config PASS, rf_isolation only the
2 rows whose FETs are on BC46-ESC (ESP32 to gyro 8.8 mm, min 8; PA to gyro 12.9 mm, min 12; no minimum loosened).
(The first fc3 run placed fc2's layout: pcb_build.py reads each part's `place` hint, not `PLACE`. Stopped, fixed,
rerun; the placed board was checked for the moved parts.)

| Board | Freerouting passes (unrouted) | Routed | After finish.sh | Shove (protected) | Quick fixes | DRC |
|---|---|---|---|---|---|---|
| fc2 | 73, 70, 68, 64 | 62 (41 nets) | 41 | 51, rejected | 40 (1 kept) | 3 |
| **fc3** | 69, 54, 55, 47 | **46 (32 nets)** | **29** | 42, rejected | 29 (0 of 2 kept: DRC copper_edge_clearance, hole_clearance) | 3 |

- **fc3 is under the 40-opens line: 29 unconnected, best board gens/fc3/fin.** DRC 3 is fc2's one V5 via 0.138 mm
  from U5 pad 7 (GND), min 0.15 mm: U5 did not move, the router put the via in the same spot.
- The quick-fix planner's two candidates were rejected by DRC (one GND via too near the board edge, one 3V3_RF track
  too near a hole): the planner checks pad holes, not via holes, and not the copper-to-edge rule. DRC kept the board
  clean; the planner gap is noted, not fixed.
- Hand-finishing list: `study/FC3_FIX_LIST.md` (1 missing via with no legal site, 8 clear runs with no via site,
  20 with no clear run). Opens: LDO_IN 3, GND 2, then one each on 24 nets (gyro SPI 3, VTX 5, UART3 2, I2C 2, ...).

## placement_local crystal rule tightened (16 Dec 2026, from the original session)

The gate measured a crystal (Y*) to any part on its XTAL nets, its own load caps included, so a crystal could pass far
from its IC (Y1 passed 15.3 mm from the MCU on the all-in-one's g12). Now a crystal is measured to the IC (U*) on
those nets; with none (a TCXO) it is as before. A tightening, no minimum changed. On the split boards' placed layouts:
Y1 (MCU) PASS on fc2 / fc3 / fc4; **Y4 (ESP32 crystal) FAIL on fc2 5.1, fc3 3.5, fc4 3.5 mm** from U16 (min 3.0);
esc1 PASS. **fc3 therefore fails placement_local** and is not a candidate as routed. fc4 was stopped mid-route and
rerun with the new gate, so the placer's eviction pass (which uses this gate) moves Y4 in.

## fc4 and fc5 floorplans (16 Dec 2026)

- **fc4** = fc3 + MCU U8 and its HSE cap C29 1.0 down, gyro U10 a further 1.0 down, VTX LDO U5 1.0 down. Routed 48
  (passes 68, 57, 55, 49), **29 after finish.sh** (as fc3), shove 42 rejected, DRC 3: the same V5 via 0.138 mm from
  U5 pad 7 (the router places it relative to U5, so moving U5 moved the via with it). **Fails the stricter
  placement_local: Y4 3.5 mm from U16**; the eviction pass found no legal spot (C81 / R48 / L4 sat between Y4 and the
  XTAL pins). Not a candidate.
- **fc5** = fc4 + the ESP32 crystal row repacked: R48 upright above C81 at (28.3, 17.05), L4 upright between pin 30
  and the crystal at (30.4, 18.8), Y4 placed by hand at (32.4, 17.5, 90). Found by a search over spots where Y4, L4,
  R48 and C81 all pass with no fixed-part overlap. **placement_local PASS under the stricter rule** (85 checked),
  model_parity and bf_config PASS, DRC placed 0, rf_isolation only the 2 split rows.
- **fc5 result:** routed 48 (passes 60, 64, 50, 54), **27 after finish.sh**, shove 39 rejected. placement_local PASS
  on the finished board (stricter crystal rule). Opens: LDO_IN 2, VBAT_ADC 2, then one each on 23 nets (flash SPI 3,
  HSE_IN / HSE_OUT, OSD SPI 2, gyro 2, VTX 4, M1 / M2 / M4, ...).

## The DRC error on every FC board: KiCad's SES import resizes builder vias (16 Dec 2026)

fc2-fc5 all carried one DRC error (3 entries): a V5 via 0.138 mm from U5 pad 7 (GND), min 0.15. It is the builder's
fan-out via in U5 pad 6, 0.35 / 0.20 mm on the placed board (DRC 0). Freerouting's session keeps that padstack, but
KiCad's ImportSpecctraSES gives every via its netclass via size, so on V5 (Power) it came back 0.50 / 0.30 and its
ring reached pad 7. tools/via_nudge.py could not help (it never moves builder vias). Same on esc1: 18 VBAT builder
vias 0.35 -> 0.50.
- Fix in gen/pcb_build.py merge(): before the import, record builder via sizes; after it, a via at a builder via's
  spot (within 2 um: the session rounds to 0.1 um) and net gets its size back. Tested on fc5's session: 87 vias
  restored, DRC 3 -> 0, unconnected 48 unchanged.
- tools/via_restore.py applies it to boards merged before the fix. **gens/fc5/fin4 = fin + 8 V5 vias restored: DRC 0,
  27 unconnected, 0 new violations, placement_local PASS. Best FC board.** Fix list: study/FC5_FIX_LIST.md.
- esc1 is not changed. Its 18 VBAT vias would shrink back to 0.35 on its next run, and check_esc_current (already
  FAIL 14) must be re-run then: those vias count toward VBAT current.

## Scripted hand-routing of fc5 (tools/handroute.py), 16 Dec 2026

One open net per try, from its pads (gen/route_grid.py repair mode through tools/finish_shove.sh), kept only if DRC
shows fewer unconnected and no more violations; each kept board starts the next try.
- Uncapped, one net is not "hand" routing: VBAT_ADC alone ripped up 35 nets (126 rip-ups) and 10 did not come back
  (27 -> 37, rejected). So `SHOVE_MAX_VICTIMS` (finish_shove.sh): only the target may rip up nets, at most k for one
  blocked path, and those must route again without ripping up anyone. Power, rail and plane nets stay protected as
  victims; they may be a target (`SHOVE_ALLOW_TARGET=1`).
- **k = 3, 2 passes: 27 -> 26 (1 of 49 tries kept: VBAT_ADC 2 opens fixed, UART2_RX 1 broken).** k = 6 from there:
  0 of 24 kept. Best board **gens/fc5/hr: 26 unconnected, DRC 0, placement_local PASS.**
- Two outcomes repeat: the target finds no path within k rip-ups (26 -> 26: LDO_IN, gyro SPI, HSE_IN, the motor
  lines, SX_DIO1 / SX_SCK, VID_AC), or it routes and the nets it pushed aside do not come back (26 -> 27..30: flash
  SPI, I2C_SDA, UART1_TX, VTX_LE / VTX_CP). LDO_IN's path is blocked only by protected power copper (0 rip-ups).
- Driver bugs found and fixed: a try copied the best board's old shove.json (accepted: true), so a try that died
  early could read as accepted (DRC re-checks every accepted try, so no bad board was kept); and a Python crash report at 19:02 was first
  blamed on the k = 6 LDO_IN try, but it (and one at 19:33) came from another Claude session's process (responsible
  pid 7009, this session 7108): no try here crashed. The LDO_IN rerun stands as a check. finish_shove.sh now deletes
  the copied verdict, handroute.py reruns a try that wrote none; LDO_IN rerun at k = 3 and 6: 26 -> 26, no crash.
- Fix list for the remaining 26: study/FC5_FIX_LIST.md. The scripted finishers have reached their limit on fc5.

## Freerouting continuation on fc5 (16 Dec 2026)
- **Why.** Every DSN so far exported all existing copper as `(type protect)` (`pcb_build.py dsn`), so on a routed
  board Freerouting could only route around its own earlier copper, never rework it. The KiCad GUI hand-route was
  tried first and abandoned: the screen was shared with a full-screen app on another Space, clicks and keys landed
  elsewhere, and nothing on the board was changed.
- **New tools.** `tools/dsn_unprotect.py`: only copper that is on the placed board (fan-outs, escapes, power via
  fields; 197 items, matched by net and position within 2 um) stays protected, the 1209 router items go back to
  `(type route)`. `tools/fr_continue.sh <id> <start> [passes]`: drop the outer pours, export, unprotect, Freerouting
  (fanout, optimizer, neck-down off) in this fork's slot, merge (builder vias get their size back: 244), dangling
  clean-up, DRC; kept only if fewer unconnected and no more violations of any type.
- **Result on `gens/fc5/hr`, 10 passes, 9 min.** Freerouting's own count: 56 unrouted nets at start, 27 at the end
  (37 of its violations, which KiCad's DRC does not see after merge). Merged: **26 unconnected, DRC 0**, the same as
  the start: not kept (`gens/fc5/frc/continue.json`). `gens/fc5/hr` stays the best fc5 board.
- **What it settles.** Freed rip-up did not beat the protected finishers, so the last 26 are a placement limit at
  this floorplan, not a router setting. The next lever is placement (an fc6 floorplan around the U8 top and bottom
  rows, where most of the 26 end), or hand routing in the KiCad GUI with the screen left to it.

## fc6: wire and test pads to the board edges (16 Dec 2026)
- **Why.** A per-side occupancy map of fc5 showed the B.Cu area round the MCU QFN (U8) packed with 16 of the
  1.0 x 1.0 mm wire and test pads, which the auto-placer had pulled to their MCU pins. They took the via sites of the
  QFN escapes, where most of fc5's last 26 opens end, while the top-side board edges stood empty. Pads on the bottom
  are also the wrong side for a wire once the FC sits on BC46-ESC.
- **Change** (`gen/bc46.py`, `BC46_FC_FLOOR=fc6` = fc5 plus): top side, value-checked refs. Right edge x 43.4:
  UART1 TX/RX, SWDIO, SWCLK, BZ-, I2C SCL/SDA (the MCU's right and top rows). Left edge x 1.6: UART2 TX/RX, NRST,
  BOOT0 (left row). Bottom edge y 44.0: CAM, GND, LED, GND, PA_DET (towards the OSD and VTX). Spots checked clear
  of fc5's courtyards and holes; no board-level rule areas there.
- **Gates (placed and routed):** ERC 0, net parity 0, placement_local PASS, model_parity PASS, bf_config PASS, DRC
  placed 0; rf_isolation FAIL (2), the ESC-board rows only, as on every FC.

| Step | fc5 | fc6 |
|---|---|---|
| Freerouting, 4 passes (its count) | 60, 64, 50, 54 | 72, 43, 42, 37 |
| `finish.sh` | 27 | 23 |
| `finish_shove.sh` | 39, rejected | 32, rejected |
| `handroute.py`, k = 3, 2 passes | 26 (1 of 49 kept) | **17** (5 of 38 kept) |
| `fr_continue.sh` | 26, tie | not run |
| `quickfix_run.py` | n/a | 17, no candidate site |

- **Best fc6 board: `gens/fc6/hr`, 17 unconnected, DRC 0** (re-run, `--all-track-errors`), all gates as above.
  Fix list: `study/FC6_FIX_LIST.md` (3 missing vias, 3 clear straight runs, 11 blocked).
- **What it settles.** Moving 16 pads did more than every router experiment on fc5 together: the limit was
  placement. Still above 0: two of the 17 are the MCU crystal lines (HSE_IN to C29, HSE_OUT to Y1), which want a
  short direct route and are an owner check if hand-routed; M1_FC (19.7 mm) and LED_STRIP (22.3 mm, to the new
  bottom pad) are the longest. Next levers: an fc7 placement pass on the same idea (the left J4 / DShot resistor row
  and the crystal Y1 closer to U8), or hand finishing the 17 in KiCad.

## fc7: crystal / LDO swap and the LED pad in (16 Dec 2026)
- **Change** (`BC46_FC_FLOOR=fc7` = fc6 plus): the MCU crystal Y1 with its load caps C29 / C30 and the 3V3 LDO U3
  with C12 / C13 swap places (Y1 beside HSE pins 5 / 6 at (16.3, 18.0), the LDO 3.5 mm up in Y1's old spot); the
  LED-strip pad P26 from the bottom edge to (18.25, 28.0), between the VTX and the gyro, 4 mm from the 5 V pads.
  Spots checked clear of fc6's courtyards. The DShot series resistors R10-R13 were looked at and left at J4:
  moving them to the MCU only moves the long run from M*_FC to E*_DSHOT and adds four parts to the MCU's busiest
  area.
- **Gates (placed and routed):** placement_local PASS (no evictions), model_parity PASS, bf_config PASS, DRC 0;
  rf_isolation FAIL (2), the ESC-board rows only.

| Step | fc6 | fc7 |
|---|---|---|
| Freerouting, 4 passes (its count) | 72, 43, 42, 37 | 56, 41, 40, 33 |
| `finish.sh` | 23 | 16 |
| `finish_shove.sh` | 32, rejected | 23, rejected |
| `handroute.py`, k = 3, 2 passes | 17 (5 of 38 kept) | **15** (1 of 29 kept) |

- **Best FC board: `gens/fc7/hr`, 15 unconnected, DRC 0.** Fix list `study/FC7_FIX_LIST.md`: 3 clear short runs
  (ESP_VDDPA 1.3 mm, VTX_MOD 1.7 mm, LED_STRIP_FC 2.1 mm), 12 blocked.
- **The opens moved, not only fell.** Fixed against fc6: HSE_OUT, M1_FC, LED_STRIP, the flash CS / SCK, USB_DP,
  BEEPER, SX_RST, VID_AC and others. New: the gyro SPI (SCK / MOSI / MISO, 4-5 mm, U8 bottom row to U10), UART2 TX /
  RX and BOOT0 (19 mm, U8's left row to the left-edge pads: Y1 now stands in that escape path) and CAM_VIDEO
  (18 mm). HSE_IN is still open, now 2.9 mm (fc6: 2.5 mm to C29, plus HSE_OUT 7.3 mm).
- **Reading.** Each placement pass now trades opens round the MCU rather than removing them: 26 -> 17 -> 15. The
  left-edge pad group pays for Y1's new spot; a pass that moves UART2 / BOOT0 to the right or top edge would test
  that, but the returns are falling. 15 opens, 6 of them under 3 mm, is a hand-finishing job in KiCad.

## esc2: the ESC power copper fix for esc_current (20 Dec 2026)
- **Goal:** esc1's 14 esc_current failures (12 FET GND terminals at 5.8-9.6 A against 10 A, VBAT and GND plane
  spreading at the battery entry under 40 A / 60 A), on the same 6-layer stack, thresholds unchanged.
- **Switch:** `BC46_ESC_COPPER` or a one-line `gen/esc_copper` = esc1 (default; esc1's copper and placement
  byte-identical, checked) / esc2. `gens/esc2` = esc1 + esc2 copper.
- **Why the GND terminals failed.** In each 3-FET column a FET's GND pad row sits 0.48 mm from the next FET's VBAT
  row, so one row of vias fits, and the 0.3 mm field held 3-5 (the gate needs 6: 1.92 A / 2.60 A each). Three
  things stood in the way:
  - the automatic fan-out's small (0.2 mm) GND vias in the pads;
  - two top-side parts over the rows: the buck inductor L1 (Q4) and J4's pins (Q13, Q14);
  - a 0.05 mm placement grid with a strict spacing test, which lands 0.65 mm steps 0.70 apart and so loses the
    fifth via.
- **esc2 FET copper:**
  - **Vias:** five 0.4 / 0.6 mm GND vias per FET at fixed sites 0.66 mm apart, the first 0.24 mm further out,
    inside the gate's terminal box. Each carries 2.36 A / 3.20 A, so five carry 11.8 A / 16.0 A.
  - **Keepouts and the VBAT row:** the top-side keepout is widened to match, and the next FET's VBAT row starts
    0.1 mm lower. The VBAT terminals keep 8 vias, 15.4 A.
  - **Moved parts:** L1 0.75 mm down and the ESC-side J4 1 mm right (4.1 mm from the FC's J4, was 3.1).
- **Why the planes failed.** P2 (battery GND) sits directly under R1's VBAT pad, and R1's 53-via VBAT field lies
  between them, so each entry's field perforates the other's plane where that plane spreads.
  - **VBAT has a geometric limit.** At r 5 mm round the VBAT entry the whole circle is 36 mm, while In4 alone
    would need 48 mm to carry 40 A / 60 A. No via arrangement passes on In4 alone.
  - **GND trades against VBAT.** Removing the VBAT vias within 5 mm of P2 passes GND (47.2 A), but drops the
    VBAT entry to 59.9 A / 60 A and worsens VBAT spreading. These what-ifs were run on copies of esc1/fin2.
- **esc2 plane copper: the inner signal layers flooded after routing**, as F and B already are with GND:
  `POURS_AFTER` gains In2 GND and In3 VBAT. They are added at merge, and finish.sh drops and re-adds them like
  the outer pours, so they cost the router nothing. On esc1/fin2 this gave:
  - VBAT spreading 27.6 -> 53.6 A;
  - GND spreading 32.7 -> 47.9 A;
  - 0 new DRC violations, and 22 -> 22 unconnected.
- **Gate fix, stricter (loop/check_esc_current.py).** The phase checks used every via on the phase net.
  - **What went wrong:** on esc2/fin the finisher routed E1_PH_A to its far back-EMF divider (4 vias at x 18-37).
    Those vias padded the B-F stitch count and moved the via mean, which flipped the pour cut to the FET's inner
    side ("0.0 mm at x 39.10").
  - **The fix:** count only the phase vias on the FET's board-edge side, within +-3.55 mm of its row. That is
    fewer vias, so the check is never more lenient. Stitch counts are now 20-21 per phase, all PASS.
  - **Verdicts:** esc1/fin2 unchanged, FAIL (14).
- **Tool fixes:**
  - `tools/handroute.py`: the first esc2 pass re-routed E1_PH_A from its pads and deleted 19 of its 21
    phase-field vias (22 -> 20 opens, but esc_current B-F stitch FAIL). That board is rejected. Nets with builder
    copper (netlist via fields and power pours) or locked template copper are now skipped. FC boards have none, so
    nothing changes there.
  - `tools/gen_run.sh`, `finish.sh`, `finish_shove.sh`, `fr_continue.sh`: KiCad Python runs through `tools/kpy.py`
    (os._exit after the script, so no KiCad 10 exit-crash dialogs). PY is a two-word array so that `nice $PY`
    works. A first try used a shell function, which `nice` cannot run, and broke the first esc2 finisher run.

| | esc1 | esc2 |
|---|---|---|
| Freerouting, 4 passes (its count) | 64, 72, 66, 64 | 58, 50, 43, 36 |
| merged | 46 | 34 |
| `finish.sh` | 32 (fin) / 22 (fin2) | **22** |
| `finish_shove.sh` | n/a | 23, rejected |
| `handroute.py`, 2 passes (power and template nets skipped) | n/a | **21** (1 of 37 kept, 18 skips), DRC 0 |
| DRC violations (merge widened the template's phase links; fixed, see below) | 22 -> 0 on re-merge | 27 -> **0** |
| esc_current, routed | FAIL (14) | **PASS (52 checks)** |
| esc_current, after finish.sh | FAIL (14) | **PASS** |

- **Best ESC board: `gens/esc2/hr`, 21 unconnected, DRC 0, esc_current PASS (52 checks).** Its other gates:
  - placement_local PASS, model_parity PASS, bf_config PASS;
  - rf_isolation FAIL (9): the rows for parts on the FC, as on esc1.
  - DRC with `--severity-all` shows only 199 lib_footprint_issues warnings.
  - The first finisher round, before the merge fix below, is kept in `fin_r1` / `hr_r1`: 22 / 21 opens, 27 DRC.
- **The ESC DRC violations, fixed (gen/pcb_build.py merge).** The placed + template board was always DRC 0.
  - **Cause:** merge's "restored class width on narrowed segments" step, there to undo Freerouting's neck-downs,
    also widened tools/esc_template.py's locked phase links. They are 0.10 mm outer / 0.15 mm inner on purpose
    (gen/route_grid.py: the motor current runs in the phase pours, and the links reach only the driver PH pin, the
    bootstrap cap and the back-EMF divider). Merge widened them to 0.3 mm because the phase nets are power nets,
    and the widened tracks hit the gate-drive and VBAT vias beside them.
  - **Fix:** the restore now skips locked tracks, which are pre-routing copper.
  - **Results:** a re-merge of the same Freerouting session takes esc2 from 27 to **0** violations (34 opens, as
    before) and esc1 from 22 to **0** (46 opens, as before). After the finishers: finish.sh 34 -> 22,
    finish_shove 23 (rejected), handroute 22 -> 21; DRC 0 at every step.
  - FC boards have no locked tracks, so the change does not touch them. The other session was told, since the
    all-in-one uses the same template and merge.
- **Still open on the ESC board: 21 opens.** 11 are power or template nets the scripted finishers may not touch:
  VBAT 3 and the phase nets 8. The other 10: VBAT_IN, E1_FBB, E1_DSHOT, E1_VBAT, E1_HB, E2_HB, E4_HB, E2_LB,
  E2_LC, E4_VDDA.

## Fab-readiness plan, Phase 1-3 progress (21 Dec 2026)

**Owner choices:** scripted rip-up first, then GUI push-and-shove for what is left; JLC Standard PCBA.

**Facts from JLC (`study/FAB_FACTS.md`)**
- The stack-up exists: JLC061612-1080. Finished inner copper is 0.061 mm, so esc_current now uses 61 µm
  (stricter). esc2/hr still PASSes, with a 1.9 A burst margin on GND spreading.
- The 0.20 mm drill costs $36.84 more per design for 5 boards ($72.71 against $35.87).
- 50 Ω on F.Cu over In1.Cu needs about 0.20 mm, from JLC's own calculator.

**Windowed rip-up (`tools/ripup_window.py`)**
- Per open, only the router copper inside the open's box (+1.5 mm, then +3 mm) becomes movable. Freerouting then
  routes; everything else stays fixed.
- Never movable: builder copper, power / via-field / locked nets, RF_NETS and HSE.
- KiCad DRC decides, and esc_current must still PASS on the ESC.
- fc7: 15 -> 12 in round 1 (ESP_VDDPA, LED_STRIP_FC; DRC 0). Short opens close; long ones (11-19 mm: FLASH_MOSI,
  VTX_LF, CAM_VIDEO, UART2_RX / TX) and the gyro SPI trio, which blocks itself one net at a time, do not.
- The whole-board unprotect of 16 Dec (`fr_continue.sh`) had gained nothing: freedom without focus.

**RF (`tools/rf_route.py`)**
- RF nets get netclass RF_50: 0.20 mm wide; DSN class on F.Cu only, no via; the pour keeps a 0.20 mm gap
  (rule `rf_50_gap`).
- First try, all 13 nets at once on fc7/hr: 9 route, 4 do not (PA_IN, PA_OUT, SX_RFIO, VTX_ATT_IN). Rejected.
- PA_OUT is boxed in by a router-made GND stitch track and vias at FL1, a V5 plane via, and the OSD crystal Y2
  sitting by the VTX PA output.

**Rules (`gen/jlc_rules.kicad_dru`)**
- JLC multilayer minimums: PTH annular ring 0.15, pad hole to hole 0.45, PTH to copper 0.28 (inner 0.30), NPTH
  0.5 mm minimum and 0.2 to copper, SMD pad to pad 0.15, silk 0.15 to pads, silk text 1.0 / 0.15.
- **Trap found:** one unitless number in a condition (`> 0`) makes KiCad 10 drop the whole .kicad_dru without a
  word, the inner 2 oz rules with it. `loop/check_dfa.py` now proves its rules are live with a probe rule.
- **esc2:** clean under the JLC rules.
- **fc7:** a D5 silk text 0.5 mm high, and a Q1 silk circle clipped by a pad.

**`loop/check_dfa.py`**: rules_alive, jlc_drc, fiducials, part_edge (bare wire pads and USB-C exempt, reasons
printed), and a list of bottom-side heavy parts. Today it FAILs on both boards, as expected before fab finishing:
- opens;
- no fiducials;
- part_edge: ESC R94 at 0.46 mm.

`tools/fab_finish.py`: 3 fiducials per face fit on both boards (corner L, 800 mm² triangle). It also writes the
JLC061612-1080 stack-up (ENIG), appends the JLC rules, and hides silk text under JLC's minimum.

## Stack fit (Phase 5, 22 Dec 2026)

**Current (owner, 23 Dec 2026): 10 mm M3 standoffs, on the release pair fc10/fin + esc5/fin. stack_fit PASS.**
- Minimum gap 8.09 mm, set by the J4 cable loop between the boards. 8 mm FAILs: 6.89 mm free, needs 6.98. At 10 mm: 8.89 mm free.
- Cable 18.4 mm between housings. Both J4 mouths face the middle of the board, so plug it into both boards before the FC goes on.
- 13.2 mm from the ESC's bottom face to the FC's top face, without parts. Not checked against a frame.
- `loop/check_stack.py` defaults to 10 mm and this pair. Details: `study/STACK_FIT_V2.md`.

**The rest of this section, down to the thermal models, is the first run (22 Dec), kept as a record.** It had J4 facing the wrong way, so
its standoff table, minimum gap and J4 cable notes no longer apply.

**`loop/check_stack.py`** (new; KiCad Python through `tools/kpy.py`; output `loop/stack_fit.out`, `loop/stack_fit.json`).
It reads FC `gens/fc7/hr` (on top, B face down) and ESC `gens/esc2/hr` (below, F face up), with the same x / y.
- **Heights:** the larger of the STEP model's z extent and a sourced table in the script, which is used for parts
  with no model and for datasheet maxima above the generic model (1206 MLCC 1.80, not 1.60). An unknown height is a
  FAIL. Values marked ENVELOPE were not read from a datasheet: L1 2.0, the R1 alloy shunt 1.5 (KiCad's 2512 model
  is 0.6), SK6805-EC15 1.0.
- **Wires on facing pads count as bodies.** They run off over the nearest edge: battery 14 AWG 3.2 mm, motor
  22 AWG 1.6 mm.
- **Mated J4 plugs and both SH cable legs count as bodies.**
- **Clearance needed everywhere:** 0.69 mm (IPC-6012 bow and twist, 0.75 % of 46.1 mm, both boards bowing toward
  each other).
- **Standoff:** 10 mm M3 hex (owner, 23 Dec), 5.5 mm across flats assumed; `--gap` sets another length. This first run assumed 5.0 mm.

| Check (22 Dec, superseded) | 5.0 mm (assumed then) | 6.0 mm | 7.0 mm | 8.0 mm |
|---|---|---|---|---|
| outline, holes (4 x M3, 30.500 mm square, 0.000 mm offset), standoff radius, heights | PASS | PASS | PASS | PASS |
| gap (facing bodies that overlap in plan) | FAIL (8) | FAIL (2) | PASS | PASS |
| J4 cable channel | FAIL | FAIL | PASS | PASS |
| U.FL | FAIL (J2) | PASS | PASS | PASS |
| **stack_fit** | **FAIL** | **FAIL** | **PASS** | **PASS** |

- **Minimum gap 6.61 mm, set by J4 over J4** (now 8.09 mm, set by the cable loop). The two headers are 4.10 mm apart, but each body is 4.96 mm deep,
  so they overlap 0.86 mm in plan. The courtyards overlap 2.55 mm, and the mated ESC plug sits under the FC header.
  Stacked heights: 2.96 + 2.96 + 0.69 = 6.61 mm.
- **Fix options for the owner (settled 23 Dec: 10 mm standoffs):**
  - longer standoffs: 10 mm. The 7 mm first given here fails at the 2.4 mm bend radius the gate uses;
  - or move the ESC J4 further out. Moving it alone does not pass at 5 mm: the FC J4 and its plug also sit over the
    E4 motor-wire pads P12-P14 at the left edge (0.44 mm clear at 5 mm). The SH cable leaves right over those
    wires too.
- **J4 cable (JST SH 1.0, 8-pin), superseded:**
  - Both entries face the left edge, so the cable leaves both plugs outward and closes in a loop.
  - The loop's bend radius is at least 2.4 mm (3 x a 0.8 mm wire O.D., ASSUME).
  - Length between housings: **22.3 mm at a 5 mm gap, 18.7 at 7 mm, 15.2 at 8 mm.** It shrinks with the gap: at
    small gaps the bend-radius limit forces a teardrop loop.
  - The loop starts 0.3 mm inside the board edge and reaches 5.5 mm past it. Frame clearance there is not checked.
  - Pin 1 is at y 114.2 on the FC and y 121.2 on the ESC, so the pin order is mirrored. A pin-n-to-pin-n cable takes
    a half twist in the loop.
  - Assembly: plug the cable into both boards with the FC opened like a book about its left edge, then fold it
    over. That needs no extra length.
  - A 30-50 mm stock cable leaves 10-30 mm of slack to stow outside the edge.
- **U.FL:**
  - Over: nothing near either receptacle is taller than it (1.25 mm) within 2 mm. Tallest: J2's U13 1.20, J3's
    U17 1.00.
  - Under J2: the ESC battery lead on P1 (3.2 mm) lies under FC D6 (1.11). At 5 mm that leaves 0.69 mm, and it needs
    1.38 (0.69 bow plus 0.69 for the board pushed down during mating, ASSUME). It passes from 5.69 mm.
  - Under J3: 4.10 mm free.
- **Tested on three broken copies at an 8 mm gap; each FAILs only its own check:**
  - ESC L1 model 3.5 x taller: gap FAIL, -0.10 mm under FC C9 / C10 / C11.
  - ESC H2 moved 0.2 mm: holes FAIL, 0.200 mm against the 0.05 tolerance.
  - A 1206 placed 4 mm from FC J3 on the top side: ufl FAIL, 1.80 against 1.25.
- **Assumptions still to measure:**
  - the mated SHR plug's stand-out (2.0 mm ASSUME) and the SH wire O.D. (0.8 ASSUME);
  - the ENVELOPE heights (the R1 shunt is the one that matters: it is under FC J2's zone);
  - the battery and motor wire gauges.

**ESC thermal models, re-run unchanged:**
- `model/esc_thermal.py` and `model/esc_worst.py` give results byte-identical to the stored JSON. esc_worst PASSes:
  - 4S at maximum RDS(on): Tj 108.5 °C continuous, 109.2 °C burst, against the 110 °C limit;
  - 2S: 108.1 °C continuous, 109.2 °C burst;
  - dead time: 123 ns against 200 ns.
- **Do they hold for esc2/hr's routed copper? Not on the model's own copper input.** The model assumes
  R_COPPER = 1.5 mΩ per motor (2 oz outer). `study/fit/esc_thermal_sens.py` (output `esc_thermal_sens.out`)
  estimates the routed board from esc_current's via counts, the 61 µm inner and 35 µm outer copper, and plane
  spreading. Two inputs are ASSUME: the 0.3 mm via drills and the 4 mm phase-pour length.

  | Per motor | mΩ |
  |---|---|
  | R1 shunt (carries 4 i) | 1.00 |
  | battery entry vias | 0.28 |
  | VBAT and GND planes | 0.83 |
  | FET terminal vias | 0.45 |
  | two phases | 0.79 |
  | **Total at 20 °C** | **3.35** |
  | **Total at 100 °C** | **4.40** |

  - esc_worst passes only up to 2.03 mΩ. With 4.40 mΩ it FAILs: 4S 114.1 / 113.9 °C, 2S 112.2 / 113.2 °C.
  - The shunt alone takes two thirds of the model's copper budget, and the model never counted it.
- **What saves it is the split, not the copper.** The model's fixed board heat is 4.33 W: VTX PA, radios, FC MCU
  and buck, which now sit on the FC.
  - With 4.40 mΩ, esc_worst passes up to 3.50 W of fixed heat on the ESC.
  - With an ESC-only 1.0 W (ASSUME: its buck, 3V3_ESC LDO and four F421s), it passes at Tj 97.9 °C.
  - It still passes at 96.6 °C with the ESC's top face fully shadowed by the FC: one 46.1 mm face is about the
    model's two 32 mm faces.
  - The board has 3 x the model's copper mass, so bursts are slower than modelled.
- **Verdict:** the esc_worst PASS still stands for BC46-ESC, but for a different reason than the model states.
  - The model's R_COPPER is exceeded about 2 to 3 x.
  - The margin now comes from the FC loads leaving the board.
  - The model's board inputs are still the 32 mm all-in-one's: R_COPPER, FIXED, A_BOARD and C_BOARD. They need an
    ESC-board revision before release, with the ESC fixed heat taken from power_budget's ESC loads. That is a model
    change, not made here; thresholds unchanged.

### ESC thermal model, BC46-ESC board inputs (22 Dec 2026)

**What changed:**
- `model/esc_thermal.py` and `model/esc_worst.py` follow `BC46_PART` (or `gen/board_part`), as `gen/bc46.py` does.
  - `aio` stays the default, and its results are byte-identical to before (checked with cmp).
  - `esc` writes `model/esc_thermal_result_esc.json` and `model/esc_worst_result_esc.json`.
  - `fc` is refused: that board has no ESC.
- Only the board inputs change. The loss model, the FET data and the 110 °C gate do not.
- The esc inputs were measured on `gens/esc2/hr`:

| Input | All-in-one | BC46-ESC | Basis |
|---|---|---|---|
| R_COPPER per motor | 1.5 mΩ (ASSUME) | **4.30 mΩ** at 100 °C | sum below |
| Cooled area | 2 faces, 32 x 32 mm | **1 face, 46.1 x 46.1 mm** (2125 mm²) | ASSUME the top face gets no air under the FC |
| Heat capacity | 6.23 J/K, solid copper | **10.97 J/K** | 6 layers, measured coverage F 76, In1 80, In2 74, In3 74, In4 80, B 64 % |
| R_SPREAD | 12 °C/W | **16.5 °C/W** | RthJC 7.5 + spreading 4.5, doubled for 1 oz outer (ASSUME; no credit for inner planes) |
| Fixed board heat | 4.33 W (FC + VTX + radios) | **0.60 W** | the ESC's own loads, from power_budget and power_sim |

**R_COPPER per motor, 4.30 mΩ.** Battery-path items carry all four motors' current, 4 i, so they count 4 times.
Copper is taken at 100 °C.

| Item | mΩ |
|---|---|
| R1 shunt | 1.00 |
| Entry vias: 53 x 0.3 mm VBAT, 40 x 0.2 mm GND (the smallest GND drill) | 0.48 |
| Plane spreading: VBAT on In3 + In4, GND on In1 + In2, coverage applied, half plane from r 2 mm to the nearest FET at 19.2 mm | 1.39 |
| FET terminal vias: 8 x 0.3 mm VBAT, 5 x 0.4 mm GND | 0.59 |
| Two phases: 21 x 0.3 mm stitch vias each, plus the F ‖ B pour, 3.10 mm wide over 3.11 mm | 0.85 |

**Fixed heat, 0.60 W:**
- 4 x AT32F421 at 60 mA: 0.20 W;
- U4 LDO: 0.10 W;
- the ESC buck at light load (efficiency 0.70, ASSUME): 0.13 W;
- four gate supplies at VBAT 16.8 V x power_sim's 2.6 mA: 0.18 W.

**Result: `BC46_PART=esc` esc_worst PASS.**

| Case | Steady board | Steady Tj | Burst Tj | Max continuous at 110 °C |
|---|---|---|---|---|
| 4S, maximum RDS(on) (10 A / 15 A for 4 s) | 85.2 °C | 98.1 °C | 98.1 °C | 10.75 A (rating 10) |
| 2S, maximum RDS(on) at 4.5 V (8.5 A / 11 A for 4 s) | 83.4 °C | 96.3 °C | 97.5 °C | 9.25 A (rating 8.5) |
| 4S typical | 78.3 °C | 89.1 °C | 88.8 °C | 11.75 A |

- Dead time 123 ns against 200 ns: PASS.
- Margin: 11.9 °C at 4S, against the all-in-one's 1.5 °C. It comes from the 3.7 W of FC loads leaving the board.
  The copper (2.9 x the old R_COPPER), the shadowed top face and the 1 oz spreading all go against it.
- Flight time constant 52 s (was 30 s): a 4 s burst barely moves the board.
- **The verdicts above supersede the sensitivity run** (`study/fit/esc_thermal_sens.py`), which used a 4 mm
  phase length and full-coverage planes.
- **Still assumptions, bench to replace:**
  - R_WIRES 12 °C/W and the flight air coefficient h 60 W/m²K, unchanged;
  - the shadowed-top-face choice;
  - the 1 oz R_SPREAD scaling;
  - the light-load buck efficiency.

### Phase 1-2 status, 22 Dec 2026

| Board | Best | Opens | DRC | Gates |
|---|---|---|---|---|
| FC | gens/fc8/rw (fc8: RF template, study/FAB_FACTS.md) | 12 | 0 | rf_feed PASS with 1 owner waiver (VTX_PAOUT coplanar) |
| ESC | gens/esc2/hr | 21 | 0 | esc_current PASS (61 um inner) |

Windowed rip-up (tools/ripup_window.py): fc7 15 -> 12 (2 of 46 kept), fc8 14 -> 12 (1 of 47), esc2 21 -> 21 (0 of 42).
Both boards are over the plan's 10-open limit, so the scripted passes stop here. GUI push-and-shove lists:
study/FC8_FIX_LIST.md (1 via, 1 clear run, 10 blocked) and study/ESC2_FIX_LIST.md (1 via, 1 clear run, 19 blocked).
FC NRST's via lands on U8 pin 7 (via-in-pad, needs POFV or an escape). Phase 3 (fiducials, stack-up, DFA, panels)
waits for the final copper.

### Phase 1 again: negotiated-congestion router, 22 Dec 2026

`tools/nego.py` (driver), `nego_extract.py`, `nego.c`, `nego_apply.py`: PathFinder-style routing on a 0.05 mm grid. All
movable signal tracks negotiate at once (shared cells get dearer each round) instead of one net at a time. Fixed: locked
templates, power, planes, RF, HSE, USB, GND. Rails 3V3 / 3V3_VTX / 3V3_RF / 3V3_ESC: only their 0.10 to 0.15 mm tracks move, wide ones stay.
KiCad DRC decides; no rule or gate changed. `nego_diff.py` proves what was left alone.

| Board | Before | After | DRC errors | Gates |
|---|---|---|---|---|
| FC `gens/fc8/ng_final` | 12 | 1 | 0 | rf_feed PASS (1 waiver, coplanar 30 %), placement_local, model_parity, bf_config PASS |
| ESC `gens/esc2/ng_final` | 21 | 4 | 0 | esc_current PASS 52 / 52 (GND burst 61.9 A; VBAT burst 63.5 A, was 66.6) |

What is left is walled in by protected copper (NEGO_DIAG=1 names the wall):
- FC NRST: U8 pin 7 between HSE_OUT (hand-routed only) and CURR_ADC.
- ESC E1_HB: the E1_VDRV template at (33.10, 33.20). E4_PH_B: the E4_HOB template at (9.1, 16.8).
- ESC E2_LB, E2_LC: no via site by U21 pins 2 / 3, the E2_VDRV template at x 31.70 is in the way.

Kelvin: INA186 U1 pin 4 (VBAT_IN) now has its own line to a tap at (21.50, 37.65), inside R1's inner edge
(gens/esc2/kelvin.json). Pin 5 (VBAT) is only tied to the nearest VBAT copper: every spot at R1's other inner edge is
taken by the VBAT via field. Current reading will have a scale error until one field via moves. No gate checks this.
E1_DSHOT leaves U18 through a 0.10 mm gap at y 36.378 (pad 0.103 mm, via hole 0.253 mm).

Not passing on these boards, none caused by the new routing:
- rf_isolation: FAIL (2) on the FC, the same on fc7 and fc8/rw. It looks for the ESC FETs (SiZ340DT) on the FC board, so
  since the split nothing checks FET-to-gyro / FET-to-radio distance across the two boards.
- check_dfa: FAIL. fab_finish.py (fiducials, JLC rules, FC Q1 silk) has not been run on ng_final; ESC R94 is 0.46 mm from the edge.
- check_programming: FAIL, 26 of 37 reached. 10 test pads missing, plus FC NRST while it is open.
ERC errors 0 on both; split_parity PASS.

### Phase 1, owner-approved edits of four protected traces, 22 Dec 2026

Owner OK: E1_VDRV, E2_VDRV, E4_HOB (ESC) and HSE_OUT (FC), on copies. `tools/nego_surgery.py` + the spec files record every edit.

| Board | Before | After | DRC errors | Gates |
|---|---|---|---|---|
| FC `gens/fc8/ng_zero` (`surgery.json`) | 1 | **0** | 0 | rf_feed (1 waiver), placement_local, model_parity, bf_config PASS |
| ESC `gens/esc2/ng_one` (`surgery.json`, `surgery3.json`) | 4 | **1** | 0 | esc_current PASS 52 / 52 (GND burst 61.9 A, VBAT burst 62.8 A), placement_local PASS |

Both: ERC 0, split_parity PASS. Still failing as before: rf_isolation (FETs on the other board), check_programming (10 pads), check_dfa (fab_finish.py not run).
- HSE_OUT: 10.1 -> 7.8 mm, 2 -> 3 vias; from U8.6 on In2 (next to the In1 GND plane) to Y1.3. It crosses HSE_IN (In3) once at (16.31, 17.75);
  NRST runs beside it on In2 with a 0.20 mm gap for about 0.9 mm. **Approved by the owner, 23 Dec 2026**: study/HSE_OUT_REVIEW.svg.
- E1_VDRV 18.9 -> 19.2 mm, E2_VDRV 17.9 -> 17.6 mm: only the bootstrap-diode feeds moved; capacitor to driver pin 4 is untouched.
- E4_PH_B is connected (U25.15 straight to C149.2). **E4_HOB is the last open** (U25.16 to R133.1); its old copper is gone on this copy.
  It fits between C149's pads at y 16.625, but no legal via site exists past them (about 0.03 mm short: VBAT via (6.54, 16.54),
  PH_A via (7.25, 16.25), PH_B track y 17.15). Checked on paper with tools/legal_sites.py: E4_PH_B 0.095 mm lower (y 17.245) gives 25 legal
  sites near (7.2, 16.8). E4_PH_B was not in the owner's OK, so it has not moved.

### Phase 1 done: both boards at 0 opens, 22 Dec 2026

Owner OK: E4_PH_B 0.095 mm lower on a copy (`gens/esc2/surgery4.json`, relocked by `surgery5.json`).
**ESC `gens/esc2/ng_zero`: 0 opens, 0 DRC errors** (full severity: only the 199 listed library notices), parity 0, ERC 0. esc_current PASS 52 / 52
(GND burst 61.9 A, VBAT burst 62.8 A), placement_local PASS, split_parity PASS. Only E4_PH_B, E4_HOB and E4_VB_B changed.
E4_HOB: 3.9 mm, 2 vias, between C149's pads (other gate traces 2.3 to 4.2 mm).
**FC `gens/fc8/ng_zero`: 0 opens, 0 DRC errors**; HSE_OUT owner review was still pending (approved 23 Dec 2026).
Next: 10 missing test pads (they change the routing, so before fab_finish.py), then fiducials / JLC rules / silk, check_dfa, panel, fab package.

### Test pads added: fc9 and esc3, 22 Dec 2026

Owner OK: the 10 pads check_programming.py asked for, P44 to P53, now in gen/bc46.py (schematic, netlist and board). Spots from
`tools/pad_sites.py`; `tools/add_parts.py` put them on the routed fc8 / esc2 boards; `tools/nego.py` joined them.
Current boards: **FC `gens/fc9/ng_tp`, ESC `gens/esc3/ng_tp`**. Both 0 opens, 0 DRC errors, ERC 0.

| Gate | FC | ESC |
|---|---|---|
| programming | PASS 37 / 37 (both boards together) | |
| esc_current | n/a | PASS 52 / 52, GND burst 61.9 A, VBAT burst 63.3 A |
| rf_feed | PASS, 1 waiver | n/a |
| placement_local, model_parity, bf_config | PASS | PASS |
| split_parity | PASS | PASS |
| rf_isolation | PASS, 9 of 9, run with the ESC board as second argument (corrected 23 Dec: the earlier FAIL was a one-board run) | n/a |
| check_dfa | not run: fab_finish.py comes first (done below) | not run (done below) |

No old part, locked trace, RF or crystal copper moved. Pads need silk labels in the finishing step.

### Assembly finishing: `gens/fc9/fin` and `gens/esc3/fin`, 22 Dec 2026

Owner OK ("Do the finishing", R94 included). One command per board, repeatable, always on a copy:
`sh tools/finish_board.sh fc9 ng_tp fin` and `sh tools/finish_board.sh esc3 ng_tp fin gens/esc3/r94.json`.

- **Fiducials:** 3 per face, an L with an 800 mm2 triangle; board-only, locked, out of the BOM and position file. Pours refilled.
- **JLC rules + stack-up:** appended / written by `fab_finish.py`. Both boards are clean under the old rules file as well as the
  new one, so the added rules hide nothing.
- **R94 (ESC):** moved 0.15 mm up with its via and trace. Courtyard to edge 0.41 -> 0.56 mm (JLC: 0.5).
- **`check_dfa.py` tightened:** it measured from the outside of the Edge.Cuts line, 0.05 mm too kind. The 0.46 mm quoted for R94
  was really 0.41. The corrected check still FAILs the old board (ng_tp) and passes the new one.
- **Silk:** `tools/silk_labels.py` labels every wire and test pad at JLC's minimum (1.0 mm high, 0.15 mm stroke), with the board
  name and forward arrow. The generator's own silk stage uses 0.8 mm text, which JLC's rule rejects. BAT+ / BAT- keep 1.5 mm more
  distance from the other battery pad than from their own. Q1's pin-1 dot moved off R8's pad; D5's 0.5 mm "1" went to the Fab layer.

| Gate | FC fin | ESC fin |
|---|---|---|
| check_dfa | **PASS 4 / 4** (first time) | **PASS 4 / 4** (first time) |
| DRC, every severity | 0 opens; library notes; the known U7 pin 5 parity note | 0 opens; library notes |
| ERC, programming 37 / 37, placement_local, model_parity, bf_config, split_parity | PASS | PASS |
| esc_current | n/a | PASS 52 / 52, GND burst 61.9 A |
| rf_feed | PASS, 1 waiver | n/a |
| rf_isolation | PASS, 9 of 9, run with the ESC board as second argument (corrected 23 Dec: the earlier FAIL was a one-board run) | n/a |

No net changed on the FC; on the ESC only R94's two. Not in gen/bc46.py: R94's 0.15 mm (in `gens/esc3/r94.json`).
Next: panel, `check_dfa --panel`, fab package, check_stack and the ESC thermal model on these files.

### J4 faces the wrong way on both 46 mm boards (found 23 Dec 2026)
- The mouth of an SM08B-SRSS-TB is on the MP-tab side; the solder tails are at the back (STEP model and side renders). With the
  tails 4.3 mm (FC) and 8.4 mm (ESC) from the left edge and the tabs further in, **both mouths face the middle of the board**.
- "How it is built" and the first-run J4 cable notes in "Stack fit" above say the entries face the left edge: wrong. `loop/check_stack.py` j4_geom() has the same mistake, so its
  J4 cable rows, and the 6.61 mm minimum gap that rests on them, have to be worked out again.
- Effect: the electrical link is right. The plug has to go in from the middle of the board and its wires run over the parts: on the
  ESC the 7 mm in front of the mouth is empty; on the FC eleven small parts sit there (C50 nearest, D2 the tallest group).
- Fix for the next revision: turn J4 by 180 degrees on the FC; on the ESC move it to the front edge, because at the left edge the
  plug would lie on motor 4's wires. The smaller boards are being laid out that way from the start.

### Fixed 46 mm pair `gens/fc10/fin` + `gens/esc5/fin`, and a rules-file flaw (23 Dec 2026)
Comparison with the 40 mm pair and the all-in-one: `study/BEST_BOARD.md`. fc9/fin and esc3/fin are unchanged.
- **esc5 = esc3 + VBAT patch and 5 vias (esc4) + a sense line for the INA186** (tap via 25.55, 38.081; 3 field vias dropped; E1_FBA re-routed).
- **fc10 = fc9 + a land under U7**, 3V3_VTX re-routed round it. No locked item lost, HSE untouched.
- **Codex's open items:** U7 land real, fixed. INA186 tap real, fixed. U11 IO2 / IO3 on 3V3: no change; on the "IQ" part QE is fixed at 1 and
  /HOLD is off, and Betaflight uses plain SPI. To check in bring-up: that `USE_FLASH_W25Q128FV` alone enables Betaflight's SPI flash driver.
- **What three gates cover:** check_model_parity, check_bf_config and check_split read `gen/bc46.py`, not a board. `tools/board_vs_source.py`
  ties a board to it; run it with them. Both boards PASS (595 and 658 pads).
- **`gen/jlc_rules.kicad_dru` flaw:** its non-plated-hole rules used `!A.isPlated()`, true for SMD pads too, and lowered hole to copper from 0.25 to
  0.20 mm. Now `A.Pad_Type == 'NPTH, mechanical'` and 0.25 mm. fc9, esc3 and esc4 are clean under the corrected file. The copies fc10 and
  esc5 had pours refilled at 0.20 mm round the screw and USB holes; refilled again, 0 errors.
- **`tools/fab_finish.py`:** fiducials now keep clear of whole courtyards, and silk past the board edge is trimmed.
- All gates run again on the final files: PASS (rf_feed with the owner's waiver). Stack check PASS with 10 mm standoffs, not 8 mm.
- **J4 and the stack, settled:** `loop/check_stack.py` now reads the mouth direction correctly and tests itself against the STEP model. Minimum gap 8.09 mm,
  not 6.61. This replaces the line above that says j4_geom() is wrong. Details: `study/STACK_FIT_V2.md`.
- **Panels:** throw away any made before 23 Dec 2026 (break-off holes went through live copper). `check_dfa.py --panel` now always
  checks the panel, with its own DRC. The 40 mm panels were made with the corrected holes and had that DRC: 0 errors.

### Release pair: fc10 + esc5 (23 Dec 2026)
Owner: "Yes, replace fc9 and esc3 with fc10 and esc5". **Current boards: FC `gens/fc10/fin`, ESC `gens/esc5/fin`.** Older "current boards" lines above no
longer apply. Standoffs: 10 mm M3 (owner, 23 Dec). Package, panels and every gate were made again from these files: all PASS. Record: `study/RELEASE_r1.md`; files: `release/`. Panel order files (Gerbers, parts list, placement file): `release/*-panel/`, made by
`tools/panel_package.py`, checked by `loop/check_panel_package.py`.
