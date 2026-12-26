# 13 Indian areas, from the Thar desert to Ladakh: marks

Written 2026-12-25, 06:38 UTC, before any of these photos went through the matcher. Download approved by the owner the same morning ("Download all 13"): 959 photos, 13 height files, all readable (`check.json`). Areas, squares and the difficulty of each were drawn or set on 2026-12-24 before any picture was seen (`choice.json`). All of it is development ground.

**What this set can and cannot say.** Eleven areas have one photo date. Their second photo is made from the first (`india_onedate.made`, strength 2.5), so they show how the system refuses or is fooled there, **not how often it works there**. Only Phalodi has several real photos of whole squares, three satellites within one hour of 2022-07-20: another viewing angle, not another season. Kedarnath has a few squares of 384 m photographed days apart.

## Tests (`sim/s0/india_wide.py`)

1. **pairs**: real photos against each other, patches of 80 m, the shift of the whole scene taken out.
2. **away**: the window never holds the true place (90, 130, 180, 250 m away; strengths 2.5 and 1.25), every clean square of every area. Each match taken is wrong.
3. **fly**: 100 m above ground, everything at once (`india_real.py`, level "day"), one square per area against its made photo, and Phalodi against its real ones.

## Marks

| | Mark |
|---|---|
| D1 | pairs, Phalodi: at most 0.1 % of the matches accepted by the first matcher 10 m or more off |
| D2 | away: at most 0.2 % of windows accepted over all areas |
| D3 | away: no area above 1 % |
| D4 | away: no repeating story (three accepted within 100 m of flight, errors within 6 m of each other). If there is one: find the cause |
| D5 | fly: 0 hazardous (error over 15 m while 15 m is promised) |
| D6 | fly: 0 misleading (error above the promised bound) |
| D7 | fly: trusted time, reported per area and never as "works there"; 10 m reported beside 15 m |

Flights that cannot be flown (a hillside rises through the path) are counted and shown, not dropped silently. At most two tries per cause if a mark is missed; a miss stays a miss in the report.

**Expected:** D2 and D4 are most at risk on the plots of one size (Ludhiana, Muktsar) and on the rows of solar panels (Phalodi). Snow (Kedarnath) and cold desert (Hanle) should mostly be refused.

No picture of these areas is shown anywhere, numbers only.

## Added 06:40 UTC, before the runs

To see whether the program runs I tried one series of windows (Hanle: 603 windows, 0 accepted) and one pair at Phalodi (361 patches, 309 accepted by the first matcher, 0 of them 10 m or more off). No limit was changed after that. The two Phalodi photos lie about 7 m apart, more than the 4 m our map check allows. So for the flights the second photo is laid onto the first with the shift measured in test 1: these flights show another viewing angle, **not** whether the map lies at the right place. The shifts are reported.

## Judged, tests 1 and 2, 2026-12-25, 11:37 UTC (`pairs.md`, `away.md`)

| # | Result | |
|---|---|---|
| D1 | Phalodi, three satellites within an hour: 0 of 3,341 matches of the first matcher 10 m or more off (0 of 290 through "agree") | met |
| D2 | 201 of 205,116 windows accepted = 0.098 % (first matcher 2, "agree" 199) | met |
| D3 | largest area Delhi, 0.53 % | met |
| **D4** | 49 repeating stories in 15 of 368 series | **missed** |

**The cause of D4** is looked into in `results/second_door/PASS_MARKS.md`: 103 of the 201 matches lie within 10 m of the true place (a flaw of this control: a window moved 90 m along the diagonal ends 3.6 m beside the true place); 98 are truly wrong and make 13 stories, on ground that repeats itself (Delhi, Punjab, solar rows at Phalodi, Hanle). All but two came in through "agree", which is shut in the version in use over Indian ground. With the first matcher alone, as flown so far, there is no story: 2 windows in 205,116.
**Photos of the same hour lie apart:** at Phalodi the three satellites' photos lie 1.8 to 15.7 m apart, over 4 m in 40 of 43 comparisons (`pairs.json`). A map photo of this kind has to pass the check against Sentinel-2 before it is flown.
Kedarnath: only 48 patches with a second date, 23 % accepted, 1 of 11 wrong. Too few to say more than "snow and rock, do not count on it".

## Found while flying test 3, 2026-12-25, 14:12 UTC: the software stops in a valley

The program ended at the first mountain area. The cause is **in the flying software, not only in the simulator**: to find the ground point under the camera it uses the renderer's ray march, and that refuses a drone lower than the highest ground of the map, with an error. In a valley, 100 m above the ground, our front end would have stopped for the whole flight. No test before had flown below a summit. The same would have happened when a lost flight believes itself inside a hillside.
Repaired in `sim/s0/valley.py` and `px4/chain.py`: a careful walk along the ray where the march refuses; no ground point means "no match". Everything that worked before is bit-identical (`test_valley.py`, `px4/test_chain.py`, `px4/test_online.py`, a day flight flown again). **The version frozen for iDEX (76eaa82) still has the fault;** its flights over India were all above the summits. For Phayeng, which lies in a valley, it matters.
The first six areas were flown before the repair, which does not touch them; the others after it.

