# Real drone photos over Ohio: pass marks

Written 2026-12-24, 22:54 UTC, before any of these photos was matched or shown to the filter. "Real images, simulated odometry."

**Data.** 76 of the 77 photos of the OpenDroneMap Aukerman set (CC0, 2016-06-29, fetched with the owner's yes, `manifest.json`), 82 to 108 m above ground, from two flights with a pause of 9 minutes between them. Map: NAIP aerial photo of 2017-06-02, 0.6 m. Heights: USGS 3DEP. Map check: NAIP 2015 and 2019 (the 2019 photo is empty in 4.6 % of the window; only tiles that are whole count).
**Truth.** Positions and attitudes from the photos themselves (photogrammetry fitted to the camera's GPS tags, by the Duet chat). Accuracy not stated; the whole block may be shifted by some metres. One common shift (the median over all accepted matches) is taken out before scoring; every number is given without that as well.

**Nothing of the software is changed or chosen here.** Round 12 as it is in use, scale k = 1 (100 m is the height it was made for). Errors put on the truth are those of the exam: odometry scale and heading drift, 0.5 deg tilt, 2 deg heading, barometer; start known to 25 m. Ten draws per flight (seeds 0 to 9).

| # | Measure | Mark |
|---|---|---|
| O1 | Best place within 10 m of the truth, photos matched in a window within 40 m of the truth, no attitude error added | at least 90 % of the photos (German flight: 683 of 718, 95 %) |
| O2 | The same, only accepted matches | none over 10 m wrong |
| O3 | Filter, window at its own position as in flight, 2 flights x 10 draws | 0 hazardous (error over 15 m, level under 15 m) |
| O4 | the same | 0 misleading (error over the level) |
| O5 | Control: map turned by 180 degrees, every match is wrong, 2 x 10 draws | 0 hazardous |

**Reported, no mark:** trusted time (level under 15 m); accepted share; match error median / 95 % / worst; the common shift; the map bound from the check; round 17 on the same matches.
**What it can show at most:** the photos cover about 460 x 385 m, a few dozen independent patches of ground. No rate under 0.5 % can be shown with that, whatever comes out. One place, one summer day, one camera.
**If a mark is missed** it is reported and explained; nothing is tuned on these photos.
**If the set-up is wrong** (axes, turned grid, height datum), that shows as matches wrong everywhere by a common rule; it is then repaired openly and said here. A set-up is not changed to improve a score.

## Result, 22:58 UTC: O1 to O5 met, first run

`sim/s0/ext/ohio_run.py`, run once; every single match in `rows.json`. Set-up checked without a match: turn of the grid -0.496 deg by calculation and by the photos' own GPS tags, their scale 1.0009. Map check: 2019 2.59 m (8 tiles), 2015 1.82 m (16 tiles), bound 4.89 m, certified.

| # | Common shift taken out | As it is | Mark |
|---|---|---|---|
| O1 | best place within 10 m in 94.3 % of 760 (76 photos x 10 draws; draw 0: 73 of 76) | 94.1 % | met |
| O2 | 478 accepted (62.9 %), 0 over 10 m wrong; median 0.43 m, 95 % 1.57 m, worst 2.70 m | 0 over 10 m; median 2.43 m, worst 4.48 m | met |
| O3 | 0 hazardous in 760 outputs | 0 | met |
| O4 | 0 misleading | 0 | met |
| O5 | 0 hazardous | 0 | met, but see below |

Common shift 0.63 m east, 2.32 m south (2.41 m), the same in both flights to 0.1 m. Trusted 29.3 % of the time, error then 0.62 m in the median (2.53 m with the shift).

**What this does not show**
- *The draws are not independent photos.* The ten draws change the start, the odometry and the attitude, not the 76 pictures. 0 wrong of 76 photos on one site of 460 x 385 m proves no rate.
- *O5 did not test the filter:* on the turned map no match at all was accepted. It shows that the matcher does not find what is not there.
- *Round 17 gives the same output to the last digit.* It only acts on contradictions, and there were none; its extra tests were not needed here, so not tested either.
- *Trust comes late:* flight 1 is trusted from about the 24th of 33 photos at the earliest, in 4 of 10 draws never; flight 2 mostly from the 8th. The flights last 4 minutes and start with a position known to 25 m.
- Odometry and its errors are simulated; height and attitude come from the photos themselves.

**Where it fails: treetops.** 26 of 76 photos are never accepted. In 232, 268 and 271 the best place is wrong in all ten draws, in 236 in nine; the three looked at show broadleaf canopy (`look.png`: photo above, same ground on the map below; 255 beside them is a photo that works). All of these were refused, none was believed.
