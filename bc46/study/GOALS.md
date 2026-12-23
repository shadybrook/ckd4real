# BC46 goals, measured (14 Dec 2026)

Written before the parallel generations start, so every later result is judged against fixed numbers.

## Baseline G0 (today's working board, `cad/`)

| Item | BC46 | OpenAIO (reference) |
|---|---|---|
| Outline | 46 x 46 mm (2116 mm²) | 35.4 x 35.4 mm (1253 mm²) |
| Parts | 418 (0.20 / mm²) | 343 (0.27 / mm²) |
| Pads / nets | 1901 / 395 (0.90 pads / mm²) | not stated |
| Layers | 6, through vias only | 8, HDI 1+6+1 (microvia, buried, through) |
| Copper | 1 oz outer, 2 oz inner | 1 oz on all layers |
| Track / space | 0.10 outer, 0.15 inner | 0.09 everywhere |
| Signal via | 0.35 / 0.20, hole-to-copper 0.25 | microvia 0.25 / 0.10, buried and through 0.33 / 0.15 |
| OSD | AT7456E chip | software (RP2354 PIO) |
| Routing | Freerouting 7 passes, repair pass pending | Freerouting -mp 20 plus ~20 scripted clean-up passes |
| End state | **187 unconnected, 88 hole_clearance**; Freerouting pass 4: 212 unrouted | DRC 0 errors, 2 unconnected (GND fragments) |

Opens by block (187 items):

| Block | Items | Nets |
|---|---|---|
| power rails (V5, VBAT, LDO_IN, 3V3 family) | 56 | 10 |
| ESC 1 / 2 / 3 / 4 | 17 / 18 / 19 / 16 | 10 / 10 / 12 / 10 |
| FC other (UARTs, motors, LEDs, SWD, boot) | 24 | 21 |
| VTX and OSD | 17 | 15 |
| FC sensors and flash | 10 | 7 |
| ELRS | 10 | 7 |

BC46 has fewer parts per mm² than OpenAIO, but each of its vias blocks all six layers, and its inner layers run
at 0.15 mm. Its problem is the stack-up and via technology, not the outline size.

## What "done" means
- KiCad DRC: 0 errors and 0 unconnected (any zone fragments listed by name).
- ERC 0, schematic parity 0.
- rf_isolation and placement_local PASS.
- esc_current judged against the owner's rating (10 A continuous at 20 °C rise, 15 A for 4 s); never loosened.
- A JLC-standard process, with the stack-up price stated.

## Realistic route to done
1. Autorouter to **40 opens or fewer, with 0 hole errors**.
2. Then scripted finish passes, as OpenAIO did.

An autorouter alone reaching zero is not the target: no reference board did that.

## Decision gate after Generation 1
- Screen = Freerouting `-mp 4` on the full board; baseline 212 unrouted at pass 4.
- If the best generation is **below 100 unrouted at pass 4**, it goes forward to Generation 2: a full run, repair
  and finish passes.
- If not, stop. The owner gets the scope-cut and stack-up cost data before any more runs.

## Honesty rules
- Every number in a report comes from a tool output file, named.
- Each generation states its hypothesis before running. Its result says confirmed or refuted, with the number.
- A gate that fails is reported as failed; thresholds are never moved to make a generation pass.

## Fab and survey facts (research/FAB_AND_SURVEY.md, R2; sources are in that file)
- No open board found matches BC46's density and content.
  - The only 6-layer through-via AIO is p4eregrine: 40 mm, 2-3S, 1 oz / 0.5 oz, filled via-in-pad, 0.45 / 0.25
    vias kept to avoid fees.
  - OpenAIO is HDI and hand-routed, and is not yet manufactured.
- 10 A per motor at this size is unproven in open designs.
  - OpenESC (40 A) uses 2 oz outer / 1 oz inner and has no FC on board.
  - Our 1 oz outer / 2 oz inner choice is the reverse of what the references do.
- JLC:
  - 0.09 / 0.09 mm minimum at 0.5 / 1 oz;
  - holes under 0.3 mm, and 0.2 mm holes with vias under 0.45 mm, "will cost more", with no figure published.
    **The 0.35 / 0.20 via likely carries a surcharge; it must be priced in the quote tool.**
  - Epoxy-filled via-in-pad (POFV) is standard on 6+ layers, and a JLC blog says it is free there.
  - 8-layer and HDI prices are quote-only.
- Owner actions before any order: JLC quote-tool prices for
  - 6-layer with 2 oz inner;
  - 8-layer;
  - the 0.20 mm drill surcharge.
