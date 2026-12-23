# BC45 stage 5: routing (started 12 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


## 1. Power copper comes first

Board C never carried more than about 2 A. BC45's ESCs are rated 10 A continuous and 15 A for 4 s (owner,
stage 3). The battery path therefore carries about 40 A continuous, and 60 A for 4 s.

**IPC-2221 copper width at a 20 °C rise** (`I = k·ΔT^0.44·A^0.725`; k = 0.048 external, 0.024 internal):

| Current | 2 oz outer | 1 oz outer | 2 oz inner | 1 oz inner | 0.5 oz inner |
|---|---|---|---|---|---|
| 10 A (one ESC, one phase) | 2.4 mm | 4.7 mm | 6.2 mm | 12.3 mm | 24.6 mm |
| 20 A (two ESCs, one side) | 6.1 mm | 12.3 mm | 16.0 mm | 32.0 mm | 63.9 mm |
| 40 A (whole battery path) | 16.0 mm | 32.0 mm | 41.6 mm | 83.2 mm | 166 mm |

IPC-2221's internal-layer rule is known to be conservative for wide planes (IPC-2152 shows inner planes run as
cool as outer copper or cooler). The `esc_current` gate uses IPC-2221 as PLAN.md states.

**Vias.** JLC hole plating averages 18 µm, so a 0.3 mm via carries about 1-2 A. A 10 A terminal needs 6-10 vias.

**Pads (SiZ340DT, `Vishay_PowerPAIR-3x3_SiZ340DT`).**
- VIN (VBAT) pads run along one edge and GND pads along the opposite edge. The switch node (PH) is a
  2.45 × 1.04 mm pad between them.
- In the ESC column the transistors are 3.7 mm apart. One transistor's GND edge faces the next one's VBAT edge
  across 0.47 mm.
- So on the bottom layer, VBAT and GND can only leave each transistor sideways, as alternating fingers toward
  the board edge. No continuous VBAT or GND bus fits on the outer copper there; the battery and ground
  distribution has to run on inner planes, reached through via arrays in the fingers.
- The phase path is short and local: vias from the PH copper straight up to the motor pad about 2 mm above
  it, both outer layers.

**Consequence.** The bulk VBAT and GND currents need two solid inner planes, one VBAT and one GND, at a
weight that carries 20 A per side.
- On 4 layers that uses both inner layers. Signals then have only the two outer layers, which are also the
  component layers: 69% and 50% covered by courtyards.
- On 6 layers there are two inner signal layers as well.

## 2. JLC stack-up options and prices

JLC capabilities, read 12 Dec 2026 (jlcpcb.com/capabilities/pcb-capabilities):
- Multilayer outer copper: 1 or 2 oz. Inner copper: 0.5 oz (default), 1 oz or 2 oz.
- 2 oz multilayer minimum track / space is 0.15 / 0.15 mm, the same as this board's rules.
- Via minimum is 0.15 / 0.25 mm, with a surcharge under a 0.3 mm drill. The 0.3 / 0.6 mm power vias are fine.

Instant quote, 5 boards, 40 × 40 mm, FR-4 1.6 mm, fabrication only, before coupons, 12 Dec 2026
(copper weights are outer / inner):

| Layers | 1 oz / 0.5 oz | 2 oz / 0.5 oz | 2 oz / 1 oz | 2 oz / 2 oz |
|---|---|---|---|---|
| 4 | $8.00 | $41.70 | $58.31 | $75.38 |
| 6 | $32.00 | $65.70 | $82.31 | $99.38 |

## 3. Decision (owner, 12 Dec 2026): 6 layers, 2 oz copper on every layer

$99.38 for 5 boards (fabrication, before coupons). This skips PLAN.md's "4 layers first" step, on the analysis
above.

| Layer | Use | Copper |
|---|---|---|
| F.Cu | parts, signals, local power pours | 2 oz |
| In1.Cu | solid GND plane, the RF reference under both radio feeds | 2 oz |
| In2.Cu | signals | 2 oz |
| In3.Cu | signals | 2 oz |
| In4.Cu | VBAT plane: battery to the four ESC columns | 2 oz |
| B.Cu | parts (ESC power stages), signals, local power pours | 2 oz |

At 2 oz the multilayer minimum track / space is 0.15 / 0.15 mm (JLC), unchanged from the board rules.

## 4. Finding: the 40 × 40 placement leaves no room for the power vias (12 Dec 2026)

Every power connection needs through vias. On a standard 6-layer board a via goes through all layers, so each
via spot must be clear of other nets' pads on *both* outer layers.

Legal via spots on the stage 4 placement: 0.3 / 0.45 mm vias, 0.15 mm clearance, packed on a 0.05 mm grid.
`scratchpad/s5/viafield.py` counts them; ~1.9 A per via is the IPC-2221 external estimate for an 18 µm barrel.

| Connection | Current needed | Legal via spots | Carries about |
|---|---|---|---|
| Battery GND pad P2 and around it, into In1 | 40 A (60 A for 4 s) | 14 | 27 A |
| Shunt R1 VBAT pad and its body, into In4 | 40 A | 13 | 25 A |
| One FET (Q4) VBAT pads and around them, into In4 | 10 A (15 A for 4 s) | 4 in the pads, 10 around | 8–19 A |
| One FET (Q4) GND pads, into In1 | 10 A (15 A for 4 s) | **1** | 2 A |
| Motor-phase strip beside a FET column (B to F) | 10 A (15 A) | 15–20 | 28–38 A |

