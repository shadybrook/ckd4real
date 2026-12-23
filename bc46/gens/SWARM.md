# Rulebook for the parallel workers (23 Dec 2026)

**Goal (owner, 23 Dec 2026):** "look at what failed previously in this flight computer project, try to solve for it and come up
with the best board from all our designs": the all-in-one board, a smaller size, and the two-board (FC + ESC) pair at a smaller
size. The owner asked for parallel workers. The coordinator owns the all-in-one and the final comparison.

## Where
- Work from `bc46/` = /Users/chintandedhia/100xDevs/flight-computer/ckd4real/.claude/worktrees/suspicious-goldwasser-1d3b01/bc46
- **Write only inside your own folder(s) `gens/<your id>/`** plus new, uniquely named files in `tools/` if a tool is worth keeping.
  Never edit a shared file (`gen/`, `loop/`, `tools/<existing>`, `study/`, other `gens/`): copy it into `gens/<id>/` and edit there.
- Read-only for everyone: `../bc42/` (Codex's), every other worktree, Board C (`../hw/board-c`).
- No commits, no uploads, no accounts, no quotes sent to a fab, no installs. Never put project or owner details in a web query.
- Do not start further agents.

## Hard rules
- **Never loosen a gate, a rule or a threshold, and never edit a gate to pass.** A gate that assumes 46 mm may be generalised in
  your own copy, only in a way that is as strict; say so. Report failures as failures.
- HSE_IN / HSE_OUT: hand-designed only, short, on top beside U8, flagged for owner review.
- `.kicad_dru` numbers always carry `mm` (KiCad 10 drops unitless rules silently).
- Electrical scope is fixed: same netlist, same parts as gens/fc9 / gens/esc3 (10 A continuous / 15 A 4 s per motor on 3-4S). A
  part swap to save space is a proposal in your report, not a change, unless your task says otherwise.
- 30.5 x 30.5 mm M3 mounting stays. Stack: 6 layers, 1 oz outer / 2 oz inner, via 0.35 / 0.20.

## The machine (8 cores, 8 GB, shared by four workers)
- **At most 2 heavy processes at once each** (`nego.py --jobs 2`; kicad-cli and pcbnew count). Use `nice` and wrap long runs in
  `caffeinate -i` (the Mac sleeps otherwise). No Freerouting. Keep single commands under about 4 minutes. Kill only what you started.
- KiCad Python only through kpy: `K=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3;
  $K tools/kpy.py <script> <args>`. shapely and numpy are available in it.

## What exists
- **Finished 46 mm pair:** `gens/fc9/ng_tp` + `fin` (FC), `gens/esc3/ng_tp` + `fin` (ESC). 0 unrouted, 0 DRC, all gates pass.
  `study/SPLIT.md` is the history: read it (the last third first). `study/FAB_FACTS.md` = JLC limits.
- **Generator:** `gen/bc46.py` (parts, nets, BOARD size / holes, PLACE = {ref: (x, y, rot, face)}, floorplans), `gen/pcb_build.py`
  (placer, via fields, power copper), `gen/build.py --stage sch|pcb`. `gen/board_part` = fc or esc picks the board; `gen/fc_floor`
  = fc8, `gen/esc_copper` = esc2. Board files sit at +100 mm in x and y; everything we write is in board mm.
- **The router, `tools/nego.py <gen id> <start dir in gens/<id>/> --rounds N --secs S --jobs 2 --free <nets> --seed n`** (reads
  `gens/<id>/cad/netlist.json`, writes `gens/<id>/ng_best`). It negotiates congestion like PathFinder and is judged by KiCad DRC.
  **New today: it routes a whole board from nothing.** `tools/nego_strip.py` removes the signal routing; from there the FC went
  228 -> 6 opens and the ESC 176 -> 9 in about 100 s each. So a new placement can be judged in minutes: place, strip, route, read
  the opens, move parts, repeat. `--free`: FC `3V3,3V3_VTX,3V3_RF`, ESC `3V3_ESC`. The start board must be at 0 DRC violations.
  Board side and signal layers are read from netlist.json / the board. Fixed for the router: locked copper, power, planes, RF, HSE,
  USB. Those need your placement script, `tools/nego_surgery.py` (spec-driven tracks and vias) or `rf_template.py` (VTX chain).
- Helpers: `tools/drc.sh <pcb> <json>`, `tools/nego_diff.py`, `tools/legal_sites.py`, `tools/pad_sites.py`, `tools/add_parts.py`,
  `tools/shadow_check.py`, `tools/floorplan_svg.py`, `tools/finish_board.sh` (fiducials, JLC rules, silk).
- **Gates:** `loop/check_esc_current.py`, `check_placement_local.py`, `check_rf_feed.py`, `check_rf_isolation.py <fc> <esc>` (pass
  BOTH boards), `check_programming.py --fc --esc`, `check_dfa.py <dir>`, `check_stack.py`, `check_split.py`.

## Area (KiCad courtyards as a share of both faces, less the four screw areas)
| Side | FC | ESC | All-in-one |
|---|---|---|---|
| 46 mm | 25 % | 29 % | 47 % |
| 40 mm | 34 % | 39 % | 64 % |
| 36 mm | 42 % | 48 % | 78 % |
Board C (36 mm, 4 layers) routed clean at 44 %. The 30.5 mm holes sit 4.75 mm from the edge at 40 mm and 2.75 mm at 36 mm.

## J4 (the 8-pin FC-ESC cable): CORRECTED 23 Dec 2026, replaces the first version
On fc9 and esc3 the mouth of J4 faces INTO the board (checked on the STEP model and in side renders: the mouth is on the MP-tab
side, the solder tails are at the back). `loop/check_stack.py` j4_geom() assumed the opposite; its j4_cable result is void.
- **FC:** bottom face, left edge, MP tabs towards the edge so the mouth faces left and outward. Centre y near side / 2 - 5.3 mm.
- **ESC:** top face, mouth outward, **front edge (y = 0), centred on x if it fits**: the usual 4-in-1 place, with no motor or
  battery wires in front of it. Not the left edge: the plug and its wires would lie on motor 4's solder joints.
- The mouth within about 1 mm of the board edge, nothing in front of it. Pin order: a 1:1 cable (pin n to pin n) with loose wires
  works for any pair of places, so the order need not mirror. The nets on pins 1 to 8 stay as they are in the netlist.

## Report
Keep `gens/<id>/REPORT.md` current as you go (what was tried, numbers with the file they came from, what is left), so nothing is
lost if you stop. Your final message: the best board's folder, opens, DRC, each gate's result, what blocks the rest. Numbers only
from tool output.
