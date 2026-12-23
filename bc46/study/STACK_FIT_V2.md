# BC46 stack fit v2 and ESC thermal: FC gens/fc9/fin over ESC gens/esc4/fin (23 Dec 2026)

This replaces the stack-fit numbers in `study/SPLIT.md` ("Stack fit", 22 Dec). Those were worked out with J4 facing the wrong
way, on fc7/hr + esc2/hr.

## Decision: 10 mm standoffs (owner, 23 Dec 2026)

The stack uses **10 mm M3 standoffs**. `loop/check_stack.py` now defaults to 10 mm and to the release pair, FC `gens/fc10/fin`
over ESC `gens/esc5/fin`. No limit changed. Result on that pair (`loop/stack_fit.out`, `loop/stack_fit.json`):

- **stack_fit PASS, self-test PASS.** The minimum gap is still 8.09 mm, so 10 mm leaves 1.91 mm. 8 mm still FAILs (6.89 mm free for the
  cable loop, needs 6.98).
- Cable loop: 8.89 mm free, needs 6.98. Bend radius 3.52 mm, minimum 2.40. Closest facing parts: J4 over J4, 4.08 mm.
- Cable: 18.4 mm between housings. Plug it into both boards before the FC goes on.
- Height: 13.2 mm from the ESC's bottom face to the FC's top face (1.6 + 10 + 1.6), without parts; it was 8.2 mm at 5 mm. Check it
  against the frame.
- Not decided: standoff material and width. The gate assumes 5.5 mm across flats; the nearest part is 3.57 mm from a hole centre and the
  standoff's corner reaches 3.175 mm.

Sections 1 to 3 below are the earlier fc9/esc4 runs, kept as the record.

**Verdict:**
- **stack_fit FAILs with 5 mm and 8 mm standoffs and PASSes with 10 mm.** The minimum gap is 8.09 mm, up from 6.61 mm.
- **ESC thermal (esc_worst) PASSes on esc4/fin:** Tj 98.1 °C continuous at 4S, against the 110 °C limit.
- No limit was loosened.

Outputs:
- the gate: `loop/check_stack.py`; `loop/stack_fit.out` and `.json` now hold the 10 mm release-pair run, not the runs below;
- the thermal results: `model/esc_thermal_result_esc.json`, `model/esc_worst_result_esc.json`.

## 1. The J4 direction fix

**Confirmed on the STEP model** (`Connector_JST.3dshapes/JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal.step`):
- **Solder tails:** at mid-height the housing spans model y -2.48 to +1.77. At board level (z < 0.25) the points
  reach +2.48, so the tails stick out on the +y side. The library footprint puts the signal pads there (local y -2.0).
- **Mouth:** the rim edges of the opening (x = ±4.2, z 0.46 to 2.56) sit on the -y face, the MP-tab side (local
  y +1.875).
- So the mouth is on the MP-tab side, as `gens/SWARM.md` and SPLIT.md's 23 Dec section say. The first `j4_geom()` had
  the mouth on the signal side.

**Changes in `loop/check_stack.py`:**
- `j4_geom()`: the mouth direction now runs from the signal row towards the MP tabs.
- The body box now handles a bottom-side footprint correctly: KiCad mirrors local y. The old code mirrored x instead,
  which was harmless only because this model's box is symmetric.
- **New self-test:** `step_mouth()` reads the mouth from the STEP model alone: the tails are the metal that reaches
  past the housing at board level, and the mouth is the opposite face. Each J4's direction from its pads must agree
  with it (dot > 0.9).
  - It runs inside the `j4_cable` check every time, and on its own with `--selftest`.
  - Test 1: the STEP model alone puts the mouth on the MP-tab side.
  - Test 2: the pads and the STEP model agree on each board.
  - Test 3: the reversed rule is rejected on each board.
- **Proof that it catches a flip.** A scratch copy of the gate with the old rule put back (`ux = sx - mx`) gives:
  - `--selftest`: tests 2 and 3 FAIL on both boards, exit 1;
  - the full gate at 10 mm: FAIL, 2 failures (both J4 mouth self-tests). The correct gate PASSes there.
  - The correct gate: `selftest PASS`, exit 0.
- **Cable loop, new.** With both mouths facing into the board, the loop now lies over the boards.
  - Where it does, the free height must hold a 180 degree turn at the minimum bend radius: 2 x 2.4 + 0.8 = 5.60 mm,
    plus the 0.69 mm clearance above and below, so 6.98 mm. That holds wherever the loop sits.
  - A first version pinned the loop to the two plug-exit heights and could never pass. It was replaced before any
    result was kept.
- **Fiducials** get height 0 (bare copper). They had none, and the gate FAILs an unknown height.
- The defaults were fc9/fin and esc4/fin for these runs (now fc10/fin, esc5/fin and 10 mm: see the decision above).

## 2. Stack fit, fc9/fin over esc4/fin

| Check | 5.0 mm (assumed standoff) | 8.0 mm | 10.0 mm |
|---|---|---|---|
| outline, holes (4 x M3, 30.500 mm square, offset 0.000), standoff radius, heights | PASS | PASS | PASS |
| gap (facing bodies that overlap in plan) | FAIL (5) | PASS | PASS |
| j4_cable, J4 mouth self-test | PASS | PASS | PASS |
| j4_cable, legs | FAIL: FC leg 0.93 mm, needs 1.49 | PASS | PASS |
| j4_cable, loop | FAIL: 3.89 mm free, needs 6.98 | **FAIL: 6.89 mm free, needs 6.98** | PASS: 8.89 mm |
| ufl (J2 under: ESC battery lead P1 below FC D6) | FAIL: 0.69, needs 1.38 | PASS | PASS |
| **stack_fit** | **FAIL (8)** | **FAIL (1)** | **PASS** |