**Why.**
- The FETs are on the bottom, and the top side above them holds L1, C10, J3, U6 and about 25 passives.
- The bottom under the battery pads holds ESC MCU U18 and its passives.
- There is nowhere else for U18 to go. A search of the bottom side for a free 6.4 × 6.4 mm spot found none,
  even with every small passive ignored (outside the hole keepouts and the strips reserved for power).
- Top coverage is 80% and bottom 61%. Reserving the power via fields (top above each FET's VBAT and GND pads,
  bottom phase strips, both sides at the battery entry) takes about 450 mm². That leaves 82% packing, against
  the 70% the stage 4 placer reached at 40 × 40.

**Options checked (JLC instant quote, 6 layers, 2 oz, 5 boards, 12 Dec 2026):**

| Option | Fab price | Effect |
|---|---|---|
| 45 × 45 mm board, same 30.5 mm M3 mount | $99.63 (+$0.25) | +27% area (2025 mm²). Room for the reserved power fields at about the stage 4 packing. |
| 50 × 50 mm | $100.01 | +56% area |
| HDI blind vias (6 layers) | $157.63 1-step, $257.87 2-step (quoted at 1 oz) | Laser microvias are 0.075–0.125 mm, about 1 A each: too small for 10–15 A per terminal. |
| Stay 40 × 40 and re-floorplan | $99.38 | Needs U18 moved, but no bottom spot exists. Likely fails. |
| Lower the ESC rating | $99.38 | Doesn't help: one FET has a single legal GND via. |

## 5. Decision (owner, 12 Dec 2026): grow to 45 × 45 mm, same 30.5 mm M3 mount

Re-floorplan:
- The ESC columns move out to the new edges (cells 1 and 2 x + 5; cells 3 and 4 mirrored about the new centre).
- The flight controller and radio centre moves by (+2.5, +2.5).
- The power via fields are reserved before any part is placed: the top side over each FET's VBAT and GND
  pads, the bottom phase strips between FETs and motor pads, and the bottom under the battery GND pad and the
  shunt's VBAT pad.

## 6. Power copper at 45 × 45 (gate `esc_current`, loop/check_esc_current.py)

The generator now reserves the via fields and phase strips before placing parts (gen/bc45.py POWER_KEEPOUT,
POWER_ZONES, VIA_FIELDS; gen/pcb_build.py power_copper).
- Placement: all 418 parts placed; placement_local PASS (164 checked); rf_isolation PASS.
- KiCad DRC before routing: 0 errors.
- Via fields, 0.3 / 0.45 mm vias (filled and capped):
  - battery VBAT 56, battery GND 40;
  - per FET: VBAT 9–11, GND 3–5;
  - per phase strip: 18–20; one via in each low-side gate pad.

**Gate method.**
- IPC-2221 width or area for the owner's rating: 10 A continuous at a 20 °C rise, and 15 A for 4 s at 40 °C,
  treated as steady state.
- The battery path carries 40 A / 60 A.
- 2 oz on every layer. A via counts as its 18 µm barrel, rated as outer copper: about 1.9 A at 20 °C for a
  0.3 mm drill.
- Planes: copper crossing each circle around the entry field. Each layer is rated outer or inner. Each FET
  terminal draws 1/3 of its ESC's current.
- This replaces PLAN's "20 A, 2 oz outer", written before the owner's re-rating and before the power moved to
  inner planes. Flagged for owner review.

**First result, on the placed board:**

| Check | Result |
|---|---|
| FET VBAT terminals (9–11 vias) | PASS, 17–21 A continuous |
| Phase B-to-F stitching (18–20 vias) | PASS |
| Phase pour on B.Cu, 1 mm out from the FET pad | PASS, 3.1 mm: 12.2 A continuous / 16.5 A burst |
| Battery entry vias | PASS: VBAT 109 A / 148 A, GND 102 A / 138 A |
| GND planes spreading | PASS: 50 A / 68 A at the worst circle |
| **VBAT plane spreading** | **FAIL**: In4 alone carries 23 A at 4 mm from the entry. It reaches 40 A only at 10–14 mm and 60 A at 14 mm, so a second VBAT layer is needed near the entry. |
| **FET GND terminals (3–5 vias)** | **FAIL**: 5.8–9.6 A continuous vs 10 A. On B.Cu the low-side source leads are boxed in by the switch pad, the next FET's VBAT leads (0.47 mm away), the low-side gate pad and the high-side gate resistor of the next row. Through vias in and beside the three 0.45 mm leads are all that fit. |

## 7. Routing, run 1: own router (gen/route_grid.py, 6 layers: F, In2, In3, B signals; In1 GND, In4 VBAT)

- Router changes for 6 layers: signal and plane layers come from the board, and power pours load as fixed
  copper of their net.
- Result after 4626 s:
  - 1348 tracks, 177 vias, 3841 rip-ups.
  - **140 nets still have islands, about 470 unrouted connections.** These span the rails (3V3 36,
    V5 28, 3V3_ESC 27), GND 92, every ESC's phase, hall and feedback nets, and most short signals. The rip-up
    count points to congestion rather than a few blocked pads.
- The placed board is saved as scratchpad s5/placed_filled.kicad_pcb.

Next, as PLAN stage 5 allows: Freerouting on the same placed board.

## 8. Routing runs 2–4 (12 Dec 2026)

