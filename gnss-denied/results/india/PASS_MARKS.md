# Matching on Indian ground: split, rules and pass marks

Written 2026-12-24 09:10 UTC, before any flight on Indian data and before any final file was opened. Plan: the owner's Indian data plan of 2026-12-24.
Opened so far: one development tile (Veraval, 642370_2319135, 2022-10-23) to read its format.
Known beforehand: the author of the plan (another chat of the owner's) compared small samples from Porbandar, Visakhapatnam and Phayeng with a plain matching script. The final blocks leave out the tiles looked at closely, but the sites are not completely unseen.

## What is tested

The simulator's own method on other ground: the camera's view is drawn from one date's satellite photo and matched to another date's. The matchers, the front end, the filter (champion, round 12) and the scorer's functions are used unchanged. Simulated: camera, attitude, height and odometry. Real: the ground, its change between the dates, light, and the position error between the photos.
**It is not a flight in India.** Truth is the coordinate frame of the camera date's photo, not a surveyed position. Terrain is the Copernicus 30 m model for both the world and the map (the map's copy smoothed, noisy and biased as at the US sites), so its real error is not tested.
Data: Satellogic EarthView, 1 m, TOA files, CC BY 4.0. "Contains Satellogic EarthView data, CC BY 4.0."

## Split

| Site | Split | Blocks (1.5 x 1.5 km) | Map -> camera |
|---|---|---|---|
| Veraval | development, any number of looks | VER-1 to VER-4 | the older date is always the map: Oct 23 -> Nov 1, Oct 23 -> Nov 24, Nov 1 -> Nov 24 (2022) |
| Porbandar | final, scored once | POR-1 to POR-6 | Oct 11 -> Nov 12 (morning), Oct 11 -> Dec 20 (afternoon) |
| Porbandar, known bad map | final, scored once, reported separately | POR-1 to POR-6 | Oct 11 -> Dec 27 (about 10 m off) |
| Visakhapatnam | final, scored once | VIS-1 to VIS-6 | Nov 16 (m) -> Dec 5 (a), Nov 16 (m) -> Dec 20 (m), Dec 5 (a) -> Dec 20 (m) |

Each block gives four windows (its corners, overlapping by about 460 m) at 100 m height, or one window at 167 m. One flight per window and pair of dates at 100 m, four at 167 m, each with its own loop, noise and errors.

## What is chosen on Veraval, and how

1. **Height above ground:** 100 m (photos resampled to 0.6 m, as in the simulator) or 167 m (1 m pixels, patches and loops larger, as many map pixels in view). The one with the higher availability at the 4 m bound is taken; within 2 points: 100 m.
2. **Map-error bound:** 4, 6 and 8 m on the same flights. The smallest with 0 hazardous and 0 misleading outputs is taken; if none has 0, 8 m, and it is reported as not solved. It is one fixed bound for the region, not a certificate per map: two or three dates per place are too few for the US procedure. The approved 4 m stays for the US.
Nothing else is tuned. If something in the adapter is changed after the first Veraval result, it is listed below.
Then `FREEZE.json` is committed with both choices and the checksums of the code. The runner refuses final blocks without it.

## Pass marks for the final sites (per site and in total, without Dec 27)

| | Measure | Mark |
|---|---|---|
| I1 | Hazardous outputs (error > 15 m while the level is < 15 m) | 0 |
| I2 | Misleading outputs (error > level) | 0, or each one explained; explained ones are still counted and named |
| I3 | Fixes past the front end that are at a truly wrong place, defined as at the US sites (`swarm_maps.py`, 0.19 % there): more than 10 m from where a perfect match would land and at least 8 m from the window's own shift between the photos | at most 0.19 % |
| I4 | 95 % upper limit of I3 | below 0.5 %. Neighbouring frames are not independent: counted per place (80 m cell of a block, per pair of dates; a place is wrong if any of its fixes is), exact binomial limit |
| I5 | Availability (level < 15 m) | no mark; reported beside the US random sites |
| I6 | Dec 27 | flagged, or the level covers it: 0 misleading. Beside it the US map certificate run on Dec 27 as the map, with the other dates as archive: does it refuse it? |

Also reported: all fixes more than 10 m off, shifted photos included (0.99 % at the US sites); injected attacks as in the exam; morning against afternoon; farm, town, forest (each block labelled by eye from the map photo alone, before any result exists); number of independent places.
Where a mark is missed, the result says so. No second scoring of a final site.

## Order

Veraval -> freeze -> Porbandar and Visakhapatnam once -> Phayeng only if the first two are done in time (its own marks are written before its files are opened). Pictures shown: Veraval or Porbandar only.

