# What each candidate board can be: heat, current, height, mass, frames, cost (23 Dec 2026)

Candidates: **A** all-in-one 46 mm (A8 = 8 layers, A6 = 6 layers), **B** FC + ESC pair 46 mm (finished), **C** pair 40 mm,
**D** pair 36 mm, **E** pair 32 mm (25.5 mm mount, reference only). Nothing outside `gens/limits/` was changed. No gate was moved.
Marks: MEASURED = tool output on a board file; MODEL = calculated; PUB = read on the maker's or fab's page; EST = my estimate.

## Summary table

| | Hottest FET, 10 A x 4, 4S (gate 110 C) | Largest continuous current at 110 C (margin over 10 A) | Height | Mass | 30.5 mm M3 frame fit | Fees + bare boards per set, 5 / 50 sets |
|---|---|---|---|---|---|---|
| **B** pair 46 | **98.2** (2-D: 100.5) PASS | 10.9 A (+9 %) | 16.1 mm | ~25 g | likely: slightly over the largest 30.5 mm ESC found (45.6 x 44); no frame publishes a width limit | $122 / $17.5 |
| **C** pair 40 | **107.9** (2-D: 110.7) PASS by 2 C, inside model error | 10.15 A (+1.5 %) | 16.1 mm (15.1 if 6 mm standoffs pass) | ~20 g | likely, usual size for this mount | $122 / $17.2 |
| **A8** all-in-one 46 | **89.7** both faces in full air PASS; 108.1 if one face gets still air PASS by 2 C; 118.0 one face only FAIL | 12.1 / 10.2 / 9.35 A | 7.5 mm | ~13 g | likely, as B | $101 / $12.5 |
| **A6** all-in-one 46 | 90.4 both faces PASS; 119.1 one face only FAIL | 12.0 / 9.3 A | 7.5 mm | ~13 g | likely, as B | $72 / $9.4 |
| **D** pair 36 | **115.5** (2-D: 120.8) FAIL | 9.6 A (-4 %) | 16.1 (15.1) mm | ~17 g | likely; holes 2.75 mm from the edge | $122 / $17.1 |
| **E** pair 32 | **124.4** (2-D: 132.2) FAIL | 9.1 A (-9 %) | 16.1 (15.1) mm | ~15 g | no (25.5 mm mount) | $121 / $17.0 |

Costs leave out parts, shipping, duty and X-ray. Parts are about equal for all, so they shrink the relative gaps.

**Ranking: B, C, A8, A6, D, E.** Reasons at the end.

**Fix before ordering B:** its ESC passes the current gate only because one stray via moves the gate's first circle outward. Inside
it, the VBAT copper is up to 23 % short (section 2).

## 1. Heat (MODEL; medium confidence in the order, low in the absolute temperatures)

**How the model uses area.** `model/esc_thermal.py` makes the board one lump: R_board = 1 / (h x A + 1 / R_WIRES), A = one face
(the FC shadows the other), h = 60 W/m2K, R_WIRES = 12 C/W, ambient 30 C, maximum datasheet RDS(on). Then
Tj = board + FET loss / 3 x 16.5 C/W. My copy (`size_thermal.py`) gives 98.1 / 98.1 C at 46 mm, the same as `model/esc_worst.py`.
For other sizes: same parts and losses; the void area in the copper stays constant, so coverage falls; heat capacity follows area.

| ESC of the pair | board | Tj 10 A | Tj 15 A 4 s | max continuous | max 4 s | 3S Tj 10 A | 2S Tj 10 A | 2S max cont / 4 s |
|---|---|---|---|---|---|---|---|---|
| 46 mm | 85.3 | 98.2 | 98.2 | 10.9 A | 17.3 A | 97.5 | 119.8 | 9.4 / 13.3 A |
| 40 mm | 95.0 | 107.9 | 105.8 | 10.15 A | 15.8 A | 107.2 | 132.4 | 8.8 / 11.8 A |
| 36 mm | 102.7 | **115.5** | **112.0** | 9.6 A | 14.6 A | 114.8 | 142.3 | 8.3 / 10.5 A |
| 32 mm | 111.6 | **124.4** | **119.4** | 9.1 A | 13.2 A | 123.6 | 153.7 | 7.9 / 9.0 A |

