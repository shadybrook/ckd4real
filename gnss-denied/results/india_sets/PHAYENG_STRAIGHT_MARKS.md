# Moving the Phayeng map by Sentinel-2: marks

Written 15:23 UTC, 2026-12-28, before any Sentinel-2 picture of the place was loaded or its size of effect known. The owner's yes of 2026-12-28 covers one small download, for Phayeng only. One try.

**Why.** At Phayeng the position was trusted 10.7 % of the time. The drone map of 7 February 2017 lies 6.1 m beside the photos the camera saw; the map check with a third date (26 March) found 6.46 m and allowed for 10.7 m, which leaves 4.3 of the 15 m for everything else. This moves the map and does not only widen the bound.
**What it is not.** Phayeng was the one unseen proof and is used up. What comes out here is no new proof. No number of the frozen result changes. Simulated flight over real photos; no flight in India.

## The scenes, chosen by rule before looking

ESA aligned Sentinel-2 to one worldwide reference only later. The free scenes of 2017 over this place are of the oldest processing and can lie 13.7 m off (ESA, 95 %); they agree with each other all the same, so agreement would not show it. Therefore:
- Collection 1 (bucket e84-earth-search-sentinel-data), tile 46REN, processing baseline 05.00 or later, green band.
- November to March, cloud under 20 % by the maker's own figure, closest in time to 19 February 2017 (middle of the drone photos) first, at most 6.
- One tile of the file per scene where that is enough, 25 MB for everything together, then the program stops.
- **Not proven per scene:** the maker's flag that says "refined" is not in this bucket. A scene that was not refined shows by lying apart from the others (B1).
- Beside it, only to measure: the two scenes of 8 and 18 February 2017 (oldest processing). They move nothing.

## The measuring

sim/s0/map_strip.py: as at Phalodi (second try), but only the ground the photo covers counts, and a photo is moved as a whole by one shift. Tried on Veraval's photos cut to the outline of Phayeng (strip_practice.md): 720 answers in the right place stand out by 14.4 or more, 495 wrong places by 5.9 at most; the limit stays 7. No picture of Phayeng was used for that, only the outline.
Every photo (7 February, 5 March, 26 March) gets its own answer. A map is moved by its own answer; the ground truth of the simulation is the photo of 5 March moved by its own answer. So everything is measured in Sentinel-2's own frame.

## Marks for the map (no flight before B1 to B5 are met)

| # | Measure | Mark |
|---|---|---|
| B1 | the scenes by themselves: distance of each scene's own answer from the median, per photo | at least 4 scenes answer; median at most 2.5 m, none over 6 m |
| B2 | after moving, photo against photo by the frozen map check (certify_maps, as before): 7 February against 5 March, and against 26 March | both at most 2 m (before: 6.08 and 6.46 m) |
| B3 | 108 photos moved on purpose by 12 to 20 m: the move is found again within 3 m | at least 95 % |
| B4 | 400 placements 300 to 1,500 m beside the place: answers given (all false) | at most 0.5 % |
| B5 | a second way to measure that shares only the pictures (phase correlation) gives the same shift | within 5 m for each photo (half a Sentinel pixel) |
| B6 | north half and south half of each photo measured apart | reported: over 4 m apart means one shift is not enough, and B2 decides |

AROSICS, the published program the research notes suggest as a cross-check, would be a new package; that needs its own yes. B5 stands in for it.
**Reported beside it:** the 2017 scenes against the refined ones. Over 5 m anywhere: scenes from before August 2021 of the old processing stay out of every map move, at every place.

## Marks for the flights

The same 24 draws, the same camera pictures, the same weather; only the map picture and its bound change. The bound is what the unchanged map check gives between the moved maps of 7 February and 26 March (never under 4 m).

| # | Measure | Mark |
|---|---|---|
| H1 | the frozen version with the valley repair, 24 flights: hazardous, misleading | 0 and 0 |
| H2 | the same: trusted time | at least 25 % (before 10.7 %) |
| H3 | the same: matches at a truly wrong place | at most 0.57 % (as Y3) |
| H4 | the same with the exam's seven attacks: hazardous outputs | at most 322, as many as before |
| H5 | the software in use now (round 17), ordinary day weather, 24 flights | 0 and 0; trusted at least twice that of the unmoved map (round 17 on the stored flights) |
| H6 | error while trusted | reported, median and largest |

Any hazardous or misleading output without an attack: the move is not used and the cause is looked for.

## What it cannot show

Sentinel-2's own error (ESA: refined scenes 8.2 to 8.6 m, 95 %) is in all photos alike and drops out here. It is not in the bound. In a real flight it does not matter for finding the way on a map that the flight plan was drawn on; it does matter for a target given in GNSS coordinates from elsewhere.

## Judged, 15:32 UTC, 2026-12-28: B1, B3, B4, B5 met, **B2 missed; so no flights**

Table: [phayeng_sentinel.md](phayeng_sentinel.md). Loaded: 4 refined scenes, 23.6 MB. The ground lies on the corner of four file tiles, so a scene cost 5.7 MB; the limit of 25 MB stopped the rest. The two scenes of 2017 were not loaded: how far they lie off stays unmeasured.

| # | Result | |
|---|---|---|
| B1 | 4 of 4 scenes answer for each photo; each at most 0.8 m from the median | met |
| B2 | 7 February against 5 March: 5.87 -> **3.69 m**; against 26 March: 6.53 -> **4.26 m** (this measuring grid; 6.08 and 6.46 m in the report of Dec 26) | **MISSED** (2 m) |
| B3 | 108 of 108 moves found again, largest error 1.57 m | met |
| B4 | 0 answers in 400 wrong placements | met |
| B5 | the second way differs by 0.2 to 0.4 m | met |
| B6 | halves apart: 1.1, 1.9 and 4.1 m | reported |

**What it says.** The move helps, but not enough: the bound would fall from 10.7 to 7.4 m, not to 4 m.
**Why** (looked at after judging). The photos are not bent: over the whole strip the February map lies 4.2 m east and 4.1 m south of the March photo, the same within half a metre everywhere. Sentinel-2 finds the north-south part (3.6 m on the same ground) and misses the east-west part (1.5 instead of 4.2 m; 2.7 m at the northern end, 0.0 m at the southern). Four scenes agree with each other on that wrong answer, and so do two ways of measuring: **agreement between scenes does not show this error.** Possible, not tested: shadows and field edges look different at the hour of the drone flight and at the satellite's hour, which pulls mostly east-west; only 0.9 km2 of ground, with crops a year apart.
**What follows.** At Veraval two Sentinel answers fitted the direct comparison within about 1 m, here only within 3 to 4 m. A map moved by Sentinel-2 may not be given the floor of 4 m unless a second photo confirms it. The one try is used.
