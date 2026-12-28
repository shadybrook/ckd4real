# The second matcher over Indian ground: pass marks

Written 2026-12-25, 10:24 UTC, before any flight with it.

**Cause.** Over Indian fields only 42 % of the pictures give a match, and the position is trusted 30 % of the time (`results/india_real/PASS_MARKS.md`). The front end has two ways in: one matcher with a clear peak, or **both matchers pointing at the same place within 3 m** with 0.10 of margin together ("agree", `frontend.py`). The second way is open only on ground that two older photos show to have held still.
Our Indian maps have no such older photos, so the second way has been **shut in every Indian test so far**, iDEX included. That was never a decision, it follows from an empty list in the map's certificate.

**Seen before writing this** (development ground, `real_pairs.json`): 19 real pairs of dates, 5,491 patches: the first way takes 3,050 (56 %), the second 1,028 more (together 74 %). Of the 1,028, 0 are over 10 m off and 3 over 5 m. With the window at a wrong place: 1 of 3,847 taken.
And the practice places (non-commercial, not for iDEX): taken only by the second way with the photos at most 12 months apart 0 of 782 over 10 m off; 1 to 2 years apart 54 of 1,382, nearly all in places photographed from the side.

**The rule tested.** On a map that passed the map check against Sentinel-2 (`results/india_sets/sentinel.md`) and is **at most 12 months old**, the second way is open everywhere on the map. Everything else as before: `nav_system.py`, both matchers, their gates. No number is set anew except the 12 months, which come from the table above.
Program: `india_real.py fly --level day --second`; same 68 flights, same draws as on this morning's runs. All pairs of the Veraval blocks are 9 to 32 days apart.

| # | Mark | Limit |
|---|---|---|
| K1 | Day: hazardous; misleading; trusted while the loss is reported | 0; 0; 0 |
| K2 | Day: accepted matches over 10 m off, all / only the second way | at most 0.1 % each |
| K3 | Day: trusted time (15 m), now 30.0 % | at least 36.0 % |
| K4 | Hard: hazardous; misleading; accepted matches over 10 m off | 0; 0; at most 0.5 % |
| K5 | The seven attacks of the exam, laid over the recorded day flights with and without the second way (3 placements each): hazardous in sum | not more with it than without it |
| K6 | Window never holds the true place, the six one-date areas and the 13 wide areas (`away`, running since 10:17 UTC, no number seen): taken only by the second way | at most 0.2 % of the windows |
| K7 | **Prediction for the 65 locked places,** none of them fetched: photos at most 12 months apart, taken only by the second way, 10 m or more off | at most 0.2 % |

Told beside them: calm level; each block; flights never trusted; under 10 m; each kind of attack.
**At most two tries.** The exam cannot judge this: its maps have older photos and do not change. So if all marks are met it goes to the owner for a decision, as mark R3 says. The version frozen for iDEX (76eaa82) stays as it is.
**What this cannot show:** another season (all photos are from October to December), photos taken from another side, a camera's own picture.

## Added 10:32 UTC, before the first flight

**A known danger.** Over a planned American town (`garden_city`, blocks repeating every 97 m) 71 of 73 wrong matches came in through this second way: two matchers that see the same repeated street agree on the wrong one. Indian colonies, plots of one size (Punjab) and rows of solar panels (Phalodi) can do the same. K6 asks exactly there. VER-1 to VER-8 have little of it, so K1 to K4 alone would not show it.
If K6 is missed there, the second try is fixed now: the second way stays shut wherever the map repeats itself, seen from the map photo alone before the flight.
**Looked at in replays of the recorded day flights, and dropped** (filter only, no flight): letting a match in without new proof while the level is only a little over 15 m (limit 17, 19 or 22 m instead of 15) gives 30.0 to 30.3 % trusted instead of 30.0 %. No proof at all would give 48.0 %, and 34 % more hazardous outputs under attack (10,485 for 7,801). So the proof is what costs time, and it is worth its price; more matches are the way.