- **Freerouting, Board C classes** (Power and Rail on outer layers only): best 336 unrouted at pass 12, then no
  progress for 7 passes; one pass took 56 min. Stopped after 2.5 h.
- **Class fix** for 6 layers with 2 oz inner copper, IPC-2221 inner at 20 °C:
  - Rail may route inside at 0.3 mm (1.1 A; rails ≤ 0.5 A).
  - Power may route inside at 1.0 mm (2.7 A; V5 worst case 2.5 A, model/power_tree.py).
  - Both routers use these rules (pcb_build.py dsn layer_rule, route_grid.py net_class).
  - Phase-strip vias pulled back to 0.425 mm copper-to-edge.
- **Freerouting with the new classes:** 372 unrouted after fan-out, 329 after pass 1, and pass 1 took 26 min.
  15 passes would take about 6.5 h. Stopped.
- **Own router with the new classes:** round 1 matched run 1 (80 nets queued at 960 done) at half the speed.
  At 2043 s the process was stopped by hand (correction: not a memory failure). The owner moved BC45 to the
  46 mm line in another session and that session stopped this 45 mm run so two routers would not share 8 GB.

**Conclusion: the board is too dense for either router at 0.15 / 0.15 mm lines and 0.45 / 0.25 mm vias.** That
spacing is JLC's 2 oz minimum. Every run stalls at about 330–470 unrouted connections, spread over GND
fan-out, every rail, and all four ESCs.

Lever with the most effect: **1 oz outer layers**, which allow 0.10 / 0.10 mm lines (JLC multilayer 1 oz minimum
0.09). Keep 2 oz inner for the VBAT and GND planes. JLC quote, 6 layers, 1 oz outer / 2 oz inner, 45 × 45, 5 boards:
**$65.83**, vs $99.63 at 2 oz throughout.

Phase copper at 1 oz outer: the B.Cu and F.Cu phase blocks (3.1 mm each) carry about 7.3 A each at a 20 °C rise.
Together they carry 14.6 A continuous and about 20 A at a 40 °C rise, so `esc_current` would still pass there.

## 9. Decision (owner, 12 Dec 2026): 1 oz outer, 2 oz inner

Rules from JLC's multilayer minimums:
- Outer layers (1 oz): 0.10 mm tracks and 0.10 mm clearance.
- Inner layers (2 oz): 0.15 mm tracks and 0.15 mm clearance, unchanged.
- In1 GND and In4 VBAT stay 2 oz.

## 10. 46 × 46 mm line: routing with 1 oz outer copper (12 Dec 2026, owner: this line owns BC45)

Source: Codex's 46 mm candidates (`candidates/46-0-v6` placed reference, `candidates/routing/` trials), all
committed in f9b0b4f. The 45 mm `cad/` line above is no longer worked on.

Changes:
- `candidates/routing/base1oz`: Default class 0.10 / 0.10 mm; Power and Rail stay 0.16 mm; `BC45.kicad_dru` holds
  inner layers at 0.15 mm (2 oz). The router gets 0.11 mm outer (`OUTER=0.11`), keeping a 0.01 mm margin.
- `loop/check_esc_current.py`: copper rated per layer, 1 oz outer / 2 oz inner (`BC45_OUTER_OZ=2` reproduces the
  old numbers). The phase pour is F.Cu and B.Cu in parallel (both carry the pour; the stitch check covers the
  vias between them).
- `gen/route_grid.py`: Power and Rail copper claims 0.16 mm on the outer layers (`BIG=0.16`), since KiCad uses
  the larger class clearance of two items. Without it a pass lost 157 of 259 new tracks to clearance pruning.
- `loop/prune_delta.py`: drops every connected piece of new copper a DRC violation touches; parent copper is
  never touched. The pruned board must pass DRC on its own.

| Trial | From | Unconnected | Clearance / shorts | Dangling vias | esc_current (1 oz outer) |
|---|---|---|---|---|---|
| cap | r1 (Codex) | 253 | 0 / 0 | 8 | 52/52 PASS (worst phase pour 14.5 A / 10 A) |
| oz1 → oz1p (pruned) | cap | 230 → 243 | 37 → 0 / 0 | 6 | 52/52 PASS |
| oz2 → oz2p (pruned) | oz1p | 230 → 236 | 9 → 0 / 0 | 6 | 52/52 PASS |

**Best: `candidates/routing/oz2p`, 236 unconnected, clean.** Passes now close only 7–10 each.

Where the 236 are:
- ESC cells: 113, about 28 per cell, the same pattern in all four tiled cells. U18 (MCU) to U19 (gate driver)
  gate signals LA/LB/LC/HA/HB/HC; phase net to the driver phase pins and bootstrap caps (Power class, 0.3 mm
  floor, does not fit between driver pins); NRST, VDDA, BOOT0, NTC, CUR, feedback dividers.
- Other signals 75; rails (3V3, V5, 3V3_ESC, 3V3_RF) 24; GND 13; VBAT 11.

Next: route one ESC cell properly (a cell-local pass, or a small U18/U19 placement change so the gate pins face
each other) and copy it to the other three by the cell transform. Then FC and rails.

## 10. Fork: BC45 (owner, 12 Dec 2026)

- BC42 moved to another session on a 46 × 46 mm line. This 45 × 45 mm design continues as **BC45** in bc45/,
  copied from commit 9f0a7b4, with every BC42 name inside changed to BC45.
- Note on section 8: the own router's 2043 s stop was not a memory kill. The other session stopped it, with the
  owner's approval.
