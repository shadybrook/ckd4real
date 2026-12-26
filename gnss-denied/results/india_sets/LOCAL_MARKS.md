# The map check part by part, and straightening the map: marks

Written 17:59 UTC, 2026-12-25, before the first run. Program `sim/s0/map_local.py`. **Why:** the check of this morning gives one shift for a whole photo. The corridor's two photos drift apart by 0.38 m per km (up to 5.2 m), Phalodi's are 9 to 10 m apart in one place only (corrected 2026-12-26: 4 to 5.5 m, `results/second_door/MAPS_APART.md`; no mark here rests on it), and in the final all 654 misleading outputs came from maps 5 to 8 m off.

**What it does.** Sentinel-2's answer for every window of 1,024 m (every 512 m), median over the scenes; a smooth surface (tilted plane) through the answers; the photo is moved by that surface. A window more than 5 m from the surface is a local fault: that part of the map is not to be used.

**Ground:** the Veraval corridor (21 km, two dates) and VER-1 to VER-8 (three dates), development. No download: the Sentinel-2 tiles fetched this morning cover all of it. Two photos are compared directly with each other (0.6 m, `certify_maps.register`); that comparison never sees Sentinel-2, so it is the judge.

| # | Measure | Mark |
|---|---|---|
| M1 | corridor windows: difference of the two dates' Sentinel answers against the direct comparison | 95 % within 3 m |
| M2 | corridor windows, photo against photo after each was straightened by its own surface | 95 % within 3 m, none over 4 m (what the filter is told) |
| M3 | 100 local faults put in: 12 to 20 m, any direction, over a spot of 500 m radius fading out at 1,000 m; found by a window within 1,000 m | at least 95 % |
| M4 | all photos as they are: windows called a local fault | at most 1 % |

At most two tries. All settings stand in the program and were chosen without looking at any local answer.
**It cannot show:** Sentinel-2's own error, which is the same for both dates and so drops out (its maker promises a few metres); faults smaller than a window; other ground than Veraval. If all four hold, the next step is flights with straightened maps, with marks of their own.

## Result, first try, judged 18:09 UTC (`local.md`): all four met

| # | Result | |
|---|---|---|
| M1 | 80 of 80 windows within 3 m; median 0.68, 95 % 1.75, largest 2.04 m | met |
| M2 | 80 of 80 within 3 m, none over 4 m; before: 68.8 % within 3 m, 13 over 4 m, largest 5.83 m | met |
| M3 | 100 of 100 local faults found | met |
| M4 | 0 of 256 windows called a fault | met |

**The judge itself checked.** Many answers after straightening were exactly 0.0, which looked wrong. The phase correlation leans to whole pixels: a shift of 0.5 m put in comes out as 0.84 m. A second judge that does not (`map_local_judge.py`, plain correlation; 0.50 for 0.50 put in) gives for M2: before median 2.05, 95 % 5.20, largest 5.91 m, 15 over 4 m; **after: median 0.35, 95 % 0.75, largest 0.91 m.** The two judges differ by 0.37 m in the median, 1.12 m at most. So M2 stands, and better than first measured.

**Still not shown:** that Sentinel-2 itself is in the right place (drops out here); ground other than Veraval; a flight.

# Part 2: flights with straightened maps, marks

Written 18:09 UTC, 2026-12-25, before the first of these flights. Program `sim/s0/map_local_fly.py`: everything at once, day level, 100 m, version in use, map = the photo of Oct 23, which is the one furthest off at Veraval. VER-3 (its pairs are 4.8 and 5.0 m apart, so they were left out of every flight so far) and VER-7 (3.7 and 4.0 m apart, flown before): 4 pairs, 4 flights each, the same draws raw and straightened. Raw flights over VER-7 are those of this morning.

| # | Measure, 16 flights with straightened maps | Mark |
|---|---|---|
| F1 | hazardous; misleading; trusted while the loss is reported | 0; 0; 0 |
| F2 | median distance of the accepted matches from the true place, each pair | at most 1.5 m |
| F3 | accepted matches over 10 m off | at most 0.1 % |
| F4 | trusted time against the raw maps | not lower by more than 2 points |

Reported beside it: the raw flights over VER-3, the control. I expect them to be misleading now and then, as in the final. If they are not, that is said too: then these flights do not show that straightening is needed, only that it does no harm.
**Too kind:** the photo that plays the real world is straightened by the same Sentinel-2 as the map, so Sentinel-2's own error drops out.

## Part 2 judged, 18:24 UTC: three marks met, F2 missed

| Map | Pair | Trusted | Hazardous / misleading / while lost | Matches over 10 m off | Match distance, median | Error while trusted, median / 95 % / largest |
|---|---|---|---|---|---|---|
| raw | VER-3 1023-1101 | 43.8 % | 0 / 0 / 0 | 7 of 915 | 5.49 m | 5.1 / 7.7 / 9.4 m |
| raw | VER-3 1023-1124 | 33.9 % | 0 / 0 / 0 | 0 of 725 | 5.02 m | 5.4 / 7.2 / 7.9 m |
| raw | VER-7 1023-1101 | 51.0 % | 0 / 0 / 0 | 0 of 960 | 4.44 m | 4.2 / 5.5 / 6.6 m |
| raw | VER-7 1023-1124 | 15.3 % | 0 / 0 / 0 | 0 of 531 | 4.38 m | 3.9 / 5.0 / 5.6 m |
| **straight** | VER-3 1023-1101 | **58.5 %** | 0 / 0 / 0 | 0 of 1,062 | 1.41 m | 1.2 / 2.8 / 4.8 m |
| **straight** | VER-3 1023-1124 | **40.3 %** | 0 / 0 / 0 | 0 of 793 | 1.92 m | 2.0 / 3.7 / 5.0 m |
| **straight** | VER-7 1023-1101 | **52.8 %** | 0 / 0 / 0 | 0 of 1,023 | 1.86 m | 1.0 / 2.8 / 4.6 m |
| **straight** | VER-7 1023-1124 | **19.1 %** | 0 / 0 / 0 | 0 of 568 | 1.92 m | 1.7 / 2.3 / 2.8 m |

| # | Result | |
|---|---|---|
| F1 | 0; 0; 0 | met |
| F2 | 1.41, 1.92, 1.86, 1.92 m for at most 1.5 m | **MISSED** in three of four pairs |
| F3 | 0 of 3,446 | met |
| F4 | 35.8 -> 42.4 % trusted | met |

- **About F2.** The mark was set too low: on this morning's flights whose photos lie only 0.1 to 1.1 m apart anyway the median distance is 1.3 to 2.6 m, because tilt error, camera delay and lens are in it too. The straightened maps are at that level. I should have looked that up before writing the mark; it stays missed.
- **The control was not misleading.** So these flights do not show that straightening prevents an over-confident output. They show that it does no harm, roughly halves the error while trusted (95 %: 5.0 to 7.7 m raw, 2.3 to 3.7 m straightened) and gives 6.6 points more trusted time.
- **What is missing for use:** a second place with maps that are really far off. Phalodi has them (three satellites within an hour, 1.8 to 15.7 m apart); it needs about 55 MB of Sentinel-2 pictures, as Veraval did, a new download, so the owner's yes. Straightening is work on the map before take-off; nothing in the flying software changes.
