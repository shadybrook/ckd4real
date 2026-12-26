# Phayeng, the one unseen proof: rules and marks

Written 08:59 UTC, 2026-12-26, before the index of the site was asked and before any of its files was on this machine. The owner said yes to the download (0.53 GB) and to flying it once with the repaired version on 2026-12-26.

**Known beforehand.** The author of the plan (another chat of the owner's) looked at small samples of Phayeng with a plain matching script and wrote down: two drone maps of the same ground, 7 February and 5 March 2017, 4 cm a pixel, at least 0.5 km2 in common, CC BY 4.0. This session has seen no picture of it. Nothing was tuned on it.

## What is tested
Real drone photos on both sides: the map is the drone map of 7 February, shrunk to 0.6 m; the camera view is drawn from the finer drone map of 5 March. The flight, the odometry, the compass and the height sensor are simulated as in all runs over Indian ground. **No flight in India.** Truth is the photo of 5 March.

**Which version flies.** Not the one frozen for iDEX on commit 76eaa82, but the same with one repair: the frozen one gives no match below the highest summit of its height map (`sim/s0/valley.py`, found 2026-12-25 on other ground), and Phayeng lies in a valley. This is said wherever the result is shown. Filter, matchers, limits and the 4 m bound for the map stay as frozen. **Beside it**, without a mark: the version in use today (with the second way).

## Set-up, fixed now
1. **Ground:** the largest north-up square that both dates cover with at most 0.5 % empty pixels, up to 1,000 m. Under 500 m: nothing is flown, the owner is asked.
2. **Flights:** 24, 100 m above the ground, the simulator's own loops made smaller so that they stay at least 120 m inside the square (factor (side - 240 m) / 760 m), draws 400000 to 400023, level as in the finals of Porbandar and Visakhapatnam. The filter is told 0.5 deg of tilt and 2 deg of heading, as there.
3. **Map check:** the system's own check of the February map needs a photo of the same ground from a third date. If none is found among the public drone maps of Phayeng, **nothing is flown before the owner has decided.**
4. If the check refuses the map, the judged result is "no position"; the flights are still flown once, and what would have happened without the check is reported.
5. The program is tried on Veraval first, in the same form (one photo made finer, one shrunk), and committed. Then the files are opened, the square is cut, the flights are flown and scored **once**. A crash may be repaired and is written down; a number is not run again.

## Marks

| | Measure | Mark |
|---|---|---|
| Y1 | Hazardous outputs (error over 15 m while the level is under 15 m) | 0 |
| Y2 | Misleading outputs (error over the level) | 0; explained ones still count |
| Y3 | Matches past the front end at a truly wrong place (as I3 in `PASS_MARKS.md`: more than 10 m from where a perfect match lands and at least 8 m from the common shift of the two photos) | at most 0.57 %, three times the 0.19 % of the simulated US ground. More: the simulated safety numbers have to be restated |
| Y4 | Map check with the third date | gives a verdict, and its measured shift agrees with the shift of February against March within its own stated uncertainty |

**Reported without a mark:** trusted time (15 m, and 10 m beside it), matched share, match error, the exact 95 % limit of Y3 per place of 80 m, the shift between the two maps. **What it can not show:** the ground is small (about 80 places of 80 m in 0.5 km2) and one kind of country; with 0 wrong places of 80 the 95 % limit is still 3.7 %. The two dates are 26 days apart, so it says nothing about seasons.
Where a mark is missed, the result says so. Credit wherever it is shown: the uploader's name and OpenAerialMap, CC BY 4.0.

## Clarified 09:13 UTC, 2026-12-26, still before the index was asked and before any file was here
- The program is `sim/s0/phayeng.py`. The judged run uses the frozen files themselves, unpacked from git and checked against the checksums in `FREEZE.json`; the only thing changed in memory is the ray walk of `valley.py`.
- The version in use today can not be read off the same flights, because there the search follows the filter. It gets its own 24 flights over the same square with the same loops, in the ordinary day weather of `results/india_real/PASS_MARKS.md`. No mark, never mixed with the judged numbers.
- The heights follow the ground (`height.follow_terrain`), so "100 m" is above the ground below the drone.
- Rehearsal: two made GeoTIFFs of Veraval, one in UTM and one in degrees, went through the whole way. The cut pictures lie within 0.01 m of the originals. Found and corrected there: the fine and the coarse picture lay 0.225 m apart.

## What the files say about the ground, 09:31 UTC, 2026-12-26: rule 1 stops the flights
The index lists five drone maps of Phayeng, all CC BY 4.0, uploader "JM": 7 January, 8 January, 7 February, 5 March and 26 March 2017. Only the two agreed ones (February 296 MB, March 233 MB) were fetched. Only their coverage was looked at, no picture of the ground.

- Both dates cover 0.89 km2 together, but as a slanting strip 1,820 m long and 476 m wide (median). The largest north-up square with at most 0.5 % empty is 490 m. **Rule 1 asks for 500 m, so nothing is flown and the owner is asked.** The rule was badly made: it asked for a square where a drone only needs a strip.
- Third dates exist, by the outlines in the index (they agree with the files' own masks on 93 % of the ground for the two maps we have): 26 March (181 MB) covers 40 % of the strip, its south; 8 January (206 MB) covers 23 %, its north; both together 59 %; 7 January nothing. None was part of the agreed download, so rule 3 also waits for the owner. A check with 26 March would speak for the south of the strip only.
- The files are too large to be read whole; `sim/s0/tiled_tiff.py` reads them tile by tile. On a page OpenCV can read too, both give the same picture, difference 0. The rehearsal still passes.
