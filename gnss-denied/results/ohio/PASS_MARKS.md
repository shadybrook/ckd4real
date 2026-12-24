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
