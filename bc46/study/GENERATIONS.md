# BC46 generations (from 14 Dec 2026)

Screen: tools/gen_run.sh, Freerouting 2.6.0 with `-mp 4`, the optimizer off, the via grown by `sig_grow()` and no
hole-clearance flag. The baseline G0 goes through the same harness. Results are filled in from each `gens/<id>/result.json`.

| Gen | Change | Pass-4 unrouted | Unconnected | Hole errors | esc_current | Verdict |
|---|---|---|---|---|---|---|
| G0 | today's board (6 layers, 0.35 / 0.20); routed at 0.10 inner, see finding | 228 (passes 255 / 244 / 226 / 228) | 209 on 120 nets | 82 hole | FAIL (13), VBAT 29.4 A | baseline; the same board gave 212 at pass 4 in the earlier run, so run-to-run spread is about ±16 |
| G1 | 1 oz inner, 0.10 inner rules | 225 (253 / 240 / 206 / 225) | 189 on 103 nets | 95 hole | FAIL (13), VBAT **17.8 A** | same routing as G0 within spread (G0 was already routed at 0.10 inside); the current gate is worse. Refuted as a routing gain |
| G2 | 8 layers (F / GND / s / s / VBAT / s / GND / B); routed at 0.10 inner | 207 (232 / 232 / 207 / 207) | 189 on 104 nets | 58 hole | FAIL (13), VBAT 29.4 A, GND planes 183.7 A | refuted: -21 vs G0, near the ±16 spread; 90 min wall |
| G4 | G0 with the inner rule enforced (true 2 oz: DRU in mm, DSN layer_rule 0.15) | 232 (258 / 253 / 233 / 232) | 214 on 124 nets | 68 hole (DRU enforced; no clearance or width errors) | FAIL (13), VBAT 29.4 A | **honest baseline**: same as G0 within spread |
| G3 | measurement: no analog VTX or OSD (75 parts, 42 nets removed; 343 left); routed at 0.10 inner | 159 (152 / 160 / 139 / 159) | 124 on 74 nets | 56 hole | FAIL (13), VBAT 31.4 A | the analog block costs about a quarter of the congestion (-53 to -69 vs G0). Even without it, 159 remain. Gates failing only because of the removal: rf_isolation FAIL (4, the VTX pairs), bf_config FAIL (RTC6705 / MAX7456 pins). placement_local FAIL (1): C2 4.6 mm from U6 after the refs shifted |

## Process changes queued for Generation 2 (from research/OPENDRONE_PROCESS.md, R1)
These change the routing process, not the board. They are kept out of Generation 1 so its stack-up comparison
stays like for like.

1. **Hole-clearance flag:** `--router.hole_clearance_um=250`. Confirmed present in our Freerouting 2.6.0 binary
   (strings: "Ignoring router.hole_clearance_um ..."). Test it in place of the via grow, against the 88 hole errors.
2. **NOROUTE class:** GND, VBAT and the 12 phase nets go to a NOROUTE class (`--router.autorouter.ignore_net_classes`);
   pours and fan-out close them.
3. **Non-destructive passes:** protect the existing copper, import only new items, prune only the new items DRC flags,
   repeat the cleanup until it deletes nothing, and add escape vias for pads with none.
4. **Guarded via repair:**
   - nudge a via at most 0.25 mm;
   - relocate plane-tap vias at most 0.8 mm;
   - declutter redundant vias;
   - delete the cheapest offender.

   Each change is kept only if the unconnected count does not rise.
5. **Expectation from the reference:**
   - OpenAIO ran one bounded Freerouting pass (141 to 117 opens after power copper, then 59 after Freerouting and
     escape vias);
   - the rest was hand-routed in many sessions.

   So the scripted finish of Generation 2 is the main work, not more passes.

## Finding, 14 Dec 2026: the 2 oz inner rule was never enforced
- **Cause.** KiCad 10 ignores a `.kicad_dru` constraint value written without units. `pcb_build.write_project`
  wrote `(min 0.15)`.
  - Proof, scratchpad drutest2: a test board's 0.10 mm inner track is flagged by `(min 0.5mm)` (rule "w") and
    not by `(min 0.5)`.
