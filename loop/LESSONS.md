# Lessons ledger

Every root-caused failure becomes a check, so it cannot recur silently. Format: symptom / cause / check now in place.

## L1. Courtyard checks were switched off
- **Symptom:** The Rev C project sets DRC `missing_courtyard` to `ignore`. Cursor's `fc-36` shrink left 69 same-side pad collisions.
- **Cause:** An ignored rule can hide part overlaps whenever a footprint lacks a courtyard.
- **Check:** the `courtyard_visibility` gate. Today all 149 Board A footprints have courtyards, so it passes. It fails if any footprint loses one while the rule is ignored.

## L2. The board never had the reservoir the simulations validated
- **Symptom:** The locked ratings, `REQUIREMENTS_AUDIT.md` ("added") and three ngspice harnesses (`accessory_power`, `bec_rating`, `qualify`) all assume a 330 µF (264 µF after derating) reservoir on `V5_CORE`. Rev B, Rev C and the Rev C rework all have only C2 = 10 µF on that net. The only bulk capacitor, C72 (T520D157 = 150 µF), sits on `V5_ACC`.
- **Cause:** The simulations were checked against the schematic author's intent, never against the copper netlist. ERC, DRC and parity cannot catch a part that was never drawn.
- **Check:** the `model_board_parity` gate, with the spec in `loop/model_parity_board-a.json`. Every new model assumption must add a line there.

## L3. Requirements drifted three times
- **Symptom:** The target moved from a 6–8" frame to the 180 mm 4" frame, then to a 1S whoop. Layouts were made for targets that later changed.
- **Check:** `docs/requirements.json` is the single locked source, and gates read their limits from it.

## L4. Two files disagreed on the F4/F5 dispositions
- **Symptom:** `board-sim/evidence/DECISIONS.md` says "accepted"; `DEFECTS.md` says "unsigned".
- **Check:** only `docs/OWNER_SIGNOFFS.md` counts, and the `owner_signoffs` gate reads it.

## L5. Shrinking an outline is not a placement
- **Symptom:** The 36 mm and 30.5 mm studies cut the outline around the old placement.
- **Check:** for Board B, placement starts from the envelope in `requirements.json`, and `outline_mount` plus courtyard DRC gate it.

## L6. A model pass outside the input contract was read as a rating
- **Symptom:** The 4.35 V 1S input "passed" a model of the 4.90–5.10 V input contract.
- **Check:** the Board B power sweep is defined over its own 3.0–4.35 V contract. A pass outside a contract is never recorded as a rating.

## L7. The loop's own parsers had bugs
- **Symptom:** The first runs missed the `gr_rect` outline and the mount-hole drills because KiCad 10 puts newlines inside its s-expressions.
- **Check:** `loop/selftest.py` asserts known Board A facts. Run it before trusting a scorecard.

## L8. BOM lines with no defined value
- **Symptom:** C17/C18 are "HSE load / TBD", R20 is "30k1 / verify ILIM", R21 is "10R / optional", and Y1 has no load-capacitance part.
- **Check:** the `bom_orderable` gate fails any line without an MPN, an LCSC number and a stock check. `parts.csv` marks these lines `OPEN`.

## L9. A truncated simulation was read as a pass
- **Symptom:** The first buck-boost sweep reported 12/12 passes. ngspice had lost convergence at 20.08 ms of a 40 ms run, and the harness accepted the short trace.
- **Cause:** `run_case` checks only that a trace file exists. A behavioral switch with a 1 mΩ / 100 Ω step and a hard UVLO edge stalled the solver.
- **Check:** `model/one_s_power.py` raises if a trace ends before 99.9% of the stop time. Switches use SPICE `sw` models, the UVLO is smooth, and loads fade instead of driving rails negative. Rule for every new harness: assert the trace length.

## L10. A plain LDO cannot meet the locked 1S rail
- **Symptom:** The LDO path gives 2.92 V at hover from a 3.30 V cell, below the locked 3.00 V, at every reservoir size.
- **Cause:** Cell sag (65 mΩ × 4 A) is sustained, so a reservoir cannot fix it. Dropout adds to it.
- **Check:** the Board B `electrical_replay` gate replays the sweep and fails if the selected buck-boost path misses hover or punch.

