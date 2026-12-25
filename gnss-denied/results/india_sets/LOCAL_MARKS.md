# The map check part by part, and straightening the map: marks

Written 17:59 UTC, 2026-12-25, before the first run. Program `sim/s0/map_local.py`. **Why:** the check of this morning gives one shift for a whole photo. The corridor's two photos drift apart by 0.38 m per km (up to 5.2 m), Phalodi's are 9 to 10 m apart in one place only, and in the final all 654 misleading outputs came from maps 5 to 8 m off.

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
