# BC46 fabrication dry run: FC `gens/fc9/fin`, ESC `gens/esc4/fin` (23 Dec 2026)

**DRY RUN, NOT A RELEASE. Do not upload, quote or order from these files.** Both packages and both panels pass their
checks, but:
- the gates on `esc4/fin` were still being re-run by the fork session when this was written;
- J4's mouth faces inward on both boards (`study/SPLIT.md`, last section): a fix for the next revision;
- the owner has not picked the winning design.

## Result

| | FC `gens/fc9/fin` | ESC `gens/esc4/fin` |
|---|---|---|
| Board sha256 (same before and after) | `3c3970fe2e9b...` | `452a68c51cc1...` |
| Package gate, **without** `--allow-opens`, with the re-run | **PASS** | **PASS** |
| Opens in the Gerber copper / in pcbnew | 0 / 0 | 0 / 0 |
| Nets whose pad clusters match pcbnew | 184 of 184 | 226 of 226 |
| CPL rows on their paste and pin 1 (0.02 mm) | 174 of 174 | 209 of 209 |
| BOM | 174 parts, 75 lines | 209 parts, 31 lines |
| Re-run | 26 of 26 files identical; STEP same in content only | same |
| Panel | 94 x 72 mm, 2 boards | 94 x 72 mm, 2 boards |
| Panel DRC, every severity, JLC rules proven live | 0 opens, 0 errors; library notes only | same |
| Panel against the board | both copies complete; tracks and vias exactly 2x, pours 2x to within 0.1 mm2 | same |
| `check_dfa --panel`, which now checks the panel too | PASS 8 / 8 | PASS 8 / 8 |

Known note: FC schematic pin U7-5 has no pad on the board (already listed in SPLIT.md).

Files are in `fab_dryrun/`: `pkg-fc`, `pkg-esc`, the two panels, and each check's output.

## Faults fixed in `loop/check_fab_package.py`

No tolerance changed (`POS_TOL` 0.02, `MATCH_TOL` 0.01 mm). Codex's two claims were both reproduced on its own files first.

1. **Drill lookup skipped a grid cell: real.** On `fc8/rw`, a CURR_ADC via 1.4 um from its test point was "no plated drill
   hit". On 200,000 random positions the old lookup was wrong 41 times against brute force, the new one 0 times.
2. **`{slash}` in net names: real.** U11 pins 3 and 7 failed only on that spelling. The escape is undone only for the comparison
   with the schematic, and the gate fails if that would merge two board nets. fc9 and esc4 have no such net.
3. **Fiducials: found here, my own fault.** The first gate run FAILED both boards: IPC-D-356 lists the 6 fiducials, but the
   gate skipped board pads without a number. fc9/fin and esc4/fin are the first boards with fiducials it has seen.

### It still fails when it should