- **Also missing from the router.** The DSN export left the inner rule out, so Freerouting routed In2 / In3 at
  0.10 / 0.10. On the routed G0 board, inner tracks are 0.10 wide at a minimum 0.102 mm gap.
- **True DRC of the routed board** (`cad/`, small vias, the DRU fixed with mm units, scratchpad drutest):
  - **110 clearance, 199 track_width, 70 hole_clearance**, 187 unconnected;
  - previously reported: 88 hole_clearance only.
- **Fix** (bc46/gen/pcb_build.py): `INNER_RULE = 0.15`.
  - The DRU now writes `mm`.
  - The DSN adds `(layer_rule InX.Cu (rule (width 150) (clearance 150)))` to the kicad_default and Rail classes on
    every inner signal layer.
- **What it means for Generation 1:**
  - G0, G2 and G3 were routed at 0.10 inner. Their counts hold as routing measurements of 0.10 inner rules, which
    is a 1 oz inner board in practice. They do not hold as legal 2 oz boards.
  - G1 is the only board whose rules match its copper.
  - **G4** = G0 with the fixed rules (true 2 oz inner) is the honest baseline. It is running.
- The same unitless rule exists in Codex's bc42 rule files (read only here; reported to the owner, not edited).

- Harness fix, 14 Dec 2026: gate verdicts are read from each gate's final 'name: PASS/FAIL' line. Before, any 'PASS' text counted, which turned G3's rf FAIL (4) into PASS. g0, g1 and g3 were re-scored; g2 and g4 are re-scored when they finish.

## Generation 1 verdict (14 Dec 2026): the gate failed, owner decides next
- **Gate:** a generation below 100 at pass 4. Best is G3 at 159, a content cut. Stack-up changes moved nothing
  beyond the ±16 spread:
  - 1 oz inner (G1): 225;
  - 8 layers (G2): 207;
  - legal 2 oz (G4): 232;
  - against G0's 228.
- **What the numbers say:** every variant leaves Freerouting's fan-out at 991-1017 of 1380 SMD pins. About 370
  pins (27 %) never get an escape. Extra layers and thinner inner rules cannot help a pin that cannot leave its
  pad. The limit is at the parts (pin density and via room around the ICs), not in the channels between them.
- **Real-world match:** R1 found that OpenAIO closed its board with scripted escape vias plus hand routing,
  after one bounded Freerouting pass (141 to 59).
- **Options for the owner:**
  - (a) fan-out first: diagnose and fix the unescaped pins (local placement, escape-via passes);
  - (b) the OpenAIO process on the current board: NOROUTE big nets, the hole-clearance flag, guarded via
    clean-up, hand-finish;
  - (c) scope: drop the analog VTX and OSD for about 25 % less congestion.

## Generation 2: fix the pins first (owner, 14 Dec 2026)
- **Audit** (`tools/escape_audit.py` on the routed G4 board, via room measured on the placed board):
  - **251 stranded pads** on 137 parts, meaning no track, via or zone reaches them.
  - **172 have room for a 0.35 / 0.20 via** within 1.2 mm, so the router gave up on them.
  - **79 have none**, so these are spacing problems.
  - Worst parts: U8 G473 25 (14 with no room), the FD6288Q drivers 31 together, U16 ESP32-C3 11, U17 SX1281 9
    (7 with no room).
- **Root cause of the no-room pads.** Through vias block both faces, yet 26-43 % of each fine-pitch IC's escape
  zone (box + 1.2 mm) is covered by pads on the other side:
  - U17 SX1281 (F) sits 0.4 mm off U20 AT32 (B);
  - U8 G473 has 12 B-side test pads (P20-P31) plus R7 / C2 / Q2 / R3 under it;
  - the B-side FD6288Q drivers have caps and inductors above them.

