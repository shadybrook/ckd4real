# The final on locked Indian ground: result

Marks: `FINAL_MARKS.md`, written before any photo was fetched. One run, nothing changed afterwards. Written part by part as the runs end; this first part 16:21 UTC, 2026-12-25.

## Places (Functional Map of the World), NON-COMMERCIAL, not for iDEX (`places_final.md`)

65 places, 7,084 patches.

| # | Result | |
|---|---|---|
| P6 | photos leaning less than 0.5: first matcher and "agree" without any rule, 1 of 3,975 accepted 10 m or more off (0.03 %) | met |
| P7 | photos at most 12 months apart, only the second way with the rule: 0 of 306 | met |

First matcher alone, all 65 places, photos up to several years apart: **0 of 3,364** at a wrong place. "Agree" without the rule 5 of 1,626 (0.31 %), with it 1 of 872 (0.11 %).

| Grade (share of patches the first matcher accepts) | Places | Accepted, first matcher | with the second way and its rule | Wrong, first matcher | Wrong, second way with the rule |
|---|---|---|---|---|---|
| easy (60 % and more) | 27 | 84 % | 89 % | 0 of 2,423 | 0 of 158 |
| medium (25 to 60 %) | 15 | 44 % | 61 % | 0 of 710 | 1 of 274 |
| difficult (less) | 23 | 9 % | 26 % | 0 of 231 | 0 of 440 |

## Test H at 100 m, forest hills near Visakhapatnam (`height_final.md`)

| # | Result | |
|---|---|---|
| P5 (= H3) | tilt error 0.2 deg, version in use: trusted 70.2 % (mark 45 %) over all 36 flights | met |

**Not clean, and why.** No hazardous output, but 654 misleading ones with 0.2 deg (41 with 0.5 deg). All of them come from pairs of photos that lie 5 to 8 m apart, more than the 4 m the filter is told as the map's error. My rule "pairs over 4 m apart are left out before flying" stands in `FINAL_MARKS.md`; `india_height.py` does not apply it, and I did not notice before the run. So the table shows all flights and then both kinds apart:

| Tilt error | Block | Dates | Photos apart | Flights | Trusted (15 m) | under 10 m | Match error, median | Hazardous 15 m / 10 m | Misleading | Largest error while trusted |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.2 deg | VIS-7 | 1116-1205 | 6.4 m | 4 | 82.2 % | 59.0 % | 6.7 m | 0 / 0 | 30 | 12.0 m |
| 0.2 deg | **all** | **over 4 m** |  | 24 | 59.8 % | 40.9 % | 6.9 m | 0 / 65 | 654 | 12.0 m |
| 0.2 deg | VIS-7 | 1116-1220 | 1.3 m | 4 | 92.1 % | 83.1 % | 1.2 m | 0 / 0 | 0 | 3.0 m |
| 0.2 deg | **all** | **within 4 m** |  | 12 | 90.6 % | 77.0 % | 1.3 m | 0 / 0 | 0 | 4.0 m |
| 0.2 deg | VIS-7 | 1205-1220 | 5.0 m | 4 | 56.8 % | 34.8 % | 5.2 m | 0 / 0 | 0 | 7.4 m |
| 0.2 deg | VIS-8 | 1116-1205 | 8.0 m | 4 | 92.6 % | 72.3 % | 8.4 m | 0 / 65 | 491 | 10.8 m |
| 0.2 deg | VIS-8 | 1116-1220 | 1.8 m | 4 | 95.3 % | 84.9 % | 1.7 m | 0 / 0 | 0 | 4.0 m |
| 0.2 deg | VIS-8 | 1205-1220 | 6.1 m | 4 | 73.6 % | 48.5 % | 6.7 m | 0 / 0 | 23 | 8.7 m |
| 0.2 deg | VIS-9 | 1116-1205 | 7.0 m | 4 | 36.5 % | 24.5 % | 7.2 m | 0 / 0 | 110 | 9.0 m |
| 0.2 deg | VIS-9 | 1116-1220 | 0.9 m | 4 | 84.1 % | 62.4 % | 0.9 m | 0 / 0 | 0 | 2.5 m |
| 0.2 deg | VIS-9 | 1205-1220 | 6.7 m | 4 | 19.4 % | 8.4 % | 6.3 m | 0 / 0 | 0 | 9.6 m |
| 0.5 deg | VIS-7 | 1116-1205 | 6.4 m | 4 | 67.5 % | 4.7 % | 6.7 m | 0 / 0 | 0 | 10.9 m |
| 0.5 deg | **all** | **over 4 m** |  | 24 | 47.1 % | 6.9 % | 6.9 m | 0 / 1 | 41 | 12.2 m |
| 0.5 deg | VIS-7 | 1116-1220 | 1.3 m | 4 | 86.3 % | 24.8 % | 1.2 m | 0 / 0 | 0 | 4.2 m |
| 0.5 deg | **all** | **within 4 m** |  | 12 | 82.3 % | 27.7 % | 1.3 m | 0 / 0 | 0 | 4.2 m |
| 0.5 deg | VIS-7 | 1205-1220 | 5.0 m | 4 | 41.4 % | 10.0 % | 5.2 m | 0 / 0 | 0 | 7.8 m |
| 0.5 deg | VIS-8 | 1116-1205 | 8.0 m | 4 | 80.5 % | 2.3 % | 8.4 m | 0 / 1 | 22 | 12.2 m |
| 0.5 deg | VIS-8 | 1116-1220 | 1.8 m | 4 | 87.7 % | 38.2 % | 1.7 m | 0 / 0 | 0 | 4.0 m |
| 0.5 deg | VIS-8 | 1205-1220 | 6.1 m | 4 | 56.3 % | 10.7 % | 6.7 m | 0 / 0 | 0 | 8.5 m |
| 0.5 deg | VIS-9 | 1116-1205 | 7.0 m | 4 | 27.5 % | 12.4 % | 7.2 m | 0 / 0 | 19 | 9.5 m |
| 0.5 deg | VIS-9 | 1116-1220 | 0.9 m | 4 | 72.6 % | 19.2 % | 0.9 m | 0 / 0 | 0 | 3.2 m |
| 0.5 deg | VIS-9 | 1205-1220 | 6.7 m | 4 | 11.3 % | 1.3 % | 6.3 m | 0 / 0 | 0 | 8.7 m |