- 2S at 10 A fails at every size, but the owner's 2S rating is 8.5 A / 11 A for 4 s: 46 and 40 mm pass it, 36 and 32 mm do not.
- With typical RDS(on) the 4S figures are 89.2 / 97.7 / 104.4 / 112.3 C.
- 2-D check (`heat2d.py`, heat spreading in the real copper): 100.5 / 110.7 / 120.8 / 132.2 C. The lump reads 2 to 8 C low, so
  **40 mm sits on the gate.**

| All-in-one 46 mm, VTX 200 mW (4.5 W of FC-side heat added) | board | Tj 10 A | Tj 15 A 4 s | max cont / 4 s | 2S max cont |
|---|---|---|---|---|---|
| 8 L, both faces h 60 | 76.9 | 89.7 | 97.6 | 12.1 / 17.4 A | 10.4 A |
| 8 L, one face h 60, other h 15 | ~95 | 108.1 | not run | 10.2 A | not run |
| 8 L, one face only | 105.2 | **118.0** | **117.9** | 9.35 / 13.3 A | 8.1 A |
| 6 L, both faces / one face | 77.5 / 106.3 | 90.4 / **119.1** | 98.2 / **118.8** | 12.0 / 9.3 A cont | 10.35 / 8.0 A |

- At 40 mm the 8 L all-in-one gives 100.4 (two faces) / 131.2 C (one face); at 36 mm 109.4 / 141.7 C.
- VTX at 25 mW: 88.0 C; pit mode: 81.0 C (two faces).
- **The FC chips share that hot board.** STM32G473, BMI270 and SE5004L are 85 C parts (the last two from distributor listings). The
  board average reaches 85 C at 11.2 A (two faces) or 7.8 A (one face). In 2-D the copper under the VTX PA is already 85.1 C at
  10 A with two faces, and 114 C with one. The pair keeps these chips on a cooler board: 61 C (46 mm), 71 C (40 mm), 81 C (36 mm).
- **Like for like.** The pair's ESC has one face to the frame and one to the FC; the all-in-one has one face open. If the frame
  side and the FC gap each get only h 15, the 46 mm pair reads 122.1 C (FAIL) and the all-in-one 108.1 C. The all-in-one is not the
  hotter ESC; it is the hotter home for the FC chips.

**Sensitivity**, 4S Tj at 10 A:

| Change | 46 | 40 | 36 | 32 | A8 two faces | A8 one face |
|---|---|---|---|---|---|---|
| base (h 60) | 98.2 | 107.9 | 115.5 | 124.4 | 89.7 | 118.0 |
| still air, h 15 | 144 | 152 | 157 | 163 | 151 | 180 |
| h 30 | 122.1 | 131.7 | 138.7 | 146.5 | 118.0 | 150.6 |
| h 90 | 85.3 | 94.1 | 101.4 | 110.1 | 76.9 | 100.6 |
| same air speed (h up as side^-0.5) | 98.2 | 105.4 | 111.2 | 118.1 | - | - |
| air 5 m/s, plate and wire formulas | 93.8 | 98.0 | 101.2 | 104.7 | 91.2 | 109.7 |
| air 10 m/s, same | 84.4 | 88.3 | 91.2 | 94.5 | 81.2 | 97.6 |
| wires 8 / 18 C/W instead of 12 | 89.0 / 106.5 | 95.6 / 119.8 | 100.6 / 130.6 | 106.2 / 143.7 | 84.5 / 93.9 | 105.6 / 129.4 |
| ambient 40 C | 108.2 | 117.9 | 125.5 | 134.4 | 99.7 | 128.0 |

Airflow is worth more than 6 mm of board. Treating the motor and battery wires as fins gives 5.5 to 6.8 C/W at 3 to 10 m/s, so
12 C/W is conservative. A thermocouple on a 46 mm board in flight would settle C and D.

**Bench warning, every size.** FC board alone, still air, VTX at 200 mW: 93 / 113 / 132 / 159 C at 46 / 40 / 36 / 32 mm (25 mW:
84 / 101 / 118 / 141). Use pit mode or a fan on the bench. The all-in-one reads 61 to 69 C, helped by its wires.

