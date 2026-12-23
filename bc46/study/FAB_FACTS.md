# BC46 fab facts from JLC's quote configurator (21 Dec 2026)

Read on `cart.jlcpcb.com/quote` by selecting options only: no file uploaded, nothing saved to the cart, no account,
cookies declined. Prices are for **5 boards of 46 × 46 mm, one design**, before assembly and shipping, as shown that day.

## Stack-up JLC offers for BC46: JLC061612-1080 (6 layers, 1.6 mm, 1 oz outer / 2 oz inner)

| Layer | Material | Thickness |
|---|---|---|
| F.Cu (L1) | copper | 0.035 mm |
| prepreg | 1080 × 1 | 0.084 mm |
| prepreg | 1080 × 1 | 0.0535 mm |
| In1.Cu (L2) | copper | **0.061 mm** |
| core | "0.35 mm 2/2 oz without copper" | 0.35 mm |
| In2.Cu (L3) | copper | 0.061 mm |
| prepreg | 1080 × 1 | 0.0535 mm |
| prepreg | 7628 × 1 | 0.218 mm |
| prepreg | 1080 × 1 | 0.0535 mm |
| In3.Cu (L4) | copper | 0.061 mm |
| core | "0.35 mm 2/2 oz without copper" | 0.35 mm |
| In4.Cu (L5) | copper | 0.061 mm |
| prepreg | 1080 × 1 | 0.0535 mm |
| prepreg | 1080 × 1 | 0.084 mm |
| B.Cu (L6) | copper | 0.035 mm |

- It is the only stack listed for 6 L / 1.6 mm / 1 oz / 2 oz. Impedance control ±10 % (±5 Ω at 50 Ω or less) is
  offered on it.
- The dielectric εr values are not shown in the configurator; they come from JLC's impedance calculator.
- **The finished inner copper is 61 µm, not the nominal 70 µm.** `loop/check_esc_current.py` now uses 61 µm
  (`BC46_INNER_UM`; stricter). esc2/hr still PASSes:
  - VBAT plane spreading: 49.1 A continuous / 66.6 A burst, against limits of 40 / 60;
  - GND plane spreading: 45.7 / 61.9, a **1.9 A burst margin**;
  - with the earlier 70 µm the figures were 54.2 / 73.6 and 48.6 / 65.9.
- Via covering defaults to Epoxy Filled & Capped (POFV) on 6 L, at $0.00.

## Price: 5 boards, 46 × 46 mm, 6 L 1.6 mm, 1 oz / 2 oz, FR-4, standard build 7–8 days

| Min via hole / diameter | Line items | Board price |
|---|---|---|
| 0.3 mm / (0.4 / 0.45) | special offer $2.00, inner copper 2 oz $33.87 | **$35.87** |
| 0.25 mm / (0.35 / 0.4) | + material $3.36, via size $16.72, 4-wire Kelvin test $16.68 | $72.63 |
| 0.2 mm / (0.3 / 0.35): **BC46's 0.35 / 0.20 signal via** | + material $3.36, via size $16.80, 4-wire Kelvin test $16.68 | **$72.71** |

- **The small-drill surcharge is $36.84 per design, per order of 5**, about $74 for both boards. That answers the
  open question from `study/research/FAB_AND_SURVEY.md`.
- Going to 0.3 mm vias would remove it, but every via and its keep-out grows. On these boards that means a
  re-route from scratch. **Owner decision.**
- Not included: surface finish (ENIG is needed for the 0.5 mm-pitch QFN / LGA parts, and wasn't priced here),
  Standard PCBA, parts, the panel, shipping.

## RF feeds are not 50 Ω (found 21 Dec 2026, Phase 2)

- All 13 RF_NETS on `gens/fc7/hr` are routed at 0.10 mm, the default signal width.
  - PA_OUT changes layer to In2.Cu, and VTX_ANT to In3.Cu, through vias.
  - The longest run is SX_RFIO at 6.3 mm.
- **JLC's own impedance calculator** (jlcpcb.com/pcb-impedance-calculator, 21 Dec 2026; numbers typed in, nothing
  uploaded). The settings: 6 L, 1.6 mm, 1 oz outer, Coplanar Single Ended, 50 Ω, L1 over L2, 7.87 mil (0.20 mm) gap.
  - The calculator offers only 0.5 / 1 oz inner stacks, so JLC061612-1080 itself cannot be entered. Its L1-L2
    dielectric is what sets the width, and the 0.5 oz stacks give these points:

    | L1-L2 dielectric (JLC stack) | 50 Ω width |
    |---|---|
    | 0.0764 mm, 1080 RC67 (JLC06161H-1080) | 4.19 mil = 0.106 mm |
    | 0.0994 mm, 3313 RC57 (JLC06161H-3313) | 5.59 mil = 0.142 mm |
    | 0.1164 mm, 2116 RC54 (JLC06161H-2116A) | 6.72 mil = 0.171 mm |
    | 0.1834 mm, 3313 + 1080 (JLC06161H-3313C) | 10.36 mil = 0.263 mm |
    | 0.2104 mm, 7628 (JLC06161H-7628) | 12.04 mil = 0.306 mm |

  - BC46's JLC061612-1080 has 0.1375 mm (1080 0.084 + 1080 0.0535). Interpolating between 0.1164 and 0.1834 gives
    **about 0.20 mm for 50 Ω at a 0.20 mm gap.** The mixed prepreg (1080 has a high resin content, so a lower εr)
    makes this an estimate.
  - Industry practice: order impedance control (±10 %) and mark the RF_50 nets in the order notes; the fab then
    trims the width to its own stack.