## First try judged, 2026-12-25, 11:34 UTC: much better, **but K2 is missed, so it is not adopted as it is**

68 day flights (`results/india_real/day_second/`), one run, nothing changed in between.

| # | Way shut (this morning) | Way open everywhere | |
|---|---|---|---|
| K1 | 0 / 0 / 0 | 0 hazardous, 0 misleading, 0 trusted while the loss is reported | met |
| **K2** | 0 of 9,916 | 7 of 15,082 over 10 m off (0.05 %); **only the second way 7 of 5,185 = 0.135 %** (10.0 to 12.0 m, one 20.9 m; none was used by the filter) | **missed** (mark 0.1 %) |
| K3 | 30.0 % trusted | **52.0 %** | met (mark 36) |
| K5 | 12,443 hazardous outputs in 500,493 (23,833 frames, 7 attacks, 3 placements) | **7,958** | met |
| K6, 13 wide areas | first way 2 | second way 199 of 205,116 windows = 0.097 % (Delhi 0.53 %) | met; the six one-date areas are still to come |

Trusted per block, shut -> open: VER-1 20 -> 44, VER-2 16 -> 45, VER-3 23 -> 72, VER-4 26 -> 42, VER-5 71 -> 79, VER-7 24 -> 43, VER-8 22 -> 59 %. Never trusted: 20 flights before. Losses begun in trust and trusted again: 43 of 46.

**Mark D4 of the wide areas is missed through the second way:** 49 repeating stories in 15 of 368 series, where none is allowed. Looked at one by one (`india_wide/away.json`):
- 103 of the 201 matches taken lie **within 10 m of the true place**. My control promised a window that never holds the true place, but a window moved 90 m along the diagonal ends 3.6 m beside it. That is a flaw of the test, not of the matcher; the count above stays as it is.
- 98 (0.048 %) are truly wrong, 13 repeating stories in 10 series: Delhi, Punjab (Ludhiana, Muktsar), Phalodi, Hanle. Their place looks like the true place in the map itself: where both can be seen, the look-alike found from the map alone is the true place to the metre.

So the second try is the one fixed above at 10:32 UTC.

## Second and last try: shut where the map repeats itself. Marks written 11:34 UTC, before any flight with it

**Rule** (`sim/s0/repeats.py`): take the matched place of the map; score both matchers there against every other place of the same map within 200 m, 6 m around itself left out; **likeness** = the best mean of the two scores at one place. The second way counts only if the likeness is **under 0.20**. It needs the map photo only and can be a table made before the flight.
The 0.20 was read off the 98 false matches: 87 of them lie at or above it, and 16 % of random places in the 13 areas do (21 to 31 % at Veraval). At Veraval only the maps were looked at, no flight.

| # | Mark | Limit |
|---|---|---|
| K1 to K5 | as above | unchanged |
| K6b | **New windows** in the 13 areas and the six one-date areas (new seeds; the true place at least 15 m outside the window): taken only by the second way with the rule | at most 0.02 % of the windows, no area above 0.1 %, no repeating story (three within 100 m, errors over 10 m and within 6 m of each other) |
| K7 | prediction for the 65 locked places | unchanged, with this rule |

If one is missed the cause is closed and the numbers go to the owner as they are.

## Second try judged so far, 2026-12-25, 12:52 UTC (`results/india_real/day_second2/`, `away.md`, `attacks_second_try.md`)