| Gen | Change | Hypothesis |
|---|---|---|
| G5 | G4 plus a pre-drawn stub-and-via escape for each of the 251 stranded pads (`gen/escape_pads.json`; fanout generalised to listed pads) | the 172 pads with room get out, so fewer stranded and fewer unrouted |
| G6 | G4 plus whole-IC escapes and escape rings for G473, FD6288Q, ESP32-C3, SX1281 (as on the AT32s) | same, at the cost of passives pushed out by the rings |
| G7 | escape shadows: nothing on the opposite side under fine-pitch ICs; test pads moved off U8; U17 moved off U20 (agent) | the 79 no-room pads get room |

### Results G5 and G6 (screen: -mp 4; stranded counts from tools/escape_audit.py on each routed board)

| Gen | Pass-4 unrouted (per pass) | Unconnected / nets | Stranded (no room) | DRC | Verdict |
|---|---|---|---|---|---|
| G4 baseline | 232 (258 / 253 / 233 / 232) | 214 / 124 | 251 (79) | 68 hole | |
| G5 listed-pad escapes | 220 (264 / 248 / 229 / 220) | 199 / 122 | 214 (72) | 72 hole | small gain (-37 stranded, -15 unconnected): only 43 of the 251 listed pads got an escape; for 195 the builder's escape check found no legal spot |
| G6 whole-IC escapes and rings | 253 (245 / 244 / 234 / 253) | 214 / 121 | 228 (79) | 95 hole, **2 clearance**; 1 DRC error placed | refuted: the rings pushed passives away (anchor median 5.66 mm vs 4.24) |

- **Lesson.** A stub-and-via escape needs room: a via spot clear of every other pad, via and stub, with 0.25 mm to
  holes. Around these ICs the room is not there, so escapes drawn by the builder cannot fix the problem on their
  own. Clearing the opposite side under the ICs (G7) is the test that addresses the cause.

### Result G7: escape shadows (agent; gens/g7/REPORT.md, EDITS.diff)
- **Edit.** Step "1d" in place() reserves the opposite side under each fine-pitch IC (pad box + 0.6 mm) for auto-placed
  parts; the test pads P20-P31 then leave U8 by themselves.
  - U17 and U20 could not be separated: all four U20 spots tried hit fixed ESC-cell parts, J1 or H2.
- **Coverage of the escape zones:**
  - U8 25 to 12 %, U16 47 to 35 %, U25 30 to 10 %;
  - the other FD6288Q drivers stay at 37-45 %, because the ESC cells are fixed template copies.
- **Routing:**
  - pass 4: 225 (vs 232);
  - unconnected 206 (vs 214);
  - stranded 243 (vs 251); no-room 55 (vs 79).
- **Cost:**
  - hole_clearance 94 (vs 68), plus 1 clearance error;
  - placement_local FAIL (1): C77 is 7.4 mm from U16;
  - **VBAT plane 18.8 A (vs 29.4 A)**: the moved parts' vias cut In4.
- **Verdict: refuted.** Within the run spread, and it breaks two gates.

## Where Generation 2 leaves us (14 Dec 2026)

| Lever | Best pass-4 vs 232 | Effect |
|---|---|---|
| 1 oz inner, 8 layers, legal 2 oz (G1, G2, G4) | 207-232 | none beyond the ±16 spread |
| Builder escapes (G5, G6) | 220 / 253 | small or worse; no legal via spots |
| Escape shadows (G7) | 225 | small; costs gates |
| Drop analog VTX and OSD (G3) | 159 | -25 %, a product change |

**Diagnosis**, from the audits and coverage data:
- Parts sit on both faces, and every via is a through via. So each IC's escape vias must miss copper on both faces.
- The fixed template layouts are where the ESC cells and the RF cell are densest, and nothing placed by rule can
  move them.
- No placement nudge, escape pattern or extra layer gets around that.
- OpenAIO got around it with HDI microvias, which pass under the opposite face.

**What is left that could change the result:**
1. A **new floorplan for the ESC and RF cells**, in the reference style:
   - FETs on the perimeter;
   - driver and MCU each single-sided, with a clear opposite face;
   - the radio away from the ESC MCUs.

   This is large work: a new cell template and placement.
2. **HDI 1+N+1** (microvias F-In1 and In4-B): addresses exactly this failure, and costs more per board (quote
   needed).