- BC45 rebuilt from its own generator:
  - 418 parts placed; rf_isolation PASS; placement_local PASS (164 checked).
  - DRC 0 errors before routing, 499 connections to route.
  - esc_current at 1 oz outer: phase pours, stitching, battery entry and GND planes pass.
  - Still failing: the 12 FET GND terminals (3–5 vias) and the VBAT plane near the shunt (In4 alone, 23 A at
    4.2 mm).

## 11. BC45 routing run 1, and rail islands on In3

**Run 1:** own router with 1 oz outer rules (0.10 mm outside, 0.15 mm inside), 3 rounds, 4 h 44 min.
- Nets with islands after each round: 135, then 129, then 137.
- After applying the routes: 348 unconnected, 88 clearance and 14 hole-clearance violations.
- Of the 348 unconnected, 124 are rails (3V3 35, 3V3_ESC 25, V5 24, 3V3_VTX 22, 3V3_RF 18) and 24 are GND.
- The gaps spread over the whole board, densest in the flight-controller centre and the ESC 3/4 side.
- The finer outer rules barely helped (141 to about 130 nets).

**Change: rails as copper islands on In3** (gen/bc45.py RAIL_POURS, pcb_build.py rail_pours):
- Each rail's pads are grouped where they lie within 6 mm of each other.
- Each group of 2 or more pads gets a rectangular pour 1 mm beyond it. Smaller pours win overlaps.
- Result: 14 islands, the largest a 848 mm² 3V3 base over the FC centre.
- Router: other nets' tracks keep out of the islands, but their vias may pass, and KiCad clears a hole around
  each.
- The router also saves its result after every round now, and takes `--rounds`.
- Run 2 uses 2 rounds.

## 12. Run 2 (rail islands) and via in pad

- **Run 2** (rail islands on In3, round 1 only, 2 h): 143 nets with islands left, against 135 for run 1. The
  islands did not help. The rail pads still needed a via to reach In3, and the router could not place one beside
  a crowded pad. GND accounted for 89 of the 421 islands. I stopped the run after round 1.
- **Why the pads had no via:** a check of the 325 rail and GND pads left without a fan-out via found:
  - 265 have another part's pad within 0.375 mm of the pad centre;
  - 52 have a via already nearby;
  - 6 are blocked by their own part's pads.
  Mostly 0201 and 0402 passives, plus the FET GND pins and the QFN pins. The placement is that dense.
- **Change: via in pad first.** pcb_build.py `fanout()` now tries a 0.45 / 0.25 mm via at each plane or rail pad's
  centre before trying a stub beside it. The via-in-pad has to meet the same clearances as a stub via:
  - 0.25 mm hole clearance and copper clearance to every other net;
  - 0.25 mm hole-to-hole;
  - outside no-via areas, mounting holes and the board edge.
- **Fab requirement:** via in pad means epoxy-filled and capped vias (VIPPO). These are already required for the FET
  power via fields, and JLC charges $0 extra for them at 6 layers.
- **Result:** 146 vias in pads plus 75 stub vias, against 158 stub vias before. 244 pads are still left to the
  router (from 311). DRC is 0 before routing. esc_current is unchanged.
- **Run 3** (this build, 2 rounds) has started.

## 13. Root-cause check (13 Dec 2026): why routing stalls at about 130 nets

Run 3 was stopped. Instead of more routing runs, I measured the board and ran one isolation test.

1. **Board density is not the cause.**
   - Courtyards cover 63 % of F and 48 % of B (56 % overall).
   - IPC-2221 §3.6.2 density feasibility: 70 % is level A, the easiest of its three levels.
   - Wiring demand: about 2 900 mm of non-plane connections (minimum spanning tree). That is well inside what
     In2, In3 and the free outer area can hold.
2. **The 3V3_RF rail cannot connect even on an empty board.**
   - Test: route only 3V3, 3V3_ESC, 3V3_VTX, 3V3_RF and V5, with no other net routed (router `--only`).
   - Result: 17.6 min. Four rails connect; 3V3_RF is left with 7 islands.
   - The pads left alone are the SX1281 (U17), its TCXO (Y5), C86 and C88 at y 1.5–7.5 mm, plus one ESP32 pin and
     C20.
   - The SX1281 sits inside ESC 2's area (ESC 2 parts span x 26–43, y 0.8–21.5). There it is boxed in by:
     - the F and B power pours and keepouts;
     - the FET via fields;
     - a 3V3_ESC island on In3.
   - So this is a floorplan fault, not congestion. It is also a poor place for a 2.4 GHz radio next to a 10 A
     switching stage, even though rf_isolation passes.
3. **The four ESC cells are not copies.**
   - Fitting each cell onto cell 1 by the best rotation or mirror leaves pads 7.8–9.1 mm off.
   - The router therefore solves four different 45-part power layouts. In the other session's 46 mm trials, 113 of
     236 unconnected items sat in the ESC cells.
   - Commercial 4-in-1 ESCs lay out and route one channel, then repeat it.
4. **Net classes are wider than the currents need.**
   - Currents (model/power_budget_result.json): 3V3 total 0.33 A, V5 worst 0.93 A.
   - Present classes:
     - rails: 0.3 mm on every layer, with 0.6 / 0.3 mm vias;
     - V5: 0.5 mm outer and 1.0 mm on inner layers.
   - IPC-2221 at 10 °C rise:
     - 0.15 mm carries about 0.6 A outer at 1 oz and 0.5 A inner at 2 oz;
     - 0.3 mm carries about 1.0 A outer at 1 oz.
   - Rails are the largest failing class: 124 of the 348 unconnected after run 1.