## 2. Battery current through the planes

`loop/check_esc_current.py` (IPC-2221, 20 C rise continuous, 40 C burst) checks each FET's VBAT and GND vias, each phase's vias and
pour, the battery entry vias, and the plane copper on every circle around the entry (40 A / 60 A).

MEASURED: **B passes 52 / 52** (`esc_current_46.out`). Tightest: VBAT planes 46.6 / 40 A, GND planes 45.7 / 40 A, GND terminals
11.8 / 10 A, both planes at a circle only 4 to 5 mm from the entry.

**But B's VBAT result hides a shortfall** (`esc_current_circles.py`, `esc_circles_46.out`). The gate starts its circles 0.5 mm outside
the farthest entry via. 52 of the 53 VBAT vias lie within 2.73 mm of the centre and one lies at 4.68 mm, so the gate starts at 5.18 mm.
At the circles it skips, from r 2.75 to 4.25 mm, the VBAT copper is short. Worst, at r 3.25 mm: 33.5 A against 39.2 A continuous and
45.4 A against 58.9 A burst. GND has no such gap. The esc40 worker found the same cause and cured it at 40 mm with 12 more VBAT vias
and VBAT pours on F and B in front of the shunt (`gens/esc40/REPORT.md`). B needs the same cure. The neck is short and IPC-2221 is
conservative, so this is a missed margin, not a predicted burn-out. The gate should ignore outlying vias when it picks its first circle.

- **Does not shrink with the board:** entry vias (53 VBAT, 40 GND), 12 x (8 VBAT + 5 GND) terminal vias, phase stitching, 3.1 mm
  phase pours, and the tightest plane circle. They take the same area on a smaller board, so voids take a bigger share.
- **Shrinks:** the copper across mid-board to the two far ESCs (need 20 A / 30 A). MODEL, two planes: 63 / 52 / 44 / 34 A
  continuous at 46 / 40 / 36 / 32 mm. One plane: 33 / 28 / 25 / 20 A. So with two planes per net, heat runs out before copper does.

MEASURED on the **placed, unrouted** all-in-one start boards (newer boards may differ):

| | A8 (`aio4/start0`) FAIL 14 | A6 (`aio1/start0`) FAIL 1 |
|---|---|---|
| VBAT planes | **24.5 / 40 A FAIL**: only In4 carries VBAT | 51.9 / 40 A |
| GND planes | **39.0 / 40 A FAIL** | **25.5 / 40 A FAIL**: only In1 plus slivers of F and B |
| FET GND terminals | **all 12 FAIL**, 7.7 to 9.6 / 10 A (4 to 5 vias) | pass |

One inner layer at 80 % copper needs a 21.8 mm radius to carry 60 A; two need 8.4 mm, three 4.8 mm. **The all-in-one needs two
inner layers of VBAT and two of GND near the battery entry**, which takes signal layers away.

## 3. Height, mass, thinner boards

- Tallest parts (MEASURED): ESC top 3.20 (battery wire), bottom 2.44; FC top 3.50 (USB-C), bottom 2.96 mm.
- Pair = 2.44 + 1.6 + 7 + 1.6 + 3.5 = 16.14 mm. All-in-one = 2.44 + 1.6 + 3.5 = 7.54 mm. Screw heads and frame-side gap not included.
- 7 mm standoffs: on B the stack gate needs 6.61 mm, set by J4 above J4. With the J4s apart, as the rulebook now asks, the sum of
  heights falls to ~5.6 mm, so **6 mm standoffs look possible at 40 and 36 mm** (EST; run the gate on the real boards).
- **Stack gate on B at 7 mm reports FAIL (6)** (`stack_46_gap7.out`): the six `Fiducial_1mm_Mask2mm` have no entry in its height
  table. Every gap check passes. Its cable result is void (rulebook, J4 correction), so B's cable is not verified.

Mass (EST, about +-15 %; copper from the board files, parts from typical weights; no battery or motor wires), grams:

| PCB thickness | A8 | A6 | B | C | D | E |
|---|---|---|---|---|---|---|
| 1.6 mm | 13.1 | 12.8 | 25.3 | 20.4 | 17.4 | 14.8 |
| 1.2 mm | 11.5 | 11.3 | 22.3 | 18.0 | 15.6 | 13.3 |
| 1.0 mm | 10.8 | 10.5 | 20.7 | 16.9 | 14.6 | 12.6 |

- **1.2 mm, 6 layers: JLC offers it** with 1 oz / 2 oz copper as JLC061212-1080 (PUB), at the same price as 1.6 mm. L1-L2 stays
  0.1375 mm, so the 50 ohm width holds. It saves 0.8 mm and 2 to 3 g per pair. Stiffness is not checked.
- 1.0 mm, 6 layers: offered with a $99.77 stack-up fee per design. Not worth it.
- **8 layers, 1.6 mm, 2 oz inner:** only JLC081612-1080 was offered. Its L1-L2 is 0.2275 mm, so a 50 ohm line would be about
  0.33 mm wide, not 0.20 (EST). **The VTX and ELRS RF template must be redone for A8.** 8 L at 1.2 mm was not checked.

## 4. Frames and 30.5 mm stacks

| Frame (maker's data) | Size | Mount | Stack height limit |
|---|---|---|---|
| iFlight AOS 5 V5.1 [1] | 5" | 30.5 and 20 | 20 mm |
| iFlight Nazgul ECO XL5 [2] | 5" | 30.5 and 20 | 22 mm |
| iFlight Afterburner 5 [3]* | 5" | mount not read | 13.5 mm |
| GEPRC MK5 [4] | 5" | 30.5 | not published |
| SpeedyBee Mario 5 [5]* | 5" | 30.5 M3 | 23 to 31 mm |
| Diatone Roma F5 V2 [6]* | 5" | 30.5 M3, 20 | not found |
| Diatone Roma F4 [7]*, F35 [8]* | 4", 3.5" | 30.5 M3, 20 | 25 mm |
| SpeedyBee Bee35 [9] | 3.5" | 20 / 25.5; 30.5 marked not recommended | - |

\* read from a search result of the maker's page; the page itself refused or was missing.

- No 3" frame with a 30.5 mm mount was found. iFlight AOS 3.5, GEPRC CL35 V2 and Flywoo Explorer LR4 do not take it.
- The 16.1 mm pair fits the 20 to 31 mm frames but not the Afterburner. The all-in-one fits all of these heights.
- **No maker publishes a maximum board width, so 46 mm is not confirmed on any frame.** The evidence that it is usable: 30.5 mm ESCs
  are sold at up to 45.6 x 44 mm. Check the side clearance on the owner's frame, because the motor wires leave at the sides.

30.5 mm products (PUB): SpeedyBee BLS 55A ESC 45.6 x 44 x 8 mm, 23.5 g, 55 A, with FC 41.6 x 39.4 mm, 10.5 g [10]; SpeedyBee OX32 55A
40.9 x 44.9 x 8 mm with heatsink, 19.1 g, FC 39 x 39, 8.1 g [11]; GEPRC BLS50A 42.9 x 39.7 mm, 13.7 g, 50 A, FC 36.8 x 36.8, 7.7 g [12];
Foxeer Reaper 55A 42.5 x 42 x 5.5 mm, 14.6 g, 55 A, FC 37 x 37, 8.4 g [13]; Holybro Tekko32 50A 45 x 37 x 6 mm, 13.8 g [14]*.
**Typical: ESC 40 to 46 mm, 14 to 24 g; FC 37 to 42 mm, 8 to 10 g.** 40 mm is the usual size, 46 mm the upper end.

## 5. Cost (before parts, shipping, duty, X-ray)

Method of `study/COST_HDI_VS_SPLIT.md`, in `cost.py`. JLC Standard PCBA needs at least 70 x 70 mm, so boards go two to a panel.

- **PUB, JLC configurator, nothing uploaded** (1 / 2 oz, 0.2 mm vias, ENIG), 5 panels / 25 panels: 6 L 46 mm $128.25 / $164.75;
  6 L 40 mm - / $157.82; 6 L 36 mm $126.11 / $154.08; 8 L 46 mm $275.24 / $319.26 (includes a stack-up fee of about $84).
- **PUB, JLC fee page, updated 22 Oct 2026:** set-up $51.12, stencil $16.42, feeder $1.53 a line, joint $0.0016 (lower in volume),
  fixtures $16.42.
- **MEASURED:** FC 75 lines, 646 joints; ESC 31, 764; all-in-one 87, 1349.
- **EST:** 40 mm at 5 panels and all of 32 mm (interpolated); $2 a set for cable and standoffs; 6 boards assembled for 5 sets (if JLC
  insists on all 10, add a few dollars of joints and the extra parts).

| | 5 sets: boards + assembly + link = total | per set | 50 sets | per set |
|---|---|---|---|---|
| A8 | 275 + 231 + 0 = $506 | $101 | $625 | $12.5 |
| A6 | 128 + 231 + 0 = $359 | $72 | $470 | $9.4 |
| B | 256 + 346 + 10 = $612 | $122 | $874 | $17.5 |
| C | 254 + 346 + 10 = $609 | $122 | $860 | $17.2 |
| D | 252 + 346 + 10 = $608 | $122 | $853 | $17.1 |
| E | 251 + 346 + 10 = $607 | $121 | $849 | $17.0 |

- **Board size barely changes the cost; the number of boards does.** The all-in-one saves about $21 (8 L) or $51 (6 L) a set at 5,
  and $5 to $8 at 50.
- The older notes are low: `FAB_FACTS.md` $72.71 has no ENIG, and the $60 to 70 in the cost study was an estimate.
- Parts were not priced.

## 6. Against products on sale (makers' own claims)

| Product | Size, mass | Current per motor | Has | Price |
|---|---|---|---|---|
| **B** (ours, MODEL) | 46 x 46 x 16 mm, ~25 g | 10 A / 15 A 4 s, 2-4S | FC, OSD, ELRS, 200 mW VTX, baro, flash, ESC | - |
| **A8** (ours, MODEL) | 46 x 46 x 7.5 mm, ~13 g | same target | same, one board | - |
| GEPRC TAKER F405 20A ELRS AIO [15] | 31.5 x 31.5 mm, 7 g | 20 / 25 A, 2-4S | OSD, ELRS, flash; no VTX | listed as a range to $69.99 |
| HGLRC SPECTER 15A ELRS AIO [16]* | 42.5 x 42.5 mm, 6.9 g | 15 / 18 A, 2-4S | ELRS, flash; no VTX | not read |
| JHEMCU F411ELVTX [17] | 30 x 30 mm, 4.4 g | 12 A, 1-2S | OSD, ELRS, 400 mW VTX; no baro or flash | not read |
| SpeedyBee F405 AIO 40A [18] | 33 x 33 x 8 mm, 13.6 g | 40 / 45 A, 3-6S | OSD, baro; no receiver or VTX | $55.99 |
| GEPRC TAKER F405 50A stack [12] | FC 36.8, ESC 42.9 x 39.7 mm, 21.4 g | 50 / 55 A | OSD; receiver and VTX separate | $34.99 to 66.99 |
| SpeedyBee F405 V5 OX32 stack [11] | FC 39, ESC 40.9 x 44.9 mm, 27.2 g | 55 A | OSD, baro; receiver and VTX separate | $93.99 |

- **None publishes its layer count.** The makers' test conditions are not known, so their amps and ours do not compare directly.
- On amps per gram we lose to all of these. What ours has is 2-4S with ELRS, VTX, OSD, baro, flash and ESC together.
- **That mix is rare but not unique.** HGLRC sells a SPECTER F411 12A AIO with ELRS at $77.99 [19]*, and its Draknight kit page
  describes a 2-4S SPECTER12 AIO with a built-in 25 to 400 mW VTX [20]*. A retailer lists it at 32 x 32 mm and 5.6 g. That is the
  closest rival to A8; I could not open its page to check OSD, baro or flash.

## Ranking and reasons

1. **B, pair 46 mm.** The only finished design (rulebook: 0 opens, 0 DRC), once the VBAT neck above is fixed. Coolest pair, 9 % current margin, passes 2S, about
   the outline of the largest ESCs sold. Costs: heaviest and tallest. Open: J4 cable, the fiducial entry in the stack gate.
2. **C, pair 40 mm.** Same cost, about 5 g lighter, the usual size. Passes by 2 C in the lump and misses by 0.7 C in 2-D, so call it
   10 A only after a temperature measurement, or add a heatsink. When this was written the FC had 9 opens and the ESC was being placed.
3. **A8, all-in-one 8 L.** Half the mass and height, cheaper, and its ESC runs no hotter than the pair's in like air. Against it: not
   proven routable, both current planes fail on the start board, the RF lines need new widths, FC chips at or over 85 C at 10 A.
   **If it routes and passes the current gate, it beats C, and beats B wherever mass or height matters more than FC chip margin.**
4. **A6, all-in-one 6 L.** Cheapest of all, same heat as A8, but the GND plane fails and it has fewer layers to fix that with.
5. **D, pair 36 mm.** Over the gate at 10 A on 3S and 4S, and over the 2S rating. Usable only as a 9.6 A (8.3 A on 2S) board.
6. **E, pair 32 mm.** Fails everywhere at the rating and needs a different mount.

## Not verified
- Any temperature on real hardware. Air speed inside a frame. The air split between the two faces.
- 40, 36 and 32 mm copper: scaled from the 46 mm boards, not measured.
- The maximum board width of any frame. The starred rows were read from search results, not from the page.
- Parts cost, JLC's minimum assembled quantity, X-ray charges, shipping, 8 L at 1.2 mm.
- STM32 85 C limit: ST store listing. BMI270 and SE5004L: distributor listings. AT32F421 105 C: from its suffix only.

## Sources (read 23 Dec 2026)
[1] shop.iflight.com/AOS5-V5-Pro3735 · [2] shop.iflight.com/Nazgul-XL5-ECO-Frame-Kit-Pro2197 · [3] shop.iflight.com/Afterburner-5-Frame-Kit-Pro2210 ·
[4] geprc.com/product/geprc-gep-mk5-frame · [5] speedybee.com/speedybee-mario-5-frame · [6] diatone.us/products/diatone-roma-f5-v2-frame-kit ·
[7] diatone.us/products/diatone-roma-f4-frame-kit · [8] diatone.us (Roma F35 listing) · [9] speedybee.com/speedybee-bee35-3-5-inch-frame ·
[10] speedybee.com/speedybee-f405-v4-bls-55a-30x30-fc-esc-stack · [11] speedybee.com/speedybee-f405-v5-55a-stack ·
[12] geprc.com/product/geprc-taker-f405-bls-50a-stack · [13] foxeer.com/foxeer-f405-v2-fc-reaper-55a-esc-8s-stack-video-switcher-servo-barometer-g-578 ·
[14] Holybro Tekko32 F4 50A specification PDF · [15] geprc.com/product/geprc-taker-f405-20a-elrs2-4g-24s-aio ·
[16] hglrc.com/products/hglrc-specter-15a-elrs-aio-2-4s-4-in-1-aio-fc-for-fpv-drone · [17] jhemcu.com/e_productshow/?67-JHEMCU-F411ELVTX-67.html ·
[18] speedybee.com/speedybee-f405-aio-40a-bluejay-25-5x25-5-3-6s-flight-controller ·
[19] hglrc.com/products/hglrc-specter-f411-12a-aio · [20] hglrc.com/products/hglrc-draknight-2-inch-toothpick-fpv-drone.
JLC: jlcpcb.com/help/article/pcb-assembly-price, jlcpcb.com/capabilities/pcb-assembly-capabilities,
jlcpcb.com/help/article/multi-layer-pcb-standard-laminated-structures, cart.jlcpcb.com/quote (options and price panel only).

## Files here
`size_thermal.py/.out`, `heat2d.py/.out`, `plane_current.py/.out`, `esc_current_46.out`, `esc_current_circles.py` + `esc_circles_46.out`, `esc_current_aio_8L.out`, `esc_current_aio_6L.out`,
`stack_46_gap7.out`, `mass_height.py/.out`, `cost.py/.out`, `board_facts.py` + `facts_*.json`, `count_joints.py` + `joints.json`.