3. **Content:** drop the analog VTX and OSD for 25 % less congestion. It does not finish the board alone.
4. **Hand-finish** the roughly 200 opens of today's board, in many sessions. This is what OpenAIO did after its
   bounded autoroute.

## Generation 3: redesign the cells (owner, 14 Dec 2026)
- **New gate tool** `tools/shadow_check.py` (placed board, about 5 s):
  - for each fine-pitch IC, the share of its escape zone (pad box + 1.2 mm) covered by opposite-face pads;
  - plus any overlap of opposite-face IC zones;
  - PASS at 10 % or less with no overlap.
- **G4 baseline: FAIL (19), worst 49.6 %.** 10 opposite-face IC pairs share via sites:
  U17 / U20, U11 / U24, U16 / U21, U14 / U23 and U25, U13 / U19 and U18, U15 / U22 and U23, U2 / U18 and U19,
  U1 / U18.
- **G7 (shadows for auto-placed parts only): FAIL (18).**
- `tools/floorplan_svg.py` draws both faces. The picture of G4 shows:
  - the ESC MCUs and drivers on B are spread under the centre, right below the FC, RF and VTX ICs on F;
  - the FETs sit in side-edge columns.
- **Two floorplan agents, placement-only loop** (about 6 min per build), judged by shadow_check plus every gate
  before any routing run:
  - **G8a "side bands":** each ESC's FETs, driver and MCU in a band along a side edge, on B, as one rigid template.
    F above the controller zones carries no fine-pitch IC; the F ICs go in the centre column.
  - **G8b "free assignment":** the power stages stay where they are. The ESC MCUs move next to their drivers.
    F ICs and RF groups move or change face, so that no zones overlap.

## Generation 3 results (15 Dec 2026, verified by me from result.json, stranded.json, drc.json)

| | G4 baseline | G8a side bands (build 12) | G8b free assignment (build 4) |
|---|---|---|---|
| shadow_check | FAIL (19), worst 49.6 % | **FAIL (2)**, worst 63.0 % (one clash: RTC6705 U14 over ESC 3 MCU U22) | FAIL (14), worst 21.1 % |
| Freerouting unrouted, passes 1-4 | 258, 253, 233, 232 | **235, 215, 198, 196** | not routed (rule: shadow fails 5 or fewer) |
| Fan-out | 1007 / 1380 | 1013 / 1380 | |
| Unconnected after merge | 214 | **179** | |
| Stranded pads | 251 | **206** | |
| hole_clearance | 68 | **119 (worse)** | |
| VBAT plane | 29.4 A | 29.9 A | 30.0 A |
| esc_current | FAIL (13) | FAIL (13) | FAIL (13) |
| placement_local | PASS | **FAIL (5)**: C20, C128, crystals Y4 / Y2 on B under their caps | FAIL (1): C144 |
| rf, parity, bf_config, ERC, placed DRC | PASS / 0 | PASS / 0 | PASS / 0 |
| Freerouting wall time | 51.9 min | 29.9 min | |

- **G8a hypothesis partly confirmed.** Pass-4 unrouted dropped by 36, more than twice the ±16 run-to-run
  spread. Unconnected and stranded both dropped by 35-45. Still far from the gate of below 100.
- **Fan-out barely moved** (1013 vs 1007). The gain shows in later passes, not first-pass escapes: clearing
  the shadows frees channels more than it frees fan-out sites.
- **The hole errors are all via-related** (57 track / via, 39 pad / via, 12 via / via). They come from the
  routing process, not the floorplan: Freerouting is not given the hole rule (R1 queued fix:
  `--router.hole_clearance_um`). More vias in a tighter centre column means more of them.
- **G8b refuted.** With the power stages fixed, the FC / RF / VTX zones need more area than the free centre
  strip. The power stages have to move, as G8a did.
- **Open costs of G8a, to fix before it can be the baseline:** placement_local FAIL (5); the buck switch
  pin is about 9 mm from L1, and C5 and the output caps are far from it.

## Generation 4 (owner, 15 Dec 2026): G8a floorplan, parts fixed, hole rule, 6 vs 8 layers

