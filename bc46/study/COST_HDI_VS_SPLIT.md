# BC46: HDI single board vs FC + ESC split, cost estimate (15 Dec 2026)

Estimate only. No quote was requested and no files were uploaded. Lot: 5 assembled boards (sets) at JLCPCB.
Parts cost is left out: it is about the same either way (the split adds one connector pair and a few
duplicated passives, about $1-2 per set).

## Inputs
- Part counts from gen/bc46.py: 369 fitted parts, 96 unique BOM lines, 1901 pads. The four ESC blocks are 188
  parts (4 x 47) and 19 of the BOM lines.
- JLC Standard PCBA fees, help/article/pcb-assembly-price, updated 22 Oct 2026: setup $51.12 for both sides,
  stencil $16.42 for both sides, feeder loading $1.53 per unique part, $0.0016 per joint.
- JLC HDI: capabilities page lists 1/2/3-step HDI, 0.075-0.125 mm laser blind vias, no published price; HDI
  "typically require[s] DFM review". 8-32 layer PCBA gets at most a $9 coupon; 1-6 layer gets coupons for the
  setup fee.
- Bare-board prices: no JLC price for this stack-up. 6 L 46 x 46 x 5 pcs about $60-70 (earlier estimate, 2 oz
  inner and 0.20 mm drill keep it off the $2 promo). 8 L 1+6+1 HDI x 5 pcs: third-party estimates only,
  $150-350 (AtlasPCB, a competing fab, puts 1+6+1 at about 1.4-1.9x a through-via 8 L board).

## Estimate, 5 sets

| | A: one board, 8 L HDI | B: FC board + 4-in-1 ESC board, both 6 L through-via |
|---|---|---|
| Bare boards | $150-350 (quote after DFM review) | 2 x $60-70 = $120-140 |
| Assembly fees | $230 (one double-sided order) | $316 (FC $197 + ESC $118, two setups and stencils) |
| Interconnect | none | about $10 (connector pairs, 8 standoffs or a harness) |
| Total before parts | **$380-580** | **$450-470** |
| Per set | $76-116 | $90-94 |

## What the money does not show
- A: still not proven routable. OpenAIO (8 L HDI 1+6+1, 35 mm, fewer parts and no VTX) still needed hand finishing.
  Needs new rules, microvia footprints and router support for blind vias (route_grid.py assumes through vias).
  Engineering review adds days. The single-board, 46 mm, 5-in-1 goal is kept.
- B: each board is about 190-200 parts on 46 x 46, about half BC46's density, the range where 6 L through-via
  boards ship commercially. Needs a schematic split, a board-to-board pinout (VBAT, GND, 4 motor signals,
  telemetry, current sense) and two placements. Adds about 3-5 g and stack height. It is no longer a 5-in-1.
- At higher volume B's fixed fees spread out and A's bare-board premium stays; B gets cheaper per set.
