# aio8: 46 mm all-in-one with laser microvias (continued here 23 Dec 2026, copied from the fork's gens/aio8/r2)

**`best/BC46.kicad_pcb`: 0 unrouted, 0 DRC errors, 0 schematic-parity issues.** Not released: see "Not passing".

## What changed from r2 (20 unrouted, esc_current FAIL)
1. Router import bug: nego_extract.py wrote no via type; nego_hdi.c loaded every existing via as lay = -1 and used it as an array
   index, so a kept laser via sat on the wrong layer's map. Both now pass the type (hdi/tools). 20 -> 1 open (k33).
2. E1_GL_B was fenced in by power vias. One VBAT via (39.90, 29.25), which feeds C105 pad 1: pad 0.60 -> 0.45 mm, same 0.30 drill,
   moved to (39.85, 29.25) with its track end. 1 -> 0 (q1).
3. Battery copper after routing: In3 VBAT, In1 / In6 GND, and VBAT patches north of the shunt (front.json).

## Gates on best/
| Gate | Result |
|---|---|
| esc_current (In1 / In6 counted as 1 oz, stricter: hdi/loop) | PASS 52 / 52, VBAT burst 69.5 A, GND burst 66.0 A of 60 A |
| placement_local | PASS 164 / 164 |
| rf_isolation, model_parity, bf_config | PASS |
| rf_feed | **FAIL (4)**: PA_IN, PA_OUT, VTX_ATT_OUT, VTX_PAOUT (width, GND beside the line, via fence) |
| xtal_len (report) | WARN (2): HSE_OUT 6.6 mm with 2 vias, not hand-designed: owner review |
| check_dfa | **FAIL (4)**: fab_finish.py not run (rules, fiducials, silk); wire pads at the edge; **stacked vias, below** |
| programming | not run: the gate only reads an FC + ESC pair |

## Not passing / unknown
- **Stacked holes:** 166 laser vias sit exactly on a buried via and 61 more partly overlap one. The router has no rule for laser-to-buried
  spacing on the same net. Exact stacks need filled and capped buried vias; the partial overlaps have to go.
- **Laser hole rule:** BC46.kicad_dru allows 0.15 mm from a laser hole to other copper (0.25 for drilled holes). No fab source on file.
  Without it the board shows 199 hole_clearance errors; the smallest real gap is 0.18 mm. Needs the fab's word.
- 50 ohm widths for this stack, and 2 oz core copper with laser layers: need the fab's stack-up. Price is quote-only.

## Added after the fork's review (23 Dec 2026)
- **DRC at every severity:** 0 errors, 0 unrouted, 0 parity issues. "0 DRC errors" above means error severity: the 227 stacked / overlapping
  via findings (166 holes_co_located, 61 hole_to_hole) are only *warnings* in this project file. Also 59 library notes, 4 silk warnings.
- **JLC rules file corrected (stricter):** its non-plated-hole rules also matched SMD pads and lowered 0.25 mm to 0.20 mm. Not in best/'s own
  .kicad_dru, so the result above did not depend on it. With the corrected rules appended: still 0 errors, 0 unrouted, 3 more silk warnings.
- **Current sense reads high:** INA186 pin IN- taps VBAT copper away from the shunt, 0.082 mohm extra on 0.25 mohm. The fork's model run
  here on a copy: +32.6 % with all motors equal, 2.2 % left after calibration, +5.8 % when the copper is 60 K warmer (even layer
  spacing assumed, no stack-up in the file). Needs a Kelvin line from inside R1 pad 2, as on the fork's gens/esc5/a.
- Parked on the owner's word until the comparison is in.