- **G9** = G8a + placement fixes (agent, 5 builds): placement_local PASS (was FAIL (5)), buck SW pin to L1
  1.27 mm (was about 9), shadow FAIL (2) unchanged, VBAT 29.5 A, every other gate as G8a. Only `gen/bc46.py`
  differs. Not fixed: buck FB divider R5 / R6 about 13.5 mm from the FB pin (no gate covers it); QFN escape
  vias with no legal spot 29 -> 32.
- **G8h** = G8a unchanged + `--router.hole_clearance_um=250` (harness option `FR_EXTRA`):

  | | G8a | G8h |
  |---|---|---|
  | Unrouted, passes 1-4 | 235, 215, 198, 196 | 304, 316, 283, 277 |
  | Fan-out | 1013 / 1380 | 886 / 1380 |
  | Freerouting pre-existing violations | 218 | 594 |
  | Unconnected / open nets | 179 / 102 | 239 / 138 |
  | hole_clearance | 119 | 1 |
  | Wall time | 30 min | 198 min |

  Hole errors are gone but 81 more nets stay unrouted. Likely a double count: signal vias are already drawn
  150 um larger in the DSN to stand in for the hole rule, and the override adds the rule on top (594
  pre-existing violations, mostly fixed vias). Control **G8n** = G8h with the growth off (`sig_grow()` 0),
  queued.