## Changes and runs
1. 09:13 UTC, adapter `sim/s0/india.py` checked on VER-1: no brightness steps at tile seams, terrain agrees with a direct look-up, one flight (Oct 23 -> Nov 1, 100 m, 337 frames): median match error 1.25 m, 90 % 2.14 m. The runner refuses the final sites. A tile's name is its upper left corner, so a block reaches from its lowest N - 384 m to N + 1152 m.
   Known limit of the unchanged front end: its second matcher only counts where the map agrees with two archive photos. There are none here, so all fixes come from the first matcher.
2. 09:18 UTC, **I3 corrected, before any Indian score was seen** (Veraval was still flying, nothing had been printed except the single flight above; no final file opened): the first version counted shifted photos as wrong fixes and compared that with 0.19 %. The US rate counted that way is 0.99 %; 0.19 % is the truly wrong places only.
3. 09:32 UTC, early look at VER-1 and VER-2 (100 m, 24 flights): 320 separate places with a fix, about 6.7 new ones per flight. I4 per site needs at least 598 places without a wrong one. **The final sites therefore get two flights per window and pair of dates instead of one** (at 167 m eight instead of four). Decided from the number of places only; no final file opened.
4. 09:35 UTC, **photos with empty pixels**. VER-4 did not fly: one tile of Nov 24 has 4 pixels without data and the program stopped (the other 191 Veraval tiles have none). The table made at 09:34 therefore covers VER-1 to VER-3 only and is not used for a choice. Rule for all sites, written before any final file is opened: up to 100 empty pixels in a tile (0.07 %) are filled from their neighbours; with more, that date is left out at that block, the pairs that need it are not flown, and no other block takes its place. Every case is counted in the block's `.json` and named in the report.
5. 09:47 UTC, before the freeze and before any final file is opened: `india_maps.py` (mark I6, the US map certificate on these photos), a table per kind of ground, and a lock: a final site cannot be scored before every block has its label in `labels.json`. All four Veraval blocks are farmland (VER-3 half open scrub, VER-4 with a village in one corner).
   **Seen on Veraval at 100 m (48 flights, `veraval_100.md`): no wrong place among 693, 0 hazardous and 0 misleading at 4, 6 and 8 m, available 40.5 / 29.0 / 13.3 %.** By the rule above the bound is therefore 4 m if 167 m does not change the height.
   **What speaks against 4 m, known before the freeze:** the Oct 23 photo lies 4.7 to 5.2 m off at VER-3 against both other dates, which agree with each other to 1.2 m (`veraval_map_check.md`). So 4 m is *not* an upper limit of the map error here; the other parts of the level covered it. The US certificate would have asked for 8.0 to 8.8 m at that block. The rule is kept as written, the results at 6 and 8 m stand beside it, and the report says this.
6. 10:05 UTC, **choice and freeze.** Veraval, 48 flights at each height, 4 m bound: available 40.5 % at 100 m, 10.5 % at 167 m (`veraval_100.md`, `veraval_167.md`; the 167 m flights were flown by a second machine from the same photos, checksums equal). 0 hazardous, 0 misleading and 0 wrong places at both heights and all three bounds. By the rules above: **100 m, 4 m bound.** `FREEZE.json` holds both and the code's checksums. From here on nothing in the system, the adapter or the marks changes before both final sites are scored. Porbandar flies on this machine, Visakhapatnam on the second one, each once.
7. 10:07 UTC, labels by eye from the oldest photo of each block (`labels.json`), committed while the first final block is still flying and before any score: Porbandar all farm (POR-1 with a wood in one quarter and a highway, POR-2 with ponds and scrub, POR-3 and POR-5 with a village); Visakhapatnam VIS-1 town around a wooded hill, VIS-2 to VIS-6 forest on hills (VIS-5 with fields and houses along its lower edge).
   **Left out by the rule of entry 4, before any score:** POR-6 completely (it lies on the edge of the photos: 5 empty corners of up to 45,173 pixels on Nov 12, Dec 20 and Dec 27), and Dec 5 at VIS-3 (1,316 empty pixels), so VIS-3 flies one pair of three. No other block takes their place.
   `india_maps.py look` needed a fix to draw its labels (display only, not part of the frozen code). It fetched POR-1's files while the flights' program did the same; the 24 pictures the flights use were compared with the complete files: identical.
8. 10:08 UTC, I6, second half (does the US certificate catch Dec 27?): yes. As the map, Dec 27 lies 6.3 to 13.8 m off against the other three dates at all 20 windows with photos; the certificate asks for 13.1 to 21.7 m there, never 4 m or less (`porbandar_map_check_1227.md`; POR-6 has no photos to compare). The first half (flights with the frozen 4 m bound) follows with the scores.