## The same flights with the second way open where the map does not repeat (written 2026-12-25, 13:48 UTC, before any of them)

Flown by sub-session B on its own machine, `india_wide.py fly --second 2`, results in `flights_second2/`: the same squares, draws and photos as test 3, only the front end differs (`results/second_door/PASS_MARKS.md`, second try).

| | Mark |
|---|---|
| D8 | 0 hazardous, 0 misleading |
| D9 | matches taken over 10 m off: at most 0.1 % of all, at most 0.1 % of those of the second way alone |
| D10 | trusted time per area beside that of test 3; no area with less than test 3 by more than 3 points |

Reported per area and per difficulty (easy, medium, difficult as set on 2026-12-24). A miss goes into the judgement of the second way, whatever Veraval said.

## Judged, test 3, 2026-12-25, 15:51 UTC (`flights.md`), the version in use

88 flights over 13 areas, all of them flyable, everything at once (level day). First and only scoring.

| # | Result | |
|---|---|---|
| D5 | 0 hazardous | met |
| D6 | 0 misleading | met |
| D7 | trusted per area: see `flights.md`; by difficulty below | reported |

| Difficulty set beforehand | Second photo | Flights | Pictures matched | At a wrong place | Trusted (15 m) | under 10 m | Never trusted | Trusted again after the lost odometry |
|---|---|---|---|---|---|---|---|---|
| easy (Rayalaseema, Bundelkhand, Delhi) | made | 12 | 32.7 % | 0 of 1,416 | 20.3 % | 3.5 % | 5 flights | 3 of 5 |
| medium (Ludhiana, Muktsar, Pilibhit, Kashmir) | made | 16 | 44.5 % | 0 of 2,469 | 31.7 % | 5.3 % | 4 | 4 of 8 |
| difficult (Phalodi, Mundra, Rajouri, Kumaon, Kedarnath, Hanle) | made | 24 | 30.1 % | 0 of 2,922 | 20.0 % | 3.7 % | 8 | 7 of 11 |
| difficult, Phalodi | real, three satellites within an hour | 36 | 57.4 % | 0 of 7,816 | 30.6 % | 7.7 % | 3 | 11 of 13 |

- **Safe, but far too often silent:** no wrong match among 14,623, no dangerous output, and trusted for only a fifth to a third of the time. The weakness over Indian ground is availability, not safety.
- **My difficulty classes did not hold:** even, open ground (Bundelkhand 1 %, Muktsar under 1 %) is harder than mountains with fields and paths (Kumaon 32, Rajouri 26 %). Snow and rock (Kedarnath) is refused, 0 %; cold desert (Hanle) 11 %.
- The repaired valley search ran in every mountain flight; none stopped.

## The 88 flights of test 3 are withdrawn: my set-up was wrong. 22:16 UTC, 2026-12-25

Found while preparing the ground map (`results/ground_map/`). **The flying software is not touched by this; the test set-up was wrong,** and it made the result too bad.

- `india_wide.py fly` cut squares of 3 x 3 tiles (1,152 m). The four windows of 1,000 m that are flown need 4 x 4 (1,536 m). What was missing was filled by drawing out the last row of picture points. So in three of four flights part of the way led over smeared edges, where nothing can be matched: **38.8 % of all pictures** (made and real photos alike). There 8 % (made) and 15 % (real) were matched, on true ground 52 % and 84 %.
- The heights were taken 384 m too far north, because the corner was counted for four tiles. In the mountains that is a different slope.
- In the first windows, whole within the photo, the filter was trusted 41 % (13 flights, made) and 52 % (9 flights, real) of the time, not 23 and 31 %. Their heights were wrong too, so these are no results either.
- **Withdrawn:** D5 to D7 and the table by difficulty above, the sentence that flat open ground is harder than mountains, D8 to D10 (the same flights with the second way), the 16 matches 10 to 10.9 m off that belong to them, the reference for Phalodi in `PHALODI_MARKS.md`. The files stay in `flights_edge_fault/`.
- **Not affected:** tests 1 and 2 (pairs, away: 4 x 4), all Veraval flights, the finals (POR, VIS), the look-alike rule, the iDEX version and its numbers, the map check at Phalodi. Checked: every other program that builds flights uses whole blocks; `india_height.build` now refuses a picture that is not 1,536 m.
- **Flown again:** all 88, the same names and draws, whole squares (Ludhiana and Kedarnath: another square, since the first has no whole one), marks D5 to D7 unchanged; then the 88 with the second way, D8 to D10 unchanged. The earlier flights did not lead to any change of the software, except the valley repair, so the ground is as new as it was. What I had seen: the numbers above.

## Judged, test 3 flown again, 00:13 UTC, 2026-12-26 (`flights.md`), the version in use

88 flights, 13 areas, 4.6 hours, all flyable, everything at once (level day), whole squares. One scoring.