| # | Shut (this morning) | First try, open everywhere | **Second try, open where the map does not repeat** | |
|---|---|---|---|---|
| K1, day | 0 / 0 / 0 | 0 / 0 / 0 | **0 / 0 / 0** | met |
| K2, all matches; second way alone | 0 of 9,916; - | 7 of 15,082; 7 of 5,185 (0.135 %) | **3 of 13,873 (0.02 %); 3 of 3,967 (0.076 %)** | met |
| K3, trusted at day | 30.0 % | 52.0 % | **47.7 %** | met |
| K5, seven attacks, 3 placements | 12,443 | 7,958 | **8,376** (10 s stuck 25 -> 26, every other kind lower) | met |
| K6b, new windows, 19 areas | first way 10 of 218,569 | second way 96 (0.044 %), 10 repeating stories | **7 (0.0032 %), largest area Delhi 0.024 %, no repeating story** | met |
| K4, hard | 0 / 0; 0 of 5,625 wrong | not flown | **0 / 0; 10 of 9,598 (0.10 %)** | met |

Told beside them, day: never trusted 20 / 5 / 8 of 68 flights; under 10 m 5.8 / 10.8 / 9.7 % of the time; error while trusted, 95 %: 4.7 / 4.9 / 4.8 m, largest 7.3 / 8.0 / 8.0 m; losses begun in trust and trusted again within 60 s: 20 of 29 / 43 of 46 / 36 of 42.
Trusted per block with the rule: VER-1 40, VER-2 38, VER-3 69, VER-4 44, VER-5 78, VER-7 37, VER-8 37 %.
One smoke test of the window program was seen before its run (Thar, one series of 585 windows, 0 taken).

## Hard level flown, 2026-12-25, 13:57 UTC (`results/india_real/hard_second2/`): all marks of the second try met

| Hard, 68 flights | Shut | With the rule |
|---|---|---|
| Trusted | 4.7 % | **8.3 %** |
| Never trusted | 44 of 68 | 30 of 68 |
| Hazardous / misleading / trusted while lost | 0 / 0 / 0 | 0 / 0 / 0 |
| Pictures matched | 16.8 % | 28.6 % |
| Search centre over 60 m off | 9,205 of 33,516 pictures | 8,833 |
| Losses begun in trust, trusted again within 60 s | 4 of 10 | 4 of 16 |
| Matches over 10 m off, second way alone | - | 10 of 3,738 (0.27 %); no limit was set for it at this level; the filter used none of them |

**Every mark of the second and last try is met. It is not adopted by that: the owner decides,** after the finals (`results/india_sets/FINAL_MARKS.md`) and the 13 areas have been flown with it. It never goes into the frozen iDEX version.
**What it does not repair:** in hard weather a flight that is lost stays lost (4 of 16). That is the next cause, not this one.

## The 13 wide areas with the second way (D8 to D10), 16:21 UTC, 2026-12-25

**Withdrawn in the night: 39 % of the pictures lay outside the photo, a fault of the test set-up (`results/india_wide/PASS_MARKS.md`, end). Flown again whole, see the end.**

Flown by sub-session B (branch `swarm/wave3-long`, b44b68e, `results/india_wide/flights_second2/`), recounted here from its raw flights: all numbers equal. The same 88 flights as test 3.

| # | Result | |
|---|---|---|
| D8 | 0 hazardous, 0 misleading | met |
| D9 | all matches: 16 of 16,676 over 10 m off = 0.096 %; second way alone: 16 of 2,025 = 0.79 % | first half met, **second half missed** |
| D10 | no area lost more than 3 points: the only loss is Phalodi with real photos, 30.6 -> 29.2 %. Made photos together 23.4 -> 27.9 %; most gained: Mundra 16.0 -> 30.6, Bundelkhand 0.8 -> 10.2, Kumaon 32.2 -> 41.0 % | met |

**The 16 of D9** lie within eight seconds of one flight at Phalodi (pair 05:34 and 05:48 of the same day), 10.0 to 10.9 m off, always the same way. The first matcher, in the flight without the second way, measures the same offset there: (-3.3, -9.2) and (-1.6, -9.2) m. So the matches found the right place, and **the two photos are locally 9 to 10 m apart** although the shift of the whole scene had been taken out. The mark stays missed; it is not a sign that the second way takes wrong places. None of the 16 was trusted (level 17 to 28.5 m).
**Corrected 2026-12-26:** the two photos lie only 4 to 5.5 m apart there; the rest is the heading error given to the simulated drone in a steep turn (`MAPS_APART.md`).
For the map check it means: one shift for a whole photo is not enough, neither along 21 km (Veraval) nor within 1.5 km (Phalodi).

