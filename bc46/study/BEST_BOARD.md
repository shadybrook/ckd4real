# Which board is best? (final comparison, 23 Dec 2026)

**Pick: the 46 mm pair, `gens/fc10/fin` + `gens/esc5/fin`.** It is the only design that passes every gate with real margin.
**The owner approved it on 23 Dec 2026**, in place of `gens/fc9/fin` and `gens/esc3/fin` (unchanged on disk, three faults, listed below).
Release record and what is left before an order: `study/RELEASE_r1.md`. Nothing has been ordered.

## Comparison (4S, 10 A per motor continuous; heat limit 110 C)

| | 46 mm pair | 40 mm pair | 46 mm all-in-one |
|---|---|---|---|
| Files | `fc10/fin`, `esc5/fin` | `fc40/fin`, `esc40/fin` | original session: `gens/aio8/best` |
| Unrouted / DRC errors | 0 / 0 | 0 / 0 | 0 / 0 |
| Gates | **all pass** (1 owner waiver) | all pass (same waiver), except the stack check below | rf_feed FAIL (4), check_dfa FAIL (4), programming not run |
| Hottest FET, model (gate) | **98.2 C** | 107.6 C | 88.4 C both faces in air, **116.0 C one face** |
| Hottest FET, 2-D cross-check | 100.5 C | **110.4 C** | 88.6 / 115.9 C |
| Current at 110 C (model / 2-D) | 10.9 / 10.7 A | 10.2 / 10.0 A | not worked out |
| Battery copper, burst (limit 60 A) | VBAT 63.6, GND 60.5 A | VBAT 60.2, GND 60.8 A | VBAT 69.5, GND 66.0 A |
| Current-sensor error | +2.7 % constant | +0.2 % | +33 % (not fixed) |
| Stack | passes with 10 mm standoffs (from 8.1 mm) | parts clear from 6 mm; **cable not proven** | one board |
| Height, tallest part to tallest part | about 19 mm | about 14.5 mm at 6 mm | about 7.5 mm |
| Fabrication | ordinary vias | ordinary vias | laser microvias, quote only |

36 and 32 mm pairs: not laid out. They fail on heat in the model (115.5 and 124.4 C), so routing them would not help.

## What still stands between each design and an order
- **46 mm pair:**
  - Crystal traces HSE_IN and HSE_OUT: approved by the owner, 23 Dec 2026.
  - J4 plugs in from the middle of the board. So: 10 mm standoffs (8 mm fails by 0.09 mm), and **plug the cable into both boards before
    the FC goes on**; the FC plug cannot be reached afterwards (`study/STACK_FIT_V2.md`; the gate also run on fc10 + esc5: PASS at 10 mm).
  - The fab package and panels were made again from fc10 and esc5, in `release/`, and pass. Panel Gerbers, parts lists and placement
    files are made and checked too (`release/*-panel/`, `study/RELEASE_r1.md`). `fab_dryrun/` (fc9 and esc4) is out of date.
  - 21 part rotations to check in JLC's placement preview. J4 is the likeliest to be wrong.
- **40 mm pair:**
  - Heat has no real margin at 10 A. Treat it as about 9 A continuous unless there is good airflow.
  - The cable turns a corner: J4 faces left on the FC and front on the ESC. `check_stack.py` cannot judge that and FAILS the pair. Estimated
    length 45 to 50 mm. Prove it with a mock-up, or turn one J4.
  - The ESC has no room for its own fiducials: they are on the panel rails (`gens/esc40/tools/panelize40.sh`, 82 x 70 mm, panel DRC 0).
- **All-in-one** (8 layers, HDI 1+6+1). Routed for the first time, but not ready for a fab:
  - **Manufacturing blocker:** 166 laser vias sit exactly on a buried via and 61 partly overlap one. KiCad lists these as warnings only.
  - Its 0 errors rest on a 0.15 mm laser-hole rule with no fab source on file. Without that rule: 199 errors, smallest gap 0.18 mm.
  - 50 ohm lines not sized for this stack; 2 oz core copper with laser layers needs the fab's word; HSE_OUT was auto-routed.
  - Sensor fix and finishing still to do. Not run: programming, fab package, panel.

## Why the earlier attempts failed
- **All-in-one:** places for vias, not track room. Legal via area on 46 mm: FC 1078 mm2, ESC 706, all-in-one 446; with laser microvias 1046.
- **40 mm ESC:** the last open was C122's ground, fenced in by the gate trace E2_GL_C. Moved to In2 between its two existing vias
  (`gens/esc40/glc.json`). C144 moved 0.2 mm to meet the 4 mm limit.

## Faults found on the earlier "finished" 46 mm pair, fixed on the copies
1. **Thin battery copper (ESC):** 44.8 A of the 58.9 A burst need at r 3.4 mm. The gate missed it and is now stricter. Fixed in esc4, kept in esc5.
2. **Current sensor about 71 % high (ESC):** INA186 IN- tapped the battery copper 8 mm from the shunt. A dedicated sense line now starts
   inside R1 pad 2 (`tools/kelvin.py`; model `tools/sense_error.py`).
3. **No solder land under U7 (FC):** TI requires one, soldered, on GND or floating. Added at 0.48 mm (`tools/u7_land.py`).

The heat, current and sensor figures are models. None has been measured on hardware.