5. **The router is too slow to iterate on.**
   - The grid router rebuilds full-board cost maps for every connection and searches in Python: minutes per rail net,
     2–5 h per pass.
   - It routes nets one at a time with rip-up, which depends on net order. The literature prefers negotiated
     congestion (PathFinder) for dense escape routing.
   - Freerouting never had a fair test: 264 fixed vias sat inside its edge keepout (section 8).

**Proposed order of fixes:**
- (a) Floorplan: make the four ESC cells rotated copies about the board centre, and move the SX1281 and TCXO out of
  ESC 2 into the FC/RF zone. This changes stage 4, so it needs owner sign-off.
- (b) Size the rail and V5 classes from the power budget.
- (c) Route one ESC cell, copy it to the other three, then autoroute only the FC centre.

## 14. Placement rework (owner approved, 13 Dec 2026)

**ESC cells as copies.**
- Each ESC is a block of 47 parts in one order (bc45.py `_ESC_BLOCK`). The power stage (24 parts: VDRV 47R and
  Zener, FD6288Q and its VDRV caps, gate resistors, bootstrap diodes and caps, the three SiZ340DT, their 100 nF
  50 V caps and one 10 uF bulk cap) is one template, gen/esc_band.json.
- How the copies relate:
  - ESC 2 = ESC 1 moved 12.2 mm to the front;
  - ESC 4 = ESC 1 turned 180° about the board centre;
  - ESC 3 = ESC 2 turned 180°.
  - No mirror image is used, because a mirror would swap pinouts.
- Result: 96 template parts sit at their copy positions with 0.000 mm error. Route one power stage and the other
  three can be copied.
- The hand-placed core (ESC_PATTERN) is unchanged. The other six template parts were moved so that all four
  copies clear the mounting holes, the power keepouts and pours, the fixed parts (through-hole parts block the
  other side around their plated pads, as the builder does) and each other.
- Not in the template:
  - The back-EMF dividers had been auto-placed beside the MCU, outside the 12.2 mm band, so a copy would land on
    the next cell's driver. They stay with the MCU group (MCU, 11 passives, NTC, dividers), which is placed per
    cell.
  - One bulk cap had no spot that works in all four copies, so it is placed per cell too.

**Radio supply (section 13).**
- ESC 2's MCU stays in the front strip. It moved 0.3 mm inward, to (31.0, 7.3). The area under the USB-C is
  blocked by the shell legs and pegs.
- A bottom-side via landing (`SX_VIA_LANDING`, x 28.2–30.9, y 0.3–3.75) stays free of auto-placed parts under C86,
  C88 and the TCXO Y5. 3V3_RF now has two vias there, at (29.4, 1.73) and (29.4, 2.91).
- C128 (ESC 3 VDDA) and C144 (ESC 4 NRST) were placed by hand to pass placement_local. C144 took test pad P41's
  spot; the test pad is placed elsewhere.

**Track classes (section 13 item 4).**
- Rails take the signal rules: 0.10 mm outer, 0.15 mm inner, 0.45 / 0.25 mm vias, Rail net class at the outer
  rule.
- V5, LDO_IN and VBUS: 0.3 mm outer and 0.6 mm inner. Board C's rule; IPC-2221 gives 1.0 A and 1.36 A, and V5's
  worst case is 0.93 A.
- The Power class keeps 0.15 mm clearance outside, in the router as in KiCad. Before this, the router held
  0.10 mm, one source of run 1's clearance errors.
- The In3 rail islands are dropped.

**Gates on the new placement:**
- ERC 0; DRC 0 errors, 499 to route.
- rf_isolation PASS; placement_local PASS (164).
- esc_current: the same 13 known failures (12 FET GND terminals, VBAT plane near the shunt).

**Routing tests on the new placement (13 Dec 2026).**
- Rails only, empty board: all five connect (3V3, 3V3_ESC, 3V3_VTX, 3V3_RF, V5) in 30 s. Two router or fan-out
  faults showed up and were fixed:
  - **Router:** one unreachable island made it drop the whole net. It now sets that island aside, routes the
    rest, and names the island.
  - **Fan-out:** a GND via 0.86 mm from the G473's VDD pin 35 plugged that pin's only exit. Fan-out vias now keep
    0.8 mm from other nets' pins on 16+ pad ICs, on both sides. This costs 60 fan-out vias (154 now, 298 pads left
    to the router).
- Phase nets route as signal width in the router: the motor current runs in the pours, and the routed links only
  reach the driver PH pin, the bootstrap cap and the BEMF divider.
- **ESC 1 alone** (38 E1_ nets, empty board, 1 round, 5 min): 14 nets left with an island.
  - ESC 1's MCU U18 (30.4, 41.3, bottom) is walled in by the battery-entry keepout, buck U2's thermal vias, H4
    and the board edge. Most of its pins cannot escape.
  - The power stage itself (gate drive in the 2.3 mm strip of ESC_PATTERN) also leaves GL_B, HO_A, VB_B, VDRV and
    PH_B unrouted when routed together.

## 15. Hand-routing the power stage as a copied template: tried, does not pay (13 Dec 2026)

