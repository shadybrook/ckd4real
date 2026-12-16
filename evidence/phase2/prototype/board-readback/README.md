# Step 3: active board readback

VERIFIED. KiCad 10.0.8 read `cad/Quad-FC-RevB.kicad_pro`, `.kicad_sch`, and `.kicad_pcb` from a temporary copy on 9 December 2026. Nothing in `cad/` was written. The three files' SHA-256 values matched before and after the run.

| File | SHA-256 |
| --- | --- |
| `Quad-FC-RevB.kicad_pcb` | `fd239e6ac815bebfce922110715977dd03b91a1f0eabe43169a8d03435d03964` |
| `Quad-FC-RevB.kicad_sch` | `e45096dc687167de65b343e2e7ed24f6b8ef94c97bc927bf4e58bfcf33698e3b` |
| `Quad-FC-RevB.kicad_pro` | `204a8f7b49ec69fedb5c958d1a05ecafa003cf032bdb7d8a95deab751c0dafb7` |

## Gate results

- **ERC** ([erc.json](erc.json)): 0 errors and 4 pin-type warnings. The warnings are the strap pins U2 pin 9, U3 pin 5, and U4 pins 3 and 7. [Strap dispositions](../../../phase1/schematic-capture.md) document them as operating-mode straps.
- **DRC** ([drc.json](drc.json)): zones were refilled and the project rules applied. It reported 0 violations, 0 unconnected items, and 0 schematic parity discrepancies.
- **Match to the earlier clean checkpoint:** these counts match [current-cad](../../current-cad/README.md), which recorded the same result for the rev-b commit `2bbc291` geometry.

## What the board holds

- **Motor series resistors:** R1 to R4 are 33 Ω 0603, between U1 pins 63 to 66 and J2 pins 2 to 5. R5 to R8 are 100 kΩ pull-downs on the ESC side. TP22 to TP25 sit on the ESC side. The locked rating is 470 Ω, so R1 to R4 change in step 5.
- **Sense switch:** absent. The board has no ADG7421F, divider, or clamp. TP10 (`VMON_ADC`) and TP11 (`IMON_ADC`) go straight to U1 pins 15 and 16. Pack voltage and the ESC current lead stay off these pads.
- **Motor isolation switch:** absent. The board has no TMUX1511, and J2 connects to the 33 Ω resistors directly.
- **Power parts:** U5 AP7361C-33FGE-7 on the U-DFN3030-8E footprint, U6 LM66100, U9 TPS630701, and U7, U10, U11 TPS2553. These are the parts the locked ratings describe.
- **AP7361C exposed pad:** pad 9 is GND, 1.60 × 2.35 mm. No via falls inside it. The nearest GND vias are 1.64 mm and 1.65 mm from the pad centre, outside the pad. Step 9 records this as the via-field finding. The current board cannot go to the fab export until a via field is added.

The ratings were written for this board: 33 Ω fitted, sense and isolation switches absent, U-DFN regulator fitted. No reconcile is needed before step 4.

## Inputs for steps 4 and 5

Both are now in the checkout, copied unchanged from the rev-b workspace:

- **Sense candidate:** [sense-source-current.patch](../../sense-routing/sense-source-current.patch). It uses ADG7421FBCPZ (U20), BAV199S-Q (D20), 56.2 kΩ + 56.2 kΩ over 10 kΩ, and 15 kΩ over 27.4 kΩ, all with 100 kΩ bias. These match `LOCKED_RATINGS.md`. It applies cleanly to the active `cad/build_layout.py` and `cad/capture_schematic.py`.
- **Protection candidate:** [protection-source.patch](../../port-routing/protection-source.patch). It uses TMUX1511RWBR (U30) and TPD4E05U06 clamps. It applies cleanly on its own, but it keeps 33 Ω. Step 5 must change that to 470 Ω.
- **The two patches don't stack textually.** Step 5 merges the protection change by hand onto the clean sense result.
- **Footprints:** all five candidate footprints are now in `cad/Quad_Libraries.pretty/`. The active board doesn't use them.
- **Router:** `cad/route_layout.py` is a Python router that needs numpy and scipy. No external tool is required.

Each candidate already had three routed attempts on the old floorplan. Sense ended with 7 opens around the U20 VDD escape. Protection ended with 9 opens around U30. Under the design standards those floorplans are finished. Steps 4 and 5 are new placements, with one route each.