| Deliberate fault | Result |
|---|---|
| **CPL: U8 (fc9) / U18 (esc4) moved 1 mm** | FAIL, both |
| **BOM: C7 dropped (fc9, esc4)** | FAIL, both |
| FID1 test point moved 0.05 mm (fc9, esc4) | FAIL, both |
| Via drill moved 0.012 and 0.030 mm (fc8) | FAIL, both |
| A different schematic net after the slash (Codex's FC copy) | FAIL |
| J4 rotated, trace cut, short added, and the first two rows' faults on fc7 | FAIL, all |

The fc7 and fc8 rows ran before fix 3; the fc9 and esc4 rows ran on the final script.

## Fault fixed in `tools/panelize.sh`

**The old recipe drilled the breakaway holes through live copper.** KiKit's `offset` counts into the board, so +0.2 mm put the
holes 0.2 mm inside the edge. Holes touching copper: 40 of 40 on the FC panel (GND and V5) and 34 of 40 on the ESC panel (GND
and **VBAT**). Cutting the boards out could have shorted VBAT to GND.

- Now: hole centres 0.25 mm outside the edge, five 0.6 mm holes per tab, 4.5 mm tabs, 0.525 mm between holes (was 0.4;
  our rule is 0.45), and courtyards on the panel's own holes.
- Cost: a small nub at each tab to file off.
- Any panel made with the old script should be thrown away.

## Gap closed in `loop/check_dfa.py` (owner OK, 23 Dec 2026)

`--panel` used to be read only when the board had no fiducials of its own, so the faulty old panels passed 4 / 4. It now always
checks the panel, with four extra rows:

| Row | Fails when |
|---|---|
| `panel_match` | the panel is not whole copies of this board (every footprint, track, via and pour) |
| `panel_rules` | the panel's JLC rules are missing or not working |
| `panel_drc` | a DRC of the panel, every severity, finds anything but library notes |
| `panel_fids` | a face has fewer than 3 fiducials on the rails, or they are in a line |

| Test | Result |
|---|---|
| Today's FC and ESC panels | PASS 8 / 8, both |
| Panels from the old `panelize.sh`, FC and ESC | FAIL `panel_drc`, both |
| FC panel given with the ESC board | FAIL `panel_match` |
| Out-of-date panel: made from `esc3/fin`, checked against `esc4/fin` | FAIL `panel_match` (the 5 patch vias) |
| One via removed / one rail fiducial removed | FAIL `panel_match` / FAIL `panel_fids` |
| Panel without its rules file / panel file missing | FAIL / FAIL |
| No `--panel` (FC) | output identical to the old script |

The board's own checks and limits did not change.

**A failed DRC can no longer pass (owner OK, 23 Dec 2026).** If KiCad's DRC of the board failed to run, the gate read the
`drc_dfa.json` left by the run before: reproduced, PASS 4 / 4 with no DRC done. It now deletes the old report first and stops
with FAIL if KiCad returns an error or leaves no complete report. Tested with a stand-in `kicad-cli` that fails on purpose:

| Test | Result |
|---|---|
| Board DRC: error exit, no report written, crash, half-written report, report written but error exit | FAIL, all five |
| Error exit in the board's probe run, the panel DRC, the panel's probe run | FAIL, all three |
| Real KiCad: fc9, esc4 (output same as before), fc10, esc5 (same as `release/panels/*-dfa.txt`), each with its panel | PASS 8 / 8, all four |

## Rotations still marked VERIFY

21 of the 42 rows in `gen/jlc_rotations.csv`, and all 21 are used: 17 on the FC, 7 on the ESC, 3 on both. No fitted footprint
lacks a row. **The gate cannot settle these:** it proves the CPL agrees with our table, not that the table agrees with JLC's part
library. Check each in JLC's placement preview before any order. "Corr" is the table's correction in degrees.

| Footprint | Corr | FC parts | ESC parts | Look for |
|---|---|---|---|---|
| JST_SH_SM08B-SRSS-TB (J4) | 0 | J4 | J4 | 180 is the likely fix if it shows reversed |
| TI_SO-PowerPAD-8_ThermalVias (LMR33630) | 270 | U2 | U2 | pin 1 |
| WSON-6 2x2 (TLV75533) | 270 | U3 U5 U6 | U4 | pin 1 |
| SOT-23-6 (USBLC6) | 180 | U9 | | the two source tables disagree: 180 or 270 |
| D_SOD-323 | 0 | D2 D3 D6 | | cathode band |
| LED_0603 | 0 | D4 | | cathode mark |
| LED_SK6812_EC15 | 0 | D5 | | pin 1 |
| QFN-20 4x4 (SE5004L) | 270 | U15 | | pin 1 |
| QFN-32 5x5 EP3.7 (ESP32-C3) | 270 | U16 | | pin 1 |
| Bosch_LGA-10 (BMP581) | 90 | U12 | | pin 1 |
| Texas_X2SON-4 (TPS7A20) | 270 | U7 | | pin 1 |
| SOT-723 (2N7002KM) | 0 | Q1 Q2 | | the single-pin side |
| Crystal 2016 | 0 | Y2 Y4 | | pin 1 |
| Crystal 3225 | 0 | Y1 Y3 | | pin 1 |
| YXC_TCXO_2016 | 0 | Y5 | | pin 1 |
| Walsin_BPF_1608 | 0 | FL1 | | input end |
| U.FL | 0 | J2 J3 | | signal pad side |
| Vishay_PowerPAIR (SiZ340DT) | 0 | | Q3-Q14 | pin 1, all twelve |
| QFN-32 5x5 EP3.3 (AT32F421) | 270 | | U18 U20 U22 U24 | pin 1 |
| D_SOD-523 | 0 | | D7-D22 | cathode band |
| D_SMB (SMBJ18A) | 0 | | D1 | cathode band |

## Not covered

- The packages are for single boards. There are no panel Gerbers, panel BOM or panel CPL, and how JLC wants the placement file
  for a panel is not settled.
- No fab has seen any of this: no DFM report, no placement preview, no price.
- If either board file changes (J4 will), all of this must be run again. Compare the sha256 above first.

## Commands (from `bc46/`)

    bash tools/fab_package.sh gens/fc9/fin fc fab_dryrun/pkg-fc
    python3 loop/check_fab_package.py gens/fc9/fin fc fab_dryrun/pkg-fc
    zsh tools/panelize.sh gens/fc9/fin fab_dryrun/BC46-FC-panel.kicad_pcb BC46-FC
    python3 loop/check_dfa.py <copy of gens/fc9/fin> --panel fab_dryrun/BC46-FC-panel.kicad_pcb

The ESC is the same with `esc4`, `esc`, `BC46-ESC`. `check_dfa.py` writes into the board folder, so it ran on copies. Panel DRC:
`kicad-cli pcb drc --severity-all --all-track-errors` on the panel, with the board's `BC46.pretty` and `fp-lib-table` beside it.