**Method.**
- Routed the 19 power-stage nets of ESC 1 (gate drive, bootstrap, phase links, VDRV) once, against every
  obstacle of all four cells mapped into cell 1's frame.
- Routing stayed inside the cell window and off F.Cu, so any result would be legal in every copy.

**Results.**

| Test | Result |
|---|---|
| ESC 1 alone, own surroundings, no template | 17 of 19 route. Left: the PH_B link to divider R58 (MCU group) and HOC. |
| Template with vias, all four surroundings | 10 of 19 fail. A through via lands on top-side pads (FC, ELRS, VTX) in some copy; almost no via spot is free in all four. |
| Template on B.Cu only, without the GL nets (GL must change layer) | 10 of 16 route. HO_A/B/C, LO_A, PH_C, VB_B need a crossing; three half-bridges of gate drive are not planar on one layer. |
| Those 10 B-only nets frozen, rest of ESC 1 routed freely | 7 nets fail (from 2). The frozen copper blocks the per-cell solutions. |

**Conclusion.**
- With this cell pattern, only the placement can be a copy. The power-stage routing needs each cell's own via
  sites. Copied routing would first need a pattern redesigned to be routable with vias in spots that are free in
  all four cells.
- The builder is unchanged: no template copper was added.
- Kept: the router fixes (skips unreachable islands, phase links at signal width) and the fan-out escape rule.

## 16. ESC 1 MCU moved; congestion history in the router (14 Dec 2026)

**Placement.**
- **ESC 1's MCU:** `_MOVE45` hint (23.1, 32.85, B); the builder settled it at (23.35, 32.85).
  - It sits in the bottom centre, below its 3V3_ESC regulator U4, and replaces the boxed-in corner at
    (30.4, 41.3).
- **First try, (23.0, 32.4), failed:** the 6.3 mm courtyard did not fit between ESC 1's VBAT bulk cap C109 and
  ESC 3's C139 (5.2 mm apart). The builder pushed the MCU to y 34.15, where its bottom pin row faced the battery
  via field.
- **C109 moved:** ESC 1's bulk cap (template offset 46, 10 uF 50 V) now sits in the MCU's old corner,
  (30.0, 42.4, B). It is on the planes; the battery-pad electrolytic is the main bulk.
- **VBAT entry via field:** a 1.2 mm gap in the top row (x 23.5-24.7) for a via at the MCU's DShot pin (pin 27),
  the only connected pin in the row the field faces apart from BOOT0, which is outside the field.
  - Entry vias: 54, 103.6 A against 40 A.

**Checks.**
- ERC 0; parity 0; DRC 0 violations, 499 unconnected.
- rf_isolation PASS; placement_local 164 PASS.
- esc_current: same 13 FAIL (12 FET GND terminals, VBAT plane).
  - VBAT plane spreading: 28.9 A. The board before this section scored 24.9 A; an intermediate build scored
    29.9 A.

**Router.**
- **Congestion history (`ROUTE_HIST`, default 4; 0 = off).** Each time a net has to rip up others, the cells
  along its contested path get dearer for every net (+4 per hit within 3 grid cells, ceiling 80). This is the
  history term of PathFinder (section 13).
- **`--max-expand N`** is now read from the command line (default 400 000).

ESC 1 on its own (38 nets, empty board, rounds as listed):

| Run | Nets with islands left |
|---|---|
| Old MCU spot, no history (section 15) | 14 (2 rounds) |
| MCU at (23.25, 34.15), no history | 8 (2 rounds) |
| Final MCU spot, no history | 11 (2 rounds) |
| Final MCU spot, history | 4 (2 rounds), 8 (3 rounds) |
| Same, `--max-expand 1500000` | 6 (3 rounds, 3x slower) |
| Same, ESC MCU pins routed first (reverted) | 7 (3 rounds) |

- Results vary run to run by about 4 nets.
- Every remaining failure is at the MCU: DShot, the LA/LB/LC gate inputs, the back-EMF divider links, and NRST.
- Each of these routes on its own; together they exhaust the 10-rip-up cap per net.
- DShot fails even alone, and the field gap did not cure it.
  - Any via below pin 27 lands in the F.Cu VBAT pour at the shunt, whose top edge is y 35.8, so the gap cannot
    help.
  - DShot needs a drawn escape: a B.Cu stub down and sideways to a via outside the pour.
  - Revert the gap (back to 57 entry vias) when that escape is drawn.
- Next: draw the MCU escape (pin stubs and vias) as fixed copper, the same way the fan-out does for planes.

## 17. Drawn QFN escapes for the ESC MCUs (14 Dec 2026)

**Builder (`fanout`, `QFN_ESCAPE = ["AT32F421K8U7"]`).**
- Every signal pin of the ESC MCUs gets a 0.15 mm stub straight out of its row to its own 0.45/0.25 mm via.
  - Staggered: the near row is 0.3 mm past the pad end, the far row 0.85 mm, so far stubs pass between near vias.
  - The escapes are placed before any other fan-out via.
  - Checks: copper 0.15 mm, hole-to-copper 0.25 mm (+0.05), holes, no-via areas and the edge. Pours fill around
    the vias.
- A placement keepout ring, 1.25 mm wide around each MCU's pin rows on both sides, keeps auto-placed parts off
  the via spots. Hinted parts stay.
- **Fix found on the way:** a through-hole part now blocks the other side with all its far-side pad copper, not
  only its plated holes.
  - U2's 4.5 x 3 mm bottom thermal pad had let R49 sit 0.075 mm from it, a new DRC clearance error.