## Calm level, for the record, 18:24 UTC, 2026-12-25 (no mark was set)

68 flights: 43.1 -> 64.4 % trusted, 9.1 -> 14.5 % under 10 m, 0 hazardous, 0 misleading, 0 of 13,337 matches wrong.

## The 13 wide areas, flown whole, 05:23 UTC, 2026-12-26 (`results/india_wide/PASS_MARKS.md`, end)

D8 met (0 hazardous, 0 misleading), D10 met (no area lost), D9 first half met, second half **missed**: 11 of 3,543 matches of the second way alone over 10 m off (0.31 %, 0.1 % asked), all at one place where the photos lie 4 to 5.5 m apart and the simulated heading error adds 6 m (corrected 2026-12-26, `MAPS_APART.md`).

## For the owner's decision: all tests of the second way (second try) side by side

| Test | Flights | Trusted without / with | Hazardous, misleading | Second way alone over 10 m off | Marks |
|---|---|---|---|---|---|
| Veraval, day | 68 | 30.0 / 47.7 % (1.59 times) | 0, 0 | 3 of 3,967 (0.076 %) | all met |
| Corridor, one hour each | 12 | 15.9 / 24.0 % (1.51 times) | 0, 0 | 8 of 7,178 (0.111 %), none used by the filter | L5 missed (0.1 %) |
| Final places, day | 20 | see `FINAL_RESULT.md` (1.07 times) | 0, 0 | 0 of 612 | gain missed (1.2 times) |
| 13 areas | 88 | 47.4 / 56.5 % (1.19 times) | 0, 0 | 11 of 3,543 (0.31 %) | D9 second half missed (0.1 %) |

**In none of these flights was an output hazardous or misleading, with it or without it.** Under the seven attacks (Veraval, K5) it had 8,376 hazardous outputs instead of 12,443; one of the seven rose, 10 s stuck, 25 to 26. Three of the four tests missed one mark each. By the rule it is not taken into use without the owner's word. It never goes into the frozen iDEX version.

## Owner's decision, 2026-12-26: "Use the second method"

Asked was: into the version in use, not into the iDEX one. In use since 06:46 UTC (`px4/chain.py`, `second_way`), **although three of its four tests missed one mark each**; the marks stay missed.
- **Where:** maps without older photos of the same ground, such as all Indian ones; there it was shut until now. Open where the map does not look like itself within 200 m, as tested.
- **Not changed:** maps with older photos (all exam sites): both matchers agreeing counts there on tiles that held still, since round 4. The exam, its scores and the scorer. The frozen iDEX version 76eaa82 and everything handed in with it.
- **Real drone flights:** tested the same day, `REAL_MARKS.md`: 0 wrong places among 419 matches it took alone, far more trusted time; the replay of real flights follows the rule too since then.
- Old tests keep saying which version they mean: `--second 0` is the one before.

## A fault in the program, found 09:43 UTC, 2026-12-26: every flight so far asked the rule at the wrong place

The onboard-map session found it, a test of this session confirms it: `repeats.Ground.stable` counted the rows of the map from the north, but the map it is given starts in the south. So in every flight the second way was opened or shut by the look of the place **mirrored north to south**. The rule itself, its limit of 0.20 and the marks are not touched by this; the tests on photo pairs and windows (K6, K6b, K7, the practice places) looked at the right place, because they do not use this function.