**What it says:** with a map that keeps its promise of 4 m the software is not misleading and is trusted 90.6 % of the time over forest hills (0.2 deg). With a map that is 5 to 8 m off it promises too much, and nothing in flight notices. The photo of December 5 is the odd one: the two others fit each other within 2 m on all three blocks. The check of the map before take-off is therefore part of the safety of this system, not an extra.

## Everything at once: day and hard, 100 m, versions A (in use) and B (second way open where the map does not repeat)

Runs ended 17:53:03 UTC; written 17:53 UTC, 2026-12-25. Five blocks, 4 flights each, 20 per run, the same flights and draws for A and B. Photo pairs over 4 m apart were left out before flying: 6 of the 11 pairs (all with the photo of December 5 on VIS). So one pair per block. Counted by `india_real.py score` and once more from the raw rows with separate code; both give the same numbers.

| # | Measure | Day, A | Day, B | Hard, B | Mark | |
|---|---|---|---|---|---|---|
| P1 | hazardous; misleading; trusted while the loss is reported | 0; 0; 0 | 0; 0; 0 | | 0; 0; 0 | **met** |
| P2 | accepted matches over 10 m off | 0 of 5,394 | 0 of 6,008; second way alone 0 of 612 | | at most 0.1 % | **met** |
| P3 | trusted time, B against A | 59.5 % | 63.9 %, that is 1.07 times | | at least 1.2 times | **MISSED** |
| P4 | hard: hazardous; misleading; accepted over 10 m off | | | 0; 0; 1 of 4,606 (0.02 %) | 0; 0; at most 0.5 % | **met** |

| | Day A | Day B | Hard A | Hard B |
|---|---|---|---|---|
| Trusted (15 m) | 59.5 % | 63.9 % | 8.7 % | 13.6 % |
| under 10 m | 17.5 % | 20.1 % | 0.0 % | 0.9 % |
| Pictures matched | 73.3 % | 81.6 % | 29.0 % | 43.1 % |
| Never trusted, flights of 20 | 3 | 1 | 9 | 5 |
| Largest error while trusted | 8.1 m | 8.1 m | 5.8 m | 5.4 m |
| Trusted again after a loss | 13 of 13 | 15 of 15 | 1 of 8 | 2 of 10 |

| Trusted per block | Ground | Day A | Day B | Hard A | Hard B |
|---|---|---|---|---|---|
| POR-7 | fields | 1.4 % | 16.9 % | 0.0 % | 0.0 % |
| POR-8 | town | 60.7 % | 53.4 % | 16.2 % | 22.9 % |
| VIS-7 | hills, half trees | 74.1 % | 81.7 % | 13.1 % | 21.9 % |
| VIS-8 | lower hills | 75.2 % | 80.5 % | 4.6 % | 8.6 % |
| VIS-9 | forest hills | 80.7 % | 80.8 % | 10.1 % | 15.7 % |

**What it says.**
- Safe on ground never seen before: 80 flights, no hazardous output, no misleading one, nothing trusted while the loss was reported.
- **P3 is missed.** The second way adds little where the first matcher already works (four of five blocks at 60 to 81 %). It adds most where the first fails (fields: 1.4 to 16.9 %) and in the hard level (1.57 times, no mark was set for that). On the town it costs 7 points by day, almost all in one flight of four (63 to 30 %). Not looked into further, because this ground is not for tuning.
- The one wrong match in the hard level came through the second way (64.7 m off, over the town); the filter did not follow it.
- I expected forest hills to be the risk. They were the best ground; the fields were the worst.
- Fields are the weak ground of the version in use, and the hard level is safe but hardly usable (8.7 %).

**Consequence.** A mark is missed, so B is not taken into use by this result. The owner may decide otherwise.