**Escape counts.**

| Build | Pins with a drawn escape |
|---|---|
| No ring | 25 of 76 |
| Ring | 43 |
| Ring, escapes before the other fan-out | 54 (22 blocked, mostly by hinted parts) |

- On ESC 1's MCU, the OSD chip U13 (top side) blocks two pins.
- DShot is blocked by the hole clearance to the field vias.

**Checks (ring build).**
- ERC 0; parity 0; DRC 0 violations, 499 unconnected.
- rf_isolation PASS; placement_local 164 PASS.
- esc_current: same 13 FAIL; VBAT plane 29.3 A.

**Cost of the ring.** Placement spread out. The median anchor distance went from 3.13 to 4.53 mm, and ESC 1's
back-EMF dividers (R55-R63) now sit about 14 mm from their MCU.

**ESC 1 on its own (38 nets, 3 rounds).**
- 8 nets with islands left (DShot, FBB, GL_B, HB, HOC, PH_B, VBAT, VB_C), in 29 min.
- Before the escapes: 4-8 nets, in about 11 min.
- The failures moved from the MCU's pins to the far dividers (R58-R60) and the driver side. No net gain.

**Reading.** At this density each local fix moves the congestion rather than removing it.

## 18. Freerouting, given a fair test (14 Dec 2026)