- My closed-form coplanar estimate (`scratchpad/zcalc.py`) gave 0.28 mm, which is too wide against JLC's own model.
  The gate uses JLC's points, not that formula.
- **Target RF_50: 0.20 mm track, 0.20 mm gap to F.Cu GND, on F.Cu only (In1.Cu GND is the reference), with a GND
  via fence.**
  - Today's 0.10 mm tracks are about 65 Ω, extrapolating JLC's 0.106 mm at 0.0764 mm to h = 0.1375. That is
    |Γ| ≈ 0.13, a modest mismatch.
  - **The real fault is PA_OUT and VTX_ANT changing layer through 2 vias each, after the PA**, where it costs output
    power.
- Fix: re-route the RF chains by script at 0.20 mm on F.Cu, with no layer changes. RF parts sit in fixed patterns
  (`RF_PATTERN`), so the runs are short and known.

## rf_feed gate and fc8 (21 Dec 2026)

`loop/check_rf_feed.py` (run with kpy) treats an RF net as a transmission line when its routed length is over
lambda/10 (5.8 GHz: 3.0 mm; 2.4 GHz: 7.2 mm, eps_eff 3.0). Such a net must be F.Cu only with no via, 0.20 mm +/- 10 %,
In1.Cu GND under every point, F.Cu GND beside it for 80 % of its length, and a GND via within 1.2 mm on each side at
least every lambda/20.

| Board | Transmission-line nets | Result |
|---|---|---|
| fc7/hr | PA_IN, PA_OUT, VTX_ANT, VTX_ATT_IN, VTX_ATT_OUT, VTX_PAOUT | FAIL 6: 0.10 mm, vias after the PA, no coplanar GND |
| fc7/rf (rf_route.py) | same | FAIL 6: VTX_ANT 10.8 mm detour, fence gaps to 9.7 mm |

The ELRS (2.4 GHz) nets are all under lambda/10 and stay lumped.

Cause: placement, not routing. The attenuator column C59 / R41 / C60 stood upside down (each net looped round its own
part); FL1's PA_OUT pad faced away from the PA and J2's signal pad faced west, so VTX_ANT doubled back under U15.

Owner choice (21 Dec 2026): **fc8, RF template + re-route.** `gen/bc46.py` floor fc8 = fc7 + C59 / R41 / C60 turned
180, FL1 vertical at (17.3, 37.15) rot 270, J2 at (17.3, 41.1) rot 270. `tools/rf_template.py` (pre-DSN hook,
`gens/fc8/gen/pre_dsn.sh`) routes the 6 nets first: 0.20 mm F.Cu, 45-degree corners, no via, locked; clears builder
fan-out in the corridor; adds a GND fence where it fits (not in or near any non-GND pad: a via on a pad takes the
pad's net in KiCad, found the hard way); and refuses to save if a template track is in a new DRC violation. Then the
RF_50 netclass and the rf_50_gap zone rule. Template lengths: VTX_PAOUT 4.5, ATT_IN 2.2, ATT_OUT 2.6, PA_IN 2.3,
PA_OUT 2.5, VTX_ANT 1.9 mm. Y2 (OSD crystal) stays 1.5 mm from the PA output side: accepted by the owner for the first
boards, 23 Dec 2026 (`study/RELEASE_r1.md`).

### rf_feed length = longest path (owner, 22 Dec 2026)

A net's electrical length is now the longest of the shortest copper paths between any two of its pads (Dijkstra over
the track graph), not the sum of its copper; width, layer, reference, coplanar and fence checks still cover every
segment. fc7/hr still FAILs all 6 VTX nets under it (the gate keeps catching the bad layout).

| fc8/hr | path | copper | result |
|---|---|---|---|
| SX_RFIO | 7.0 | 7.3 | lumped (limit 7.1) |
| VTX_PAOUT | 4.5 | 4.9 | FAIL: coplanar GND 28 % (width, F.Cu, no via, In1 reference, fence all pass) |

VTX_PAOUT's longest pair is C59 to L2 through the tie at RTC6705 pins 34 / 35. My earlier "about 2.5 mm" estimate was
wrong. Without flanking GND the 0.20 mm line is microstrip, about 62 ohm by the Hammerstad formula (h 0.1375,
eps_r 3.9): reflection 0.11, mismatch loss about 0.05 dB over 4.5 mm. A straight C59-L2 line at y 28.75 with the pins
dropped onto it would be about 3.5 mm, still over 3.0. Owner decision pending: waiver or a further layout change.

**Waiver recorded (owner, 22 Dec 2026):** VTX_PAOUT coplanar check, floor 28 %, in `gen/rf_waivers.json` (the gate
reads it). It waives that one check on that one net only: any other failing check, or coverage under 28 %, FAILs.
fc8/hr: rf_feed PASS with 1 waiver. Tested: fc7/hr still FAILs 6 (its VTX_PAOUT at 17 % is under the floor); the
floor raised to 40 % FAILs fc8. To list in study/RELEASE_r1.md with the other owner decisions.
