# BC46 release r1 (23 Dec 2026)

**Release pair: FC `gens/fc10/fin` + ESC `gens/esc5/fin`.** Approved by the owner on 23 Dec 2026, replacing `gens/fc9/fin` and
`gens/esc3/fin`. The old pair stays on disk, unchanged, and must not be ordered: thin battery copper, current sensor about 71 % high, no solder
land under U7 (`study/BEST_BOARD.md`).

**Not signed off for ordering.** Nothing has been sent to a fab, quoted or ordered. The owner does that after the list below.

## Files, all in `release/`

**For an assembly order, upload the three panel files of each board**, from `BC46-FC-panel/` and `BC46-ESC-panel/`: `*-gerber.zip`, `jlc/*-BOM.csv`,
`jlc/*-CPL.csv`. The single-board folders are for bare boards and as the reference the panel files are checked against. Never mix the two sets.

| | FC | ESC |
|---|---|---|
| Board file, sha256 | `e3c4086c06c37011...` | `2ff912dd2d0bd224...` |
| Package | `BC46-FC/` | `BC46-ESC/` |
| Gerber + drill zip, sha256 | `0729aaee77b90c97...` | `a76b9a6a699de271...` |
| Placement file / parts list | 174 parts / 75 lines | 209 parts / 31 lines |
| **Panel order files** | `BC46-FC-panel/` | `BC46-ESC-panel/` |
| Panel Gerber + drill zip, sha256 | `da889d76c0baeb1c...` | `b6e89a19328b6324...` |
| Panel placement file / parts list | 348 parts / 75 lines | 418 parts / 31 lines |
| Panel, KiCad file, 2 boards, 94 x 72 mm | `panels/BC46-FC-panel.kicad_pcb` | `panels/BC46-ESC-panel.kicad_pcb` |

If a board file changes, its sha256 no longer matches and everything here must be made again. `fab_dryrun/` came from fc9 and esc4: do not use it.

## Checks on these exact files (outputs in `release/gates/`, `release/*-gate.txt`, `release/panels/*-dfa.txt`)

| Check | FC | ESC |
|---|---|---|
| DRC, every severity, JLC rules | 0 errors, 0 opens, 0 parity; library notes only | same |
| ERC | 0 errors; library notes, and 2 warnings for U11 IO2 / IO3 tied to 3V3 (intended) | 0 errors; library notes |
| fab_package: Gerbers, drill, placement and parts list against the board, built twice | PASS, 185 of 185 nets | PASS, 226 of 226 nets |
| dfa, board and panel | PASS 8 / 8 | PASS 8 / 8 |
| panel_package: finished panel files read back against the single-board ones (`release/*-panel-gate.txt`) | PASS 8 / 8 | PASS 8 / 8 |
| board_vs_source | PASS, 595 pads | PASS, 658 pads |
| placement_local | PASS, 85 | PASS, 80 |
| rf_feed | PASS, 1 owner waiver (VTX_PAOUT coplanar, 28 % floor) | n/a |
| esc_current | n/a | PASS, 52 |
| Both together: rf_isolation, programming 37 / 37, split_parity, model_parity, bf_config | PASS | PASS |
| Stack fit with 10 mm standoffs, and its self-test | PASS | PASS |

Heat is a model, not a measurement: hottest FET 98.2 C (2-D check 100.5 C) at 10 A per motor, limit 110 C.

## Owner decisions on this release

- **23 Dec 2026: HSE_OUT approved as it is** (main crystal: 7.8 mm in all, 3 vias), on board file `e3c4086c06c37011...`, as drawn in
  `study/HSE_OUT_REVIEW.svg`; the copper is identical to the drawing. The length report still says WARN: noted, not changed. If this trace ever moves,
  it needs a new approval. Only a built board proves the crystal starts: check it first in bring-up.