**DSN export fixes (`pcb_build.py dsn`).**
- **Edge keepout strip:** 0.30 mm (KiCad's copper-to-edge rule), not 0.35. Only 5 fixed vias touched the old
  strip.
- **Fixed copper protected:** the builder's copper is exported as `(type protect)`, so Freerouting routes around
  it instead of ripping it up. That is 850 items: fan-out, QFN escapes and power via fields.
- **Vias grown by `VIA_GROW` = 0.10 mm:** Freerouting keeps copper clearance only, but KiCad also checks 0.25 mm
  from a drilled hole to other copper. `merge()` shrinks the vias back; the round trip was checked on 994 vias.

**Run 1** (current placement with escapes, 10 passes, 6 threads, 5 h 25 min).
- Fan-out: 1015 of 1380 SMD pins.
- Unrouted connections by pass:
  - 338 after fan-out;
  - 230 / 220 / 199 / 203 / 192 / 178 at passes 1-6;
  - no gain after pass 6 (passes 8-10 took 50-60 min each);
  - 171 after the optimizer.
- **Merged into KiCad** (the merge no longer widens rails to 0.3 mm; they route as signals since section 14):
  - DRC 199 violations, all hole_clearance (vias); 155 unconnected items on 91 nets;
  - rf_isolation PASS, placement_local PASS;
  - esc_current: same 13 FAIL; VBAT plane 27.5 A (the routed board's vias cut In4).

Where the 155 unconnected items sit:
- 65 on FC and other nets; 22 on rails (V5 18);
- 67 in the ESC cells: ESC 1 16, ESC 2 20, ESC 3 18, ESC 4 13;
- 1 on GND.

**Comparison.**
- Earlier Freerouting runs on this board: 329-336 unrouted.
- Own grid router, round 1 on the pre-escape placement: 186 nets with islands left.
- Freerouting now leaves about half as many nets, and copper clearance is clean.

**Run 2:** grown vias, 7 passes, to remove the hole errors.

**Run 2** (every via grown 0.10 mm, 7 passes, 2 h 51 min): worse.
- Fan-out 943 pins; 237 unrouted after the optimizer.
- The grown 0.45 / 0.30 power via fields, 0.6 mm apart, clashed with each other: 1034 fixed-item violations,
  which made the fields solid to the router.

**Run 1's 199 hole errors, by cause:**
- 149 involve vias Freerouting placed (71 distinct vias): 79 against tracks, 26 against pads, 22 against fixed
  vias, 17 against each other, 5 against through holes.
- 50 are new tracks passing the builder's fixed vias.

**Run 3:** only the 0.45 / 0.25 signal via grows; the power via fields and 0.6 mm vias keep their true size.

## 19. BC46: 46 x 46 mm (owner, 14 Dec 2026)

**Owner decisions.**
- "46 x 46 should be our goal."
- This design moved from bc45/ (frozen, 45 mm) to **bc46/**, as board **BC46**. Codex's BC42 / BC42-HD (also
  46 x 46) stay in bc42/: read only for this line.
- Local routing tools only.
- Resize first; decide on a quadrant re-floorplan afterwards (see REFERENCE_LAYOUTS.md).

**Resize (gen/bc46.py, `_m46`).**
- Same 30.5 mm M3 mount, centred: holes at 7.75 / 38.25.
- Per axis, every hint drawn in the 45 mm frame maps as follows:
  - inside the hole square, +0.5 mm, so nothing moves relative to the holes;
  - outside it, a 7.25 to 7.75 mm stretch (x 1.069), so edges stay edges.
- The slope is at least 1, so gaps only grow. The map is symmetric about the centre.
- The band transform keeps its 45 mm frame (`W45_ = 45.0`).
- The literal rects `SX_VIA_LANDING` and the DShot field gap go through `_m46`.
- All 160 hints follow the map exactly.

**Checks on the placed board.**
- ERC 0; parity 0; 418 parts; DRC 0 violations, 499 unconnected.
- rf_isolation PASS; placement_local 164 PASS; model_parity PASS; bf_config 34 defines PASS.
- esc_current: same 13 FAIL (12 FET GND terminals, VBAT plane); VBAT plane 29.3 A (45 mm: 28.9 A).
  Battery entry: VBAT 101.7 A, GND 97.2 A.
- Geometry:
  - holes exact; J1 flush to the front edge (0.02 mm);
  - motor pads 1.595 mm from the side edges, as before;
  - ESC template: the 23 shared power-stage parts are exact copies in all four cells (0.000 mm). ESC 1's bulk cap
    C109 was moved by hand on purpose (section 16).
- QFN escapes: 55 of 76 pins. Fan-out: 95 vias in pad, 64 stub vias.
- The ring pushes ESC 1's back-EMF dividers about 14-15 mm from U18 (median anchor distance 4.24 mm).

**Freerouting run (BC46 1):** protected builder copper, 0.30 mm edge strip, grown 0.45 / 0.25 signal via, 7 passes.
- Loaded with 198 fixed-item clashes (45 mm runs: 258-270).
- Freerouting fan-out: 1017 of 1380 pins (45 mm run 1: 1015).

**Small-via variant (owner OK, 14 Dec 2026): 0.35 / 0.20 mm signal vias, `bc46/cad_v35/`.**
- **One setting:** `SIGNAL_VIA` in gen/bc46.py (env `BC46_SIGNAL_VIA="0.35,0.20"`) reaches every tool:
  - netlist.json `signal_via`, then the project rules (Default and Rail class via, `min_via_diameter` 0.35,
    `min_through_hole_diameter` 0.20);
  - the via-in-pad fan-out, the QFN escapes and route_in.json (route_grid `VIAS["s"]`);
  - the DSN grow: `sig_grow()` = drill + 0.30 - dia, so 150 um, drawn as 0.50 mm;
  - the merge shrink.
- The default build is unchanged (0.45 / 0.25).
- **JLC:** via-to-track is 0.254 mm, and its help pages describe 0.35 mm on a 0.20 mm hole as the preferred
  minimum. The 0.25 mm hole-to-copper rule stays. Under it the small via gains only:
  - track to via: 0.35 mm centre to copper instead of 0.375;
  - via to via: 0.525 mm pitch instead of 0.60.
- **Checks on the placed variant:**
  - ERC 0; parity 0; DRC 0 violations, 499 unconnected;
  - rf_isolation PASS; placement_local 164 PASS;
  - esc_current: same 13 FAIL; VBAT plane 29.4 A.
- Fan-out: 97 vias in pad (standard: 95), 62 stub vias. QFN escapes: 56 of 76 (standard: 55).
- Its Freerouting input is exported (scratchpad s5/fr46v35); it runs after the standard BC46 run, on the same
  settings, for a like-for-like count.

**Freerouting BC46 run 1 result (standard 0.45 / 0.25 vias, 7 passes, 1 h 20 min).**
- Fan-out 1017 / 1380 pins. After pass 7: 232 unrouted, 198 violations (all of them fixed-item clashes it was
  loaded with). After the optimizer: 228 unrouted.
- After `merge`: 264 vias shrunk back; 12 narrowed VBAT segments restored to class width.
- KiCad DRC: **213 unconnected, 129 hole_clearance, 0 copper clearance.**
  - The hole errors are 62 pad-to-via, 60 track-to-via, 6 via-to-via and 1 PTH-to-track. Most are new tracks
    passing a fixed builder via (power field and in-pad vias are not grown), with a few new vias by pads.
  - Opens by net: V5 21, VBAT 8, LDO_IN 6, every phase net 3 (driver SW pin, bootstrap cap, BEMF divider), then
    FC signals at 1-3 each; 132 nets in all.
- Fewer passes than the 45 mm run 1 (10 passes, 155 unconnected), so the counts are not like for like.
- Merged board kept at scratchpad s5/fr46/merged/. Next: route_grid `--repair` reroutes the 181 nets named in DRC.

**Freerouting BC46 run 2: small-via variant (0.35 / 0.20), same settings, 7 passes, 1 h 4 min.**
- Pass 7: 215 unrouted (standard: 232). Optimizer: 202 incomplete. Violations 194 loaded, none new.
- After `merge` (342 vias shrunk back): **187 unconnected on 102 nets, 88 hole_clearance, 0 copper clearance.**

| Board | Unconnected | Nets open | hole_clearance | ESC / rails / FC opens |
|---|---|---|---|---|
| BC46, 0.45 / 0.25 | 213 | 132 | 129 | 81 / 44 / 88 |
| BC46, 0.35 / 0.20 | **187** | **102** | **88** | 70 / 52 / 65 |

- The small via is 12 % fewer opens, 23 % fewer open nets and 32 % fewer hole errors, for the same hole rule.
- Merged board kept at scratchpad s5/fr46v35/merged/ and in cad_v35/.

**Owner decision (14 Dec 2026): small vias.** BC46's signal and rail via is now 0.35 / 0.20 mm by default
(`SIGNAL_VIA` in gen/bc46.py). The routed small-via board is the working copy in `cad/`; the standard-via board
is kept as `cad_v45/` for the record. The standard-board repair run was stopped unfinished at 700 nets, 610 rip-ups,
with pads it could not reach at all (U8 3V3, ESC 1 3V3 caps and BEMF resistors). Before ordering: confirm the
0.20 mm drill with JLC (its capability table lists 0.45 mm as the multilayer via minimum; its help pages call
0.35 / 0.20 the preferred minimum).