- **Minimum gap 8.09 mm, set by the cable loop.**
  - Both mouths face +x, into the board: FC J4 at (106.3, 117.7) on the bottom face, ESC J4 at (110.4, 117.7) on the top
    face, 4.10 mm apart.
  - The cable leaves both plugs inward and turns at x 116.5 to 119-122, under FC D2 (SOD-323, 1.11 mm).
  - Needed: 6.98 + 1.11 = 8.09 mm. Of the standard M3 standoff lengths (5, 6, 7, 8, 10 mm), only 10 mm passes.
- **Also limiting at 5 mm**, as before: J4 over J4 (2.96 + 2.96 mm, the bodies overlap 0.86 mm in plan), and the FC J4
  over the ESC motor 4 wire pads P12-P14 (0.44 mm clear).
- **The FC leg** runs between the ESC J4 and plug (top z 2.96) and FC C44 / D2. At 5 mm that leaves 0.93 mm; it needs
  1.49 (wire 0.8 + 0.69).
- **Cable length between housings:** 22.3 mm at 5 mm, 15.2 mm at 8 mm, 18.4 mm at 10 mm. All of it now lies inside the
  stack, none of it past the edge.
- **Assembly with inward mouths:** both plugs go in from the middle of the board, so the cable must be plugged into
  both boards before the FC is lowered on. The FC plug cannot be reached once the stack is closed.
- **Pin 1** is at y 114.2 on the FC and y 121.2 on the ESC. A 1:1 cable with loose wires works, as SWARM.md says.
- **For the next revision** (SPLIT.md's 23 Dec fix: FC J4 turned 180 degrees, ESC J4 on the front edge), the loop
  leaves the board and this limit goes away. The gate handles that: past the edge the loop is not checked against
  board bodies, only the frame is not modelled.
- **Assumptions unchanged from v1:**
  - the 5 mm standoff;
  - 0.69 mm clearance (IPC-6012 bow and twist, both boards);
  - SH wire O.D. 0.8 mm, bend radius at least 3 x O.D. = 2.4 mm;
  - mated plug stand-out 2.0 mm;
  - battery lead 14 AWG, motor leads 22 AWG;
  - heights marked ENVELOPE (L1, R1, SK6805).
  - **The bend radius is what sets the loop limit.** A what-if copy of the gate at 2 x O.D. (1.6 mm) brings the loop
    down to 5.38 + 1.11 = 6.49 mm. J4 over J4 then sets the minimum, 6.61 mm, so 7 / 8 / 10 mm pass. That is a looser
    figure than the stated rule, so the gate stays at 3 x; measuring the real cable's bend radius decides between them.

## 3. ESC thermal model on esc4/fin

`BC46_PART=esc python3 model/esc_thermal.py` and `model/esc_worst.py`. The inputs are re-measured on esc4/fin. The
all-in-one default is byte-identical to its stored results (cmp).

**What was measured:**
- **Battery entry vias:** 58 x 0.3 mm VBAT, up from 53, and 40 GND, taken at the 0.2 mm smallest GND drill.
  Source: loop/check_esc_current.py, 52 / 52 PASS.
- **Copper coverage, now per net** (zone of the net alone, used for resistance; esc2's first set used whole-layer
  totals):
  - VBAT: In3 68 %, In4 80 %. In2's new 1 % VBAT patch is not credited.
  - GND: In1 80 %, In2 69 %.
- **Whole-layer coverage** (used for heat capacity): F 73, In1 80, In2 74, In3 72, In4 80, B 61 %.
- **Geometry unchanged:** phases 3.11 mm FET to pad, 21 x 0.3 mm stitch vias, F ‖ B pours 3.10 mm wide; the nearest
  FET is 19.2 mm from R1.

**R_COPPER per motor, at 100 °C:**

| Item | esc2/hr | esc4/fin |
|---|---|---|
| R1 shunt (carries 4 i) | 1.00 | 1.00 |
| Entry vias | 0.48 | 0.47 |
| Plane spreading | 1.39 | 1.44 |
| FET terminal vias | 0.59 | 0.59 |
| Two phases | 0.85 | 0.85 |
| **Total (mΩ)** | **4.30** | **4.34** |

Fixed board heat 0.60 W. One cooled face, 2125 mm². Heat capacity 10.95 J/K. R_SPREAD 16.5 °C/W.

**Results:**

| Case | Steady board | Steady Tj | Burst Tj | Max continuous at 110 °C | Verdict |
|---|---|---|---|---|---|
| 4S, maximum RDS(on) (10 A / 15 A for 4 s) | 85.3 °C | 98.1 °C | 98.2 °C | 10.75 A (rating 10) | PASS |
| 2S, maximum RDS(on) at 4.5 V (8.5 A / 11 A for 4 s) | 83.4 °C | 96.4 °C | 97.6 °C | 9.25 A (rating 8.5) | PASS |
| 4S typical | 78.4 °C | 89.2 °C | 88.8 °C | 11.75 A | n/a |

- Dead time 123 ns against 200 ns: PASS. **esc_worst PASS.**
- Against esc2/hr: +0.1 °C at most. The extra entry vias offset the slightly thinner VBAT planes.
- **Still assumptions, bench to replace:**
  - lead conduction (R_WIRES) 12 °C/W, air coefficient h 60 W/m²K;
  - the top face gets no air under the FC;
  - the 1 oz spreading factor;
  - light-load buck efficiency 0.70.