## L11. Power nets were routed at signal width
- **Symptom:** On Board A, 158 mm of `V5_ACC`, 45 mm of `V5_CORE`, 33 mm of `V5_AUX` and 27 mm of `VDD` are 0.15 mm tracks. The accessory rail is rated for a 3 A BEC.
- **Cause:** Routing used the default netclass. DRC checks clearance, not current capacity.
- **Check:** the `power_trace_width` gate. Power nets need 0.3 mm on outer layers and 0.6 mm on inner layers (IPC-2221 estimate, about 1 A at a 10 °C rise). Neck-downs at pads are allowed. Next step: a power netclass in the `.kicad_pro`, so the router and DRC enforce the same rule.

## L12. Hand-scripted routing does not scale on a dense board
- **Symptom:** The C73 placement search found 24 back-side spots that displace only one track (`FLASH_MISO`). No one-bend detour around a 9 mm capacitor clears the surrounding copper, and the brute-force Python search took 7+ minutes per pass. The same script passes on the original track, so the limit is the board, not the code.
- **Cause:** Adding a large part, plus widening every power rail (L11), is a reroute job. A two-segment dogleg cannot do it.
- **Next:** use a real router: Freerouting (DSN out, SES in) with power netclasses, or KiCad's interactive push-and-shove router by hand. Scripts stay for placement and verification only; kicad-cli DRC remains the judge.

## L13. Rev C cannot take power-width routing without a new floorplan
- **Symptom:** With C73 placed and the 9 power rails ripped up (398 items), Freerouting 2.6.0 ran 121 passes. It never got below 8 unrouted connections, and the same 5 violations stayed. Log: `evidence/board-a-revc/freerouting-a02.log`.
- **Cause:** The 46 mm Rev C placement was made around 0.15 mm power tracks and a single netclass.
- **Decision (owner, 11 Dec 2026):** a clean-sheet Board C, generated from one shared-core netlist together with Board B. Rev C stays as reference in `hw/board-a/`.
- **Check:** the generator writes netclasses and power zones from the start. The `power_trace_width` gate runs on every regenerated board.

## L14. A source impedance meant for one event leaked into every case
- **Symptom:** The first Board C sweep failed at 2S empty, with the 5 V rail at 4.31 V.
- **Cause:** The 0.5 Ω behind the regen spike was in series with the pack in every case, which dropped about 1 V at 2 A. The punch sag was also an instant step, though the docstring says it ramps over 1 ms. That step rang the buck's LC network up to 5.285 V.
- **Fix:** Split regulation cases (pack behind 30 mΩ, ramped sag) from surge cases (spike behind 0.5 Ω). No gate threshold changed.
- **Check:** each model's docstring states its source impedance per case. Review compares the netlist with the docstring before believing a FAIL or a PASS.
- **Open:** the worst 5 V dip is 4.776 V against 4.75 V. It comes from a 1 µH / 44 µF stand-in for the buck control loop, so the chosen regulator's datasheet load-step figure must confirm it before the part locks.

## L15. What the Board C generator had to learn (11 Dec 2026, candidates g01–g06)
- **Hints must respect real courtyards.** The USB-C courtyard alone is 9.5 × 10.7 mm, and the M3 screw-head keepout is a 7 mm square at each corner. The first floorplan put pads and the flash inside both. The fixed-part check now names what a part hits.
- **Bare solder pads hold no part.** Their library courtyard (2.1 mm) blocked a 1.5 mm pad pitch. The generator writes `QFC:Pad_*` footprints with pad + 0.2 mm courtyards and no silk box, so DRC stays clean without a library-mismatch warning.
- **A 3.3 V plane cut by a via field splits into islands.** Four VDD connections floated in g01. VDD is now a routed 0.3 mm net on the outer layers ("Rail" class), poured on In2 only after routing.
- **Freerouting ignores KiCad's copper-to-edge clearance and necks tracks on its own.** The DSN now gets 0.35 mm keepout strips on every layer, and the router runs with `--router.automatic_neckdown=false`. The merge restores any segment below the floor, except a neck-down the requirement allows (both ends within 1 mm of a same-net pad).
- **My own rule derivation was wrong once.** I set a 0.1 mm annular-ring rule, but JLC's documented limit (diameter minus drill ≥ 0.1) means 0.05 mm. I corrected it to the fab data; no requirement moved.
- **Routing is not deterministic.** Two runs from the same DSN differ, so `hw/board-c/cad` holds the routed copper that passed (g06). Rerunning `hw/gen/build.py` regenerates the schematic, placement and fan-out exactly, but routing only approximately.