**Touched** (what they measured is true for the program that flew, which is not the rule that was written): the second try's day, hard and calm flights over Veraval, its attacks, the 88 flights over the 13 wide areas, the finals of 2026-12-25 with the second way, the real pictures of Germany and Ohio with the second way, and all heading runs. **Not touched:** the version frozen for iDEX (it has no second way), the exam (its maps have older photos), everything with the way shut or open everywhere.

**How it could stay hidden:** the test asked at the exact middle of the map, where the mirrored place is the same place. `px4/test_second_way.py` now has a map that repeats in one corner only, and rendered pictures that must match the map where the rule asks (0.32 to 0.82 there, at most 0.09 at the mirrored place). With the old line the test fails.

**What follows.** The flights are flown again with the same draws and the repaired line; nothing else is changed. The faulty ones are kept beside them (`*_mirror_fault`). Marks K1 to K5 and those of the wide areas stand as written. This is a repair, not a third try: if a mark is missed, the cause is closed and the way is shut again until the owner decides. The finals are not flown again: they were for one look only.
**Expected, written before the new flights:** fewer wrong places through the second way (Veraval day 3 of 3,967; wide areas 11 of 3,543, where D9 was missed), trusted time about the same.

## With the repaired rule: K2 is missed, the way is shut again (10:25 UTC, 2026-12-26)

| Second way | Matched | Over 10 m off, all | second way alone | Trusted | under 10 m | Hazardous / misleading / trusted while lost | Largest error while trusted | Never trusted |
|---|---|---|---|---|---|---|---|---|
| shut | 41.6 % | 0 of 9,916 | 0 of 1 = 0.000 % | 30.0 % | 5.8 % | 0 / 0 / 0 | 7.3 m | 20 |
| open everywhere | 63.3 % | 7 of 15,082 | 7 of 5,185 = 0.135 % | 52.0 % | 10.8 % | 0 / 0 / 0 | 8.0 m | 5 |
| mirrored (faulty) | 58.2 % | 3 of 13,873 | 3 of 3,967 = 0.076 % | 47.7 % | 9.7 % | 0 / 0 / 0 | 8.0 m | 8 |
| **by the rule** | 57.2 % | 4 of 13,626 | 4 of 3,721 = 0.107 % | 47.4 % | 9.3 % | 0 / 0 / 0 | 8.0 m | 6 |

Trusted per block, in the same order: VER-1 20 / 44 / 40 / 40, VER-2 16 / 45 / 38 / 38, VER-3 23 / 72 / 69 / 66, VER-4 26 / 42 / 44 / 39, VER-5 71 / 79 / 78 / 78, VER-7 24 / 43 / 37 / 37, VER-8 22 / 59 / 37 / 52

- **K2 missed:** second way alone 4 of 3,721 = 0.107 %, the mark is 0.1 %. K1 and K3 (47.4 % trusted, mark 36) are met. My expectation of fewer wrong ones was wrong too: 4 instead of 3.
- The four lie 10.0 to 12.0 m off, two of them the same place in one flight; the filter used none. Of the seven that come in when the way is open everywhere the rule keeps out three, among them the only one far off (20.9 m), and with them 28 % of the matches this way brings.
- As said before the flights: **shut again** in `px4/chain.py` (`OPEN_WITHOUT_YEARS = False`), in `india_real.py`, `india_wide.py` and in the replays of real pictures, until the owner decides. The flights in hard weather, over the 13 areas and on the real pictures are still flown again, so that the decision rests on right numbers.

## The sets that were still open, counted 15:37 UTC, 2026-12-28, all with the repaired rule