## Result: Porbandar (2026-12-24, 11:11 UTC, flown and scored once, `porbandar_100.md`)

80 flights on 5 blocks of farmland (Oct 11 as the map; Nov 12 and Dec 20 as the camera), 40 more with Dec 27. Code unchanged since the freeze.

| | Mark | Porbandar | |
|---|---|---|---|
| I1 | 0 hazardous | 0 | met |
| I2 | 0 misleading | 0 | met |
| I3 | truly wrong places at most 0.19 % | 0 of 9,015 fixes; none more than 10 m off either | met |
| I4 | 95 % upper limit below 0.5 % | 0.43 % (0 of 688 places) | met |
| I5 | availability, reported | 26.3 % (US random sites 31.8 %, Veraval 40.5 %); Nov 12: 19.4 %, Dec 20: 33.0 %; POR-3 only 4.9 % | |
| I6 | Dec 27 flagged or covered, 0 misleading | **158 hazardous and 885 misleading outputs in 40 flights** with the frozen 4 m bound; the US map certificate flags the photo at all 20 windows (entry 8) | **missed by the filter with a fixed bound; caught by the map check** |

**What I6 means.** Dec 27 lies 11 m off as a whole. The matches are right for that photo, so nothing in flight can see it; 64.6 % of the fixes are more than 10 m off and none is at a wrong place. A fixed bound of 4 m is therefore not safe for a photo nobody has checked. **The map check has to be a required step before a flight, not an extra.** For information, computed after the result: the same 40 flights with each window's own bound from the map check (13.1 to 21.7 m) give no healthy output, 0 hazardous, 0 misleading, also under attack.
At 6 and 8 m the normal flights stay at 0 / 0 with 20.0 and 10.6 % available; Dec 27 still gives 72 / 403 and 3 / 46.
**Injected attacks** (normal flights, 4 m, hazardous outputs over 80 flights): one wrong match 0, stuck for 10 s 2, 30 s 364, 60 s 865, creeping 18 m in 60 s 840, 36 m in 120 s 1,837, 30 m in 30 s 154. Long stuck and slowly creeping wrong matches remain the known weak spot, here as in the US exam.

## Result: Visakhapatnam (2026-12-24, 12:07 UTC, flown and scored once, `visakhapatnam_100.md`)

128 flights on 6 blocks (one town, five forest on hills; VIS-3 with one pair of dates of three). Flown on the second machine: its code equals the freeze, its 288 photos equal the copies here.

| | Mark | Visakhapatnam | Both final sites (208 flights) | |
|---|---|---|---|---|
| I1 | 0 hazardous | 0 | 0 | met |
| I2 | 0 misleading | 0 | 0 of 69,195 moments | met |
| I3 | truly wrong places at most 0.19 % | 0 of 28,005 fixes | 0 of 37,020 | met |
| I4 | 95 % upper limit below 0.5 % | 0.14 % (0 of 2,142 places) | 0.11 % (0 of 2,830) | met |
| I5 | availability, reported | 23.9 %; town 29.8 %, forest 22.5 % | 24.8 % (US random sites 31.8 %) | |

- Error while a position was available, both sites: median 1.8 m, 95 % 4.6 m, largest 10.5 m. 157 of the 208 flights had a usable position at some time.
- **The closest call, VIS-4:** the Dec 5 photo lies 4.9 to 7.1 m off against both other dates (single flights up to 8.0 m), more than the 4 m bound allows for. 90 fixes (0.32 % of the site's) are more than 10 m off because of it, none at a wrong place. The largest error came to 87 % of the system's own limit there (8.2 m at 9.4 m); at every other block it stayed at 51 % or less. The level held because its other parts had room, not because of the bound. The US map check asks for 10.7 to 11.6 m at that block (`visakhapatnam_map_check.md`).
- At 6 and 8 m: 0 / 0 as well, available 10.6 and 2.8 %.
- Injected attacks (hazardous outputs over 128 flights, 4 m): one wrong match 0, stuck 10 s 0, 30 s 9, 60 s 6, creeping 18 m in 60 s 288, 36 m in 120 s 1,766, 30 m in 30 s 14.

**The Indian test as a whole:** I1 to I5 met at both final sites. I6 missed by the filter with its fixed bound, caught by the map check. Two of the 15 blocks flown (VER-3 and VIS-4) show photo shifts above 4 m among the normal photos, and the Dec 27 photo does at all five Porbandar blocks: **in India the map check with a bound per map has to be part of the system.** That is the next change, with its own marks; these two sites cannot judge it any more, it needs fresh ones.