| # | Result | |
|---|---|---|
| D5 | 0 hazardous (0 at the 10 m limit as well) | met |
| D6 | 0 misleading | met |
| D7 | per area in `flights.md`, by difficulty below | reported |

| Difficulty set beforehand | Second photo | Flights | Pictures matched | At a wrong place | Trusted (15 m) | under 10 m | Never trusted | Trusted again after the lost odometry |
|---|---|---|---|---|---|---|---|---|
| easy (Rayalaseema, Bundelkhand, Delhi) | made | 12 | 50.0 % | 0 of 2,156 | 29.9 % | 5.8 % | 4 flights | 5 of 5 |
| medium (Ludhiana, Muktsar, Pilibhit, Kashmir) | made | 16 | 65.1 % | 0 of 3,650 | 53.7 % | 13.2 % | 0 | 14 of 15 |
| difficult (Phalodi, Mundra, Rajouri, Kumaon, Kedarnath, Hanle) | made | 24 | 50.9 % | 0 of 4,827 | 43.9 % | 10.8 % | 6 | 16 of 16 |
| difficult, Phalodi | real, three satellites within an hour | 36 | 82.3 % | 0 of 11,140 | 52.8 % | 13.8 % | 0 | 22 of 22 |

- **No wrong match among 21,773, largest error while trusted 8.3 m.** Trusted 43.6 % of the time with made second photos, 52.8 % with real ones (withdrawn flights: 23 and 31 %).
- **Made second photos flatter:** they are the first photo, altered. Only Phalodi has two real photos, and those were taken within one hour. A real gap of months is not in this test.
- **The difficulty classes do not hold, still:** easy is the worst of the three. The spread lies inside the classes: Phalodi 77, Ludhiana 73, Kumaon 71, Kashmir 68, Delhi 66, Pilibhit 62, Rajouri 51, Kedarnath 43 %; Mundra 23, Rayalaseema 19, Muktsar 19, Bundelkhand 2, Hanle 0 %. The two areas in Punjab, Ludhiana and Muktsar, lie 54 points apart.
- **Found but not believed:** the matcher's best place is within 5 m of the true one for 75 % of the pictures at Bundelkhand and 82 % at Mundra, but only 27 and 23 % pass its tests. At Hanle it is 30 % (4 % pass). So on dry open ground most of the loss is caution, on cold desert it is the matching itself. The second way (D8 to D10, next) is meant for the first kind.
- Four flights per area over one square each: too few for "works there" about any area.

## Judged, D8 to D10, 05:23 UTC, 2026-12-26: the 88 flights with the second way (`flights_second2.md`, counted by `count_second2.py`)

Flown once, 04:36 to 05:22 UTC, the same flights, draws and photos as the 88 above (paths checked equal). Only the front end differs.

| # | Result | |
|---|---|---|
| D8 | 0 hazardous, 0 misleading; largest error while trusted 8.3 m | met |
| D9 | all matches: 11 of 25,328 over 10 m off = 0.043 %; second way alone: 11 of 3,543 = 0.31 % | first half met, **second half missed** |
| D10 | no area lost; largest gain Rayalaseema +49.9 points, least Hanle 0 | met |

| Trusted time | without | with the second way |
|---|---|---|
| 13 areas, made second photo, 52 flights | 43.6 % | **56.4 %** |
| set beforehand as easy / medium / difficult | 29.9 / 53.7 / 43.9 % | 54.2 / 64.0 / 52.8 % |
| Phalodi, real second photo, 36 flights | 52.8 % | 56.8 % |
| all 88 | 47.4 % | 56.5 % (1.19 times) |

- **Dry open ground, where the place was "found but not believed", gains as expected before:** Rayalaseema 19.0 to 68.8 %, Bundelkhand 2.3 to 22.0. So do Kedarnath, 42.8 to 67.6, and Pilibhit, 61.7 to 77.3. Muktsar, Mundra and Bundelkhand stay under 30 %, Hanle at 0.
- **The 11 of D9** are eight seconds of one flight over Phalodi (photos of 05:34 and 05:48 the same day), 10.0 to 10.4 m off, always the same way. The first way, in the flight without the second, measures the same offset there (9.0 to 9.6 m). So the right place was found, and **the two photos lie 9 to 10 m apart there**. The mark stays missed. The filter used 4 of the 11; none was trusted (level 16.3 m and more). It is the same place that missed the mark in the withdrawn flights.
  **Corrected 2026-12-26:** the two photos lie only 4 to 5.5 m apart there; the rest is the heading error given to the simulated drone in a steep turn (`results/second_door/MAPS_APART.md`).
- **What this does not show:** photos months apart on these 13 areas. On real pairs (Veraval, corridor, finals) see `results/second_door/PASS_MARKS.md`.

**Found 2026-12-26, 09:43 UTC: these 88 flights with the second way asked its rule at the mirrored place** (`results/second_door/PASS_MARKS.md`, last section). They are kept as `flights_second2_mirror_fault` and flown again with the repaired line, same draws, D8 to D10 unchanged.