## L16. Emulators and toolchains fail in their own ways; name the layer before blaming the board
- **Renode flash ID (attempts 1–3).** Betaflight's F7 SPI driver packs two bytes per 16-bit data-register access (`bus_spi_ll.c`). Renode 1.17.1's `STM32SPI` moves one byte per access and ignores CR2 DS/FRXTH, so the W25Q128 model received 9F FF FF. The firmware does send the probe on SPI2, and the gyro (single-byte reads) is detected. Flash ID is recorded as tool-limited in `evidence/board-c/virtual-boot/LIMITS.md` and checked at BRINGUP step 4. No gate was loosened: `virtual_boot` gates what the emulator can prove.
- **The check proves it can fail.** Moving the gyro model to SPI3 makes `boot.py` report no gyro and fail.
- **Gerber job file timestamp.** `.gbrjob` carries `CreationDate` even with `--no-x2`. `export_fab.py` pins it to 1980-01-01 so the zip is byte-identical across runs and from a fresh clone.
- **My outline parser read the `%FSLAX46Y46` header as a coordinate** (136 mm board). The gate now reads only `X…Y…D01/D02` lines. Lesson: a new gate's first FAIL gets the same suspicion as its first PASS.
- **Host unit tests on macOS.** Apple clang 16 searched an incomplete `CommandLineTools/usr/include/c++/v1` first ('cmath' not found). `sim/run_unit_tests.sh` sets `CPLUS_INCLUDE_PATH` to the SDK's libc++. Betaflight's Makefile is not edited.
- **A selftest edit that silently did nothing.** A string replace with no matching anchor left the pin-map mutation cases out of `selftest.py`, though I reported them as added. Edits now `assert anchor in s`.

## L17. Barometer added; a 5 V capacitor shortfall found by the vendor equation, not the model (11 Dec 2026)
- **Barometer.** In stock at JLC on 11 Dec 2026: BMP581 (C5362283, 18,609). Earlier searches covered only BMP390, BMP280, SPL06 and DPS310. Lesson: search every family the firmware supports (`drivers/barometer/`), not just the familiar ones.
- **Footprint from the drawing, checked numerically.** Pad centres from BST-BMP581-DS004-13 Fig. 30; sizes from Fig. 32 (pad + 25 µm). Checked in KiCad: minimum gap 0.200 mm, as Bosch asks.
  - The Bosch and TI datasheets are encrypted PDFs, so the fetch tool returns no text. macOS PDFKit (JXA) extracts the text and renders the drawings.
- **Virtual boot now covers I²C.** The real firmware detects the BMP581 model at 0x47 (`BARO_BMP581`). With chip ID 0x00 it records no barometer and the check fails.
- **5 V output capacitance was short on paper.** TI SNVSAN3F Eq. 6 at the worst case needs 47.8 µF effective for a 0→2 A step: VFB 0.985 V and 1% divider (setpoint 4.862 V), fSW 1.2 MHz.
  - 2 × 22 µF 1206 gives about 28 µF after tolerance and DC bias. The behavioural model had used the rated 44 µF.
  - Fix: 4 × 22 µF, about 55 µF effective. The Eq. 6 check is now a hard gate in `model/bec_6s.py`. The model uses derated capacitance; its V5 minimum went from 4.776 V to 4.795 V.
  - The formula reproduces TI's own 400 kHz example (51.3 µF against 52 µF), so it is applied correctly.
  - **Closed in L19:** the 0.63 derating was optimistic; Samsung's curve needed a fifth capacitor.
- **SITL provisioning crash.** The SITL binary sometimes aborts while saving `eeprom.bin`, before any flight. `sim/run_sitl.sh` retries only that case, once, and labels it in the summary. A failure in flight is never retried.