- **G9e** = G9 on 8 layers (`tools/make_8l.sh`), routed without the option so it compares with G2 and G8a.
- **G9 routed on 6 layers (no option):** unrouted 236, 238, 196, 210 (G8a 196 at pass 4, inside the ±16 spread);
  fan-out 1015; unconnected 180 / 110 nets (G8a 179 / 102); hole_clearance 127; 1 new clearance error (C7 pad 2
  BUCK_SW to a VBAT via, 0.115 against the Power class's 0.15, from the rotated buck). placement_local PASS, rf PASS,
  esc_current FAIL (13). Verdict: the part fixes cost no routing. Wall 205 min because three jobs shared the
  machine (builds took 20 min, not 5): wall times from this generation are not comparable.
- **G8n (option on, via growth off):** unrouted 278, 307, 287, 295; fan-out 939; unconnected 256 / 163 nets;
  hole_clearance 3, annular_width 14. Worse than G8h, so the double count is **refuted** as the cause.
  The real cause: Freerouting's hole rule is stricter than KiCad's. It flags 375 of the builder's fixed vias
  (e.g. E1_GL_C gate vias against VBAT field vias) that KiCad's DRC passes on the placed board (0 errors).
  It then routes around phantom keepouts. **Verdict: do not use `--router.hole_clearance_um`.** Route as
  G8a does and clear the hole errors after routing with a guarded via nudge (OpenAIO's `via_nudge`
  idea, written fresh), keeping a nudge only if KiCad DRC improves and the unconnected count does not rise.
- **G9e (G9 on 8 layers, no option):** unrouted 215, 206, 191, 188; fan-out 1024; unconnected 170 / 89 nets;
  hole_clearance 123; stranded pads 195 (G9 209), of which 16 have no via spot within 1.2 mm (G9 17;
  G4 79). VBAT 29.5 A, esc_current FAIL (13), placement_local and rf PASS. Wall 87 min.
  Against G9 on 6 layers: pass-4 -22 (just past the ±16 spread), unconnected -10, open nets -21.
  **Verdict: 8 layers is a small gain, not the fix.**

### Generation 4 verdict (15 Dec 2026)

| | G4 | G8a | G9 (6 L) | G9e (8 L) |
|---|---|---|---|---|
| Pass-4 unrouted | 232 | 196 | 210 | 188 |
| Unconnected / open nets | 214 / 124 | 179 / 102 | 180 / 110 | 170 / 89 |
| Stranded pads / with no via spot | 251 / 79 | 206 / 15 | 209 / 17 | 195 / 16 |
| placement_local | PASS | FAIL (5) | PASS | PASS |

- The gate (pass-4 below 100) is still far off. The autorouter-only path levels off at about 170-190 open.
- **What changed:** stranded pins now have room. Only 16-17 of about 200 have no via spot (79 in G4). G5's
  scripted escapes (pre-placed dogbone vias) failed in G4 for lack of room (43 of 251 placed). The G8a
  floorplan has removed that block, so scripted escapes are the next lever (OpenAIO's escape-via pass took
  117 -> 59).
- **The router's hole option is refuted** (G8h, G8n). Post-route guarded via nudge: `tools/via_nudge.py`
  (results below).
- **Via nudge on G9e** (`tools/via_nudge.py`, KiCad DRC as referee; a move is kept only if the errors
  that name the via or its tracks shrink with none new and no new unconnected item; builder vias never
  move). The first version counted only hole and clearance errors and made 9 shorts. The rule was fixed
  before this run.
  - Result: hole_clearance **123 -> 77**, clearance 1 -> 1, unconnected 170 -> 170, no new error types.
  - Moves: 20 of 26 candidate router vias, 14 of them by 0.075 mm or less (max 0.20).
  - What is left: router tracks that pass too close to builder vias (22 on G9). That needs a track
    nudge, or the builder's vias keeping more room.
  - Board and report: `gens/g9e/nudge/`.

## Generation 5 (owner, 15 Dec 2026): pre-placed escapes on G9's stranded pins

- **g10** = G9 + `gen/escape_pads.json`: the 192 stranded pads of G9 with a via spot (`stranded.json`,
  `via_room_mm` set).
  - Placer change in g10's `pcb_build.py`: a listed pad also tries a ring of 16 directions at
    0.3-1.2 mm past the pad edge, nearest first, never back under its own part, with the same legality
    tests.
  - Hole check added: 0.25 mm from a via hole to another net's stub, both ways. The first build had 1 placed
    hole error (0.245 mm), so the check was missing before.
  - Placed: **166 escape pins (G9 44: whole-QFN only)**, 84 with no legal spot. G5 placed 43 of 251.
  - Gates: placed DRC 0, ERC 0, parity 0, 418 parts, placement_local PASS, rf PASS, shadow FAIL (2),
    esc_current FAIL (13).
- **g10e** = g10 on 8 layers (`tools/make_8l.sh`). Both routed 4 passes without the router's hole option.
- **g10 routed on 6 layers:** unrouted 231, 216, 207, 203 (G9 210); **fan-out 1091 / 1380** (G9 1015);
  unconnected 186 / 116 nets (G9 180 / 110); **hole_clearance 67** (G9 127), clearance 1; stranded pads 151
  (G9 209), 37 with no via spot (escape vias took spots). Gates as G9. Wall 44 min.
  - The escapes did their job at the pins: 76 more pins fanned out and 58 fewer are stranded. But the open
    count did not move (within the ±16 spread).
  - What changed is the kind of open. Pad-to-pad opens fell 117 -> 54, while pad-to-track (47 -> 75),
    track-to-track (5 -> 26) and via ends rose. The router now starts the nets and runs out of room to
    finish them.
  - **Rail nets are 46 of the 186 opens**: V5 15, VBAT 7, 3V3_ESC 5, GND 4, 3V3 4, LDO_IN 4, and others.
    V5 has been the top open net since G4.
  - Verdict: **pin escape is no longer the limit. Routing capacity is.**
- **Via nudge on g10:** hole_clearance 67 -> 41, clearance 1 -> 1, unconnected 186 -> 186, nothing new.
  12 of 13 candidate vias moved. Board: `gens/g10/nudge/`. Escapes plus the nudge take hole errors from
  127 (G9) to 41.
- **g10e (g10 on 8 layers):** unrouted 201, 192, 196, **175**; fan-out 1100; **unconnected 158 / 93 nets**;
  hole_clearance 97, clearance 1; stranded 138 (32 with no spot). Gates as G9. Wall 56 min.
  - This is the best board so far. Against G4: unconnected 214 -> 158 (-26 %), pass-4 232 -> 175.
  - Rail nets are still 41 of the 158 opens: V5 19, VBAT 7, LDO_IN 5, 3V3_RF 3, VBUS 3.
  - Pass 3 -> 4 still dropped by 21, so the 4-pass screen has not levelled off.

### Generation 5 verdict (15 Dec 2026)

| | G9 6 L | g10 6 L | G9e 8 L | g10e 8 L |
|---|---|---|---|---|
| Escape pins | 44 | 166 | 44 | 166 |
| Fan-out | 1015 | 1091 | 1024 | 1100 |
| Pass-4 unrouted | 210 | 203 | 188 | **175** |
| Unconnected / open nets | 180 / 110 | 186 / 116 | 170 / 89 | **158 / 93** |
| hole_clearance (after nudge) | 127 | 67 (41) | 123 (77) | 97 |

- **Escapes:** fan-out rose by about 76 pins on both stacks. Opens fell by 12 on 8 layers and did not move
  on 6. Pins now escape, and the nets run out of room in the middle.
- **8 layers** is worth about 20-28 opens in every pair so far (G2 / G0, G9e / G9, g10e / g10).
- The gate (pass-4 below 100) is still not met.
- **Next levers, ranked by evidence:**
  1. Take the rails off the router. V5 has been the top open net since G4: a V5 / 3V3 plane, as OpenAIO-Whoop
     does with its In3 +3.3V and In5 +5V. On 8 layers the second GND plane (In6) could carry it.
  2. More passes. Passes 3 -> 4 were still falling.
  3. Scripted finish passes.

## Generation 6 (owner, 15 Dec 2026): rails off the router, In6 rail islands on 8 layers

- **g11** = g10e with `RAIL_POURS` on In6.Cu (nets V5, 3V3, 3V3_ESC, 3V3_VTX, 3V3_RF, LDO_IN; link 6 mm, grow
  1 mm).
  - In6 stays a plane layer (GND fill under the islands) and is not routed, so the islands close no
    channel. That was the In3 problem on 6 layers, in STAGE5 section 14.
  - Rail pads fan out to their island.
  - 19 islands: 3V3 780 mm², 3V3_VTX 265, 3V3_RF 202, V5 162 plus smaller ones.
  - Fix in g11's `pcb_build.py`: a plated GND pad within 1 mm of an island gets a solid GND patch on In6
    (0.5 mm beyond the pad, its own priority from 60). Before the fix, J1's shell pads had starved thermals
    and same-priority patches intersected. 16 patches.
- **Gates:** ERC 0, parity 0, 418 parts, placed DRC 0, rf, placement_local, model_parity and bf_config PASS.
  esc_current FAIL (13) as g10e, VBAT 29.5 A. GND spreading 71.2 A (g10e 99.1 A; limit 40 A).
  Escape pins 146 (g10e 166): rail pads now fan out to In6 instead.
- **Routing:** g11 and g10e (as g10e10) both get 10 passes. Each log keeps the per-pass counts, so pass 4
  compares with the screens and pass 10 shows where each levels off.

### Generation 6 results (15 Dec 2026, from result.json and cad/drc.json)

| | Pass 1 / 4 / 10 unrouted | Best pass | Unconnected / nets | Hole / clearance | Rail-net opens | Wall |
|---|---|---|---|---|---|---|
| g10e10 (g10e, 10 passes) | 191 / 173 / 155 | 155 (pass 10) | 139 / 84 | 106 / 1 | 36 (V5 17) | 118.5 min |
| g11 (g10e + In6 rail islands) | 193 / 174 / 146 | 146 (pass 10) | 138 / 80 | 84 / 5 | 39 (V5 17) | 121.5 min |

- **Hypothesis "rails off the router frees capacity": refuted.**
  - Pass 4 is equal: 174 vs 173.
  - Unconnected is equal: 138 vs 139, well inside the ±16 run-to-run spread.
  - Rail-net opens did not fall: 39 vs 36, V5 17 in both.
  - The islands change where rail pads go, not what blocks them. The rail opens are pads that cannot reach
    In6 any more than they could reach a track.
  - Two small differences that may be noise: g11 has 22 fewer hole errors and 4 more clearance errors.
- **What did help: passes.** 4 → 10 passes takes g10e from 158 to 139 unconnected (−19) for about
  62 min more. The pass count still falls at pass 10, but slowly: about 3 per pass over the last 6.
- **Gate:** pass 4 below 100 is still unmet (173). The best board, g10e/g11, now stands at 138 opens after
  10 passes. The realistic target is 40 or fewer before scripted finishing.
- **Not carried forward:** RAIL_POURS stays in g11 only. Carry forward: 8 layers (owner decision), the
  g10 escapes, and 10-pass final runs.

## Routing speed test (owner, 15 Dec 2026): 1-pass screens, Freerouting fanout off, 3 jobs at once

- **Setup.** s1, s2 and s3 are copies of g10e. They re-route its existing `fr/board.dsn` (`REUSE_DSN=1`, no
  rebuild), so the layout is identical to g10e. They ran at the same time (`FR_SLOTS=3`).
  - Machine at start: 46 % memory free, swap 2.96 of 4 GB used. No out-of-memory errors.

| | Passes | Fanout | Fanout s | Pass times s | Unrouted per pass | Unconnected / nets | Hole errors | Wall |
|---|---|---|---|---|---|---|---|---|
| g10e (reference) | 4 | on | about 400 | | 201, 192, 196, 175 | 158 / 93 | 97 | 56 min with build |
| s1 | 1 | on | 520 | 905 | 201 | 196 / 131 | 87 | 26.7 min |
| s2 | 1 | off | — | 820 | 235 | 218 / 140 | 18 | 17.1 min |
| s3 | 4 | off | — | 820, 674, 472, 459 | 235, 221, 195, 194 | 177 / 93 | 25 | 42.7 min |

- **1-pass screen: confirmed.** s1 reaches 201 after pass 1, exactly g10e's pass 1 on the same DSN, in
  26.7 min, against 56 min for the 4-pass screen.
  - Freerouting looks repeatable on an identical DSN. The ±16 spread seen before comes from different
    builds, not from the router. That is one data point.
  - The earlier six-board table showed pass-1 and pass-4 rankings agree (one swap, within noise).
- **Fanout off saves time and costs opens: confirmed.** It saves about 9 min per run, but pass 1 is 34
  worse and pass 4 is 19 worse (194 vs 175; unconnected 177 vs 158).
- **New finding: fanout off cuts hole errors about 4×** (18–25 vs 87–97). Freerouting's fanout stage places
  most of the vias that sit too close to builder vias. With fanout off, the router reaches pads from its
  normal passes and respects the rule better.
  - That trade can be worth it in a final run: 19 more opens but about 70 fewer hole errors, which the via
    nudge only half fixed before (123 → 77).
- **3 jobs at once: works.** Pass 1 took 820–905 s with three jobs, against 650–900 s alone. The fanout
  stage took 520 s against 385–450 s. That is about 15–25 % slower per job for 3 jobs in parallel, a net
  gain of about 2.5×.
- **New screening process:**
  1. Screen candidates with 1 pass, fanout on (the same setting as finals, so ranks carry over), 3 at once.
     That is about 30 min for 3 candidates with build, instead of about 3 hours.
  2. Final run on the winner with 10 passes. Fanout on or off is to be decided by a 10-pass fanout-off run.

### Fanout off, 10 passes (s4, 15 Dec 2026)

| | Passes | Fanout | Pass 10 unrouted | Unconnected / nets | Hole errors | Wall |
|---|---|---|---|---|---|---|
| g10e10 | 10 | on | 155 | 139 / 84 | 106 | 118.5 min (incl. build) |
| s4 | 10 | off | 168 | 153 / 83 | 27 | 85.7 min (no build) |

- Fanout off still leaves 14 more opens at pass 10, about the same open nets (83 vs 84), and about 4× fewer
  hole errors (27 vs 106). Passes average 500 s with nothing else running.
- **Verdict: no single winner.** Fanout on gives fewer opens, and fanout off gives far fewer hole errors.
  Because finishing will be done by scripts that must not create errors, the lower hole count is worth
  more: 79 fewer DRC errors against 14 more opens, which the planned short-hop finisher targets.
  Final runs use fanout off unless Generation 7 shows otherwise.