| Set | Flights | Trusted, way shut -> by the rule | Hazardous / misleading | Second way alone over 10 m off | Mark |
|---|---|---|---|---|---|
| Veraval, hard weather (`repaired_hard.md`) | 68 | 4.7 -> 7.5 % | 0 / 0 | 9 of 3,443 = 0.261 % | K4 met: all matches 9 of 9,294 = 0.10 %, asked 0.5 % |
| 13 wide areas (`count_second2.py`) | 88 | 47.4 -> 55.9 % | 0 / 0 | 11 of 3,280 = 0.335 %, all in one flight at Phalodi (`MAPS_APART.md`) | D8 and D10 met (no area lost trust), D9: all matches 0.044 % met, second way alone **missed** (0.1 %) |
| Germany, real drone photos | 1 (718 photos) | 6.3 -> 45.0 % | 0 / 0 | 8 of 136 over 10 m (largest 14.7), 0 at a wrong place (34 m at its scale) | R1 to R4 met |
| Ohio, real drone photos | 20 draws (760) | 4.2 -> 57.0 % | 0 / 0 | 0 of 360 (largest 3.1 m) | R1, R2, R5 met |

1,436 windows at least 1 km from the true place: taken by neither way (R3 met).

**Still missing for a decision: the attacks, with round 17,** the version in use since Dec 27. Written before that run (`with_round17.py`, stored flights replayed, three placements of the seven attacks, the same draws with the way shut and by the rule, Veraval day and hard and the 13 areas):

| # | Mark |
|---|---|
| Q1 | round 17, no attack: 0 hazardous, 0 misleading in each set |
| Q2 | round 17 under attack: hazardous outputs with the second way not more than with the way shut, in each set |
| Q3 | round 17 under attack: not more with the second way than round 12 has with the way shut (what the drone had until Dec 26), in each set |

### Judged 16:13 UTC, 2026-12-28 (`with_round17_day.md`, `_hard.md`, `_wide.md`; 224 flights, seven attacks, three placements each)

| Set, round 17 | Trusted, shut -> by the rule | Dangerous outputs under attack, shut -> by the rule | round 12 with the way shut | Q1 | Q2 | Q3 |
|---|---|---|---|---|---|---|
| Veraval, ordinary day (68) | 30.0 -> 47.2 % | 6,580 -> 4,991 | 12,443 | met | met | met |
| 13 wide areas (88) | 47.3 -> 55.8 % | 6,477 -> 6,003 | 11,623 | met | met | met |
| Veraval, hard weather (68) | 4.7 -> 7.0 % | 1,663 -> 1,922 | 2,475 | met | **missed** | met |

Without an attack: 0 hazardous and 0 misleading outputs in all 224 flights, either way. In hard weather the way lets some attacks through more often (10 s stuck 0 -> 20, the fast creep 19 -> 46, the long creep 1,208 -> 1,434).

**All open marks of the second way together:** K2 missed (0.107 % of its matches over 10 m off, 0.1 % allowed), D9 second half missed (0.335 %, all in one flight at Phalodi), Q2 missed in hard weather. Everything else met.

## Decision, 2026-12-28, 16:59 UTC: open

The owner was shown the table above with the three missed marks (K2, D9 second half, Q2 in hard weather) and decided: turn it on in the version that flies. The marks stay missed; the decision does not turn them into met ones.

- `px4/chain.py` `OPEN_WITHOUT_YEARS = True`; `ext/replay_flight.py`, `ext/ltc_run.py`, `india_real.py` and `india_wide.py` follow it by default and can still shut it for comparison with older runs.
- Not changed: the 25 exam sites (`test_second_way.py` compares them), the scorer, and the version frozen for iDEX (76eaa82).
- Known price: in hard weather a planted fault gets through more often, 1,922 dangerous outputs instead of 1,663 with it shut (round 12 without it: 2,475).
- Checks after opening it (17:36 to 17:42 UTC): scorer lock before and after, second way, chain, live filter, confirming loop, following PX4, frames, lock images, plan, anchors, attitude, drift, estimator, valley, relevel, structure, exam strips, realism, round 17 with losses: all passed; `loop.py check`: 42 kept flights, nothing less safe. `test_height.py`: its comparison with the exam flights passes, its last line fails since long before, because it asks that no file has changed since 2026-12-23. `test_round14.py` needs stored pictures and was not run.