- **23 Dec 2026: HSE_IN approved as it is** (the same crystal's other trace: 8.1 mm in all, 2 vias), on the same board file and drawing. Chip to crystal is
  2.6 mm on the top layer, no via; the rest is the branch to its load capacitor C29, on In3. Length report WARN: noted, not changed. The same rule holds:
  if it moves, it needs a new approval.
- **23 Dec 2026: Y2 (OSD crystal) stays where it is, for the first boards only, not later revisions.** Measured on board file `e3c4086c06c37011...`: 1.5 mm from the output chip U15 to Y2's nearest
  pad; 1.44 mm from the output trace PA_OUT to its nearest live pad (0.50 mm to its ground pad). No gate covers this spacing. Test on the first board:
  `study/BRINGUP.md`, section 5.
- **23 Dec 2026: C39's empty pad stays where it is, for the first boards only**, on the same board file. It is on the OSD crystal's line OSD_XO, on a 0.2 mm
  stub, 0.60 mm from the transmitter's output copper (FL1 pad 1, PA_OUT): the closest live crystal copper. C39 is not fitted. No gate covers this
  spacing. For a later revision: without the pad the gap is 0.96 mm (its own stub), without pad and stub 1.07 mm, so removing C39 helps only a little. Same first-board test as Y2; if the display glitches only at high power, C39 is the first suspect.
- **23 Dec 2026: ESC rating held by AM32's temperature limit plus a Betaflight motor output cap, with a total-current warning; no hardware change, for the first
  boards.** Rating per motor:
  10 A continuous, 15 A for 4 s on 3-4S; 8.5 / 11 A on 2S. AM32's own current limit cannot work here: one shunt for all four motors, PA2 reads 0 A.
  - **The cap is the only per-motor guard.** Set it from the bench test (`study/BRINGUP.md`, section 4), and test again after any change of motor, propeller
    or battery.
  - **The temperature limit guards the board against slow overheating, not one motor's FETs.** TH1-TH4 are on the top face beside their MCUs, 11.4-20.4 mm
    from their own FETs on the bottom face; TH1 is nearer to E3's FETs (16.7 mm) than to its own (20.0 mm).
  - **The total-current warning has to live on the radio.** Betaflight 4.5.2 and master (source read 23 Dec 2026) have no alarm on the board's total current: they show
    it on the display and send it to the radio. It only warns, and cannot tell which motor is overloaded. Setup: `study/BRINGUP.md`, section 4.
  - **Not covered:** a sudden jam or overload of one motor, and the temperature limit can miss a short burst. Current sensing per motor is an idea for the next
    revision (a new ESC layout), not an approved change.
- **23 Dec 2026: 10 mm M3 standoffs** (`study/STACK_FIT_V2.md`).
- 23 Dec 2026: fc10 + esc5 is the release pair. None of these is approval to order.

## Before ordering (owner)

1. **Part rotations:** 21 footprint types (17 FC, 7 ESC, 3 on both) are unproven against JLC's library. Check each in JLC's placement preview; J4 is
   the likeliest to be wrong. What to look for: table in `study/FAB_DRYRUN.md` (still valid, no part moved).
2. **Stack:** check that the frame has room for 13.2 mm from the ESC's bottom face to the FC's top face, about 19 mm with the parts on the outer faces. Standoffs 5.5 mm
   across flats, not fatter. About 18.4 mm of cable between the housings; plug it into both boards before the FC goes on. 8 mm standoffs fail.
3. **Panel upload choices:** "Panel by Customer", then "Complete File, just proceed with my own files". The other choice ("Single Piece, please help me
   repeat the data") would double parts that are already doubled. The quantity is in panels: 1 panel = 2 boards. No price has been read for the panel.
4. **Stock: U14 blocks a fully assembled FC.** U14 (RTC6705, C913074, the video transmitter chip) has 0 in stock at JLC: pre-order only, minimum 9, and it must arrive
   before the board order. About 11 days when read on 11 Dec 2026. The page estimates 1.03 USD each, but shows a recent order of 9 at 11.20 USD each: check the
   real price first.
   - Read on JLC's part pages, 23 Dec 2026, in stock / orderable: U7 TPS7A20285PDQNR (C3748388) 705 / 702; U15 SE5004L-R 850 / 777; U8 STM32G473CEU6 1510 / 1370;
     Y4 1988 / 1977; ESC U1 INA186A3 3229 / 3154; ESC diodes NSR0340 4602 / 4512 (12 per board).
   - Every other release part had 3000 or more on 11 Dec 2026 and has not been read since. Re-check all of them on order day.
   - Corrected 23 Dec 2026: this item used to say 170 left for U7. That was the old SOT-23-5 part (C2866495), which is not on this board.
5. **Heavy bottom parts:** 7 on the FC, 30 on the ESC hang upside down in the second reflow. List in `release/panels/*-dfa.txt`.

## Order notes (each board)

- 6 layers, 1.6 mm, stack-up **JLC061612-1080**, 1 oz outer / 2 oz inner copper.
- Impedance control +/- 10 %: 50 ohm on the RF_50 nets, F.Cu, 0.20 mm track, 0.20 mm gap, reference In1.Cu (FC only).
- **ENIG** finish. Vias epoxy filled and capped (POFV): needed, many vias sit in pads.
- Smallest via 0.35 / 0.20 mm. Surcharge read on 21 Dec 2026: 36.84 USD per design per 5 boards.
- Electrical test on single boards: `BC46-FC.d356` / `BC46-ESC.d356`.
- Panel: 94 x 72 mm, 1 x 2 boards, 10 mm rails, breakaway tabs. JLC delivers it with the rails on unless asked (extra fee): snap the boards out and file
  the small nubs, away from the parts.
- Electrical test on the panel: `BC46-FC-panel.d356` / `BC46-ESC-panel.d356`.
- Standard PCBA, both faces. Ask for the placement preview and confirm it before production.
- Acceptance: IPC-6012 Class 2 (board), IPC-A-610 Class 2 (assembly). These are what to ask the fab for; no formal IPC audit was done here.

## Made with (from `bc46/`)

    bash tools/fab_package.sh gens/fc10/fin fc release/BC46-FC
    zsh tools/panelize.sh gens/fc10/fin release/panels/BC46-FC-panel.kicad_pcb BC46-FC
    python3 loop/check_fab_package.py gens/fc10/fin fc release/BC46-FC
    python3 loop/check_dfa.py <copy of gens/fc10/fin> --panel release/panels/BC46-FC-panel.kicad_pcb

    A="gens/fc10/fin fc release/panels/BC46-FC-panel.kicad_pcb release/BC46-FC release/BC46-FC-panel"
    <KiCad python> tools/kpy.py tools/panel_package.py $A
    <KiCad python> tools/kpy.py loop/check_panel_package.py $A

The ESC is the same with `esc5`, `esc` and `BC46-ESC`.

## Panel order files (made 23 Dec 2026)

- **Names:** JLC wants every part name once, and the panel holds each twice. So C2 is `C2_1` on the left board and `C2_2` on the right one, in the placement
  file, the parts list, the Gerbers' embedded names and the test netlist. The printed artwork is unchanged; the board itself carries no part names.
- **JLC's rules** (help pages "Common BOM / CPL Matching Issues" and "Recommendations for BOM / CPL File Preparation", read 23 Dec 2026): each name once,
  200 names or fewer per line (longest here: 52), 0.2 mm or more between parts (closest: 0.25 mm), both faces in one placement file.
- **Fault found and fixed:** KiKit moves the drawing's origin to the panel corner. The Gerbers ignore it, the test netlist follows it, so the two were
  101.5 mm apart. `panel_package.py` now puts both on one origin.
- **The check was tested on ten broken copies of the FC files; all ten failed on the right section:** repeated names, a chip moved 1 mm, turned 90 degrees or on
  the wrong face, a part missing from the parts list, a single-board layer in the panel, a missing fiducial, a missing via, a zip that differs from its folder,
  the wrong origin.
- **Not proven:** the rotations against JLC's own part library (item 1), and how JLC's site reads these files: nothing was uploaded.