## L18. Routing the barometer board: a placement fix, not a router fix (11 Dec 2026)
- **What failed.** g08–g10 never routed. Three Freerouting attempts per candidate each left U7 pin 2 (I2C_SCL) unconnected and routed VBUS at the default 0.15 mm, partly on In1/In2. Restoring the class width then gave 22–26 clearance errors.
- **Cause.** The placement fan-out gave U7 pin 3 (GND, bottom-left corner) a fixed stub and via running left under pin 2. That left SCL a 0.46 mm channel, against 0.45 mm needed before margin. No router may move fixed copper, so every attempt failed the same way.
- **Fix.** `pcb_build.py` no longer fans out parts that carry a no-via rule area (the BMP581 LGA). The router connects those pins after their signals are out. g11f came back from Freerouting first time with DRC 0/0/0, no width repairs, and every power net at class width on outer layers.
- **Lesson.** When a router fails identically three times, look for fixed copper that walls in a pin before trying more passes.
- **Our own router (`hw/gen/route_grid.py`, `build.py --router own`, `--repair`).** It is a grid A* with rip-up, class widths per layer, neck-downs only where the power-width gate allows them, and no vias in pads or rule areas.
  - Every copper item it placed passed KiCad DRC on its first runs (0 violations across 1,552, then 561, tracks).
  - It does not yet finish this dense board alone: 33 connections stayed open in g11.
  - It is kept as a repair tool: `--repair` keeps another router's copper and re-routes only nets with DRC problems, wrong layers or thin tracks, ripping other nets only when they block.
  - Not used for the promoted board, which is Freerouting's g11f.
- **My mistakes this round.**
  - I piped the router through `tail`, so it showed no progress for 12 minutes.
  - I once chained an apply step after a build that already applied, which would have doubled the copper. I caught it before it ran.

## L19. Layout review: DRC-clean is not the same as a good layout (11 Dec 2026)
I measured the routed board (a2bae3d) for what DRC cannot see, before anyone ordered it. Four real problems, all fixed in the generator:
- **Ground plane cut.** Freerouting had routed about 150 signal segments on In1, the GND plane, under the gyro SPI, I2C and motor lines. The DSN now restricts every net class to F.Cu, In2.Cu and B.Cu. The plane is solid apart from via clearances.
- **Buck hot loop.** The inductor sat on the far side of U4, so the switch node was 21 mm with two layer changes, and the input caps were 3–5 mm away.
  - Fix: U4 rotated 180° and L1 under its SW pin: SW copper 4 mm on one layer, input cap C17 at 2.0 mm.
  - The placer gained two-pin targets (VIN-PGND midpoint), a place-first list, and a rotation choice by matching pad nets. EN is also on VBAT, so only the named pins count.
- **Pads off their spots.** A 1.0 mm pad has a 1.49 mm courtyard, so at 1.5 mm pitch the placer bumped ten pads, two of them 1.75 mm inside the edge. Rows are now 1.6 mm (1.55 between H3 and J2, with J2 moved 0.6 mm). All 22 are on target and labelled.
- **5 V capacitance.** Samsung's DC-bias curve (weblib component library, read in a browser; the fetch tools got only a JS shell) gives 13.84 µF at 5.0 V for CL31A226KAHNNNE, so -38 %.
  - With tolerance and an ASSUMED 10 % for temperature, four parts give 43.7 µF against 47.8 µF needed.
  - A fifth part gives 54.7 µF. The model now uses the measured curve.
- **Barometer SCL failed to route five times**, walled in by U1's pin row and the decoupling around it, routed GND, then C26/C4. U7 now has a pinned corner at the top-left, and the board routed first time: DRC 0/0/0 at every severity, nothing on In1.
- **Measured after the fixes.**
  - Gyro to the inductor is 9.7 mm, down from 11.7. The inductor is shielded and the SW node is short; check gyro noise at bring-up.
  - USB D- is 13.7 mm longer than D+. That is about 0.09 ns at full speed, so harmless.
- **The machine.** 8 GB RAM with 9 GB of swap and 3.8 GB of free disk slowed Freerouting and timed out the Renode boot (renode_exit 124). That boot passed once the CPU was free. One heavy job at a time.
