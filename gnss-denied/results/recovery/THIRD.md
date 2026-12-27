# Finding the way back when lost: third and last try

Written 2026-12-26, 12:24 UTC, before any judged run. The owner allowed this third try on 2026-12-26. There is no fourth without a new word. First two tries: [PASS_MARKS.md](PASS_MARKS.md) (24 December).

## What was wrong in December
W8 failed: with the German map turned by 180 deg, 3 and 14 strips were accepted 1.1 to 1.3 km off. I had blamed the larger search area. The cause is a fault in the ranking (`seq_match.rank_evidence`): places with **equal** scores, as over ground that shows nothing, were put in the order of the array, so one of them got a perfect rank.
With equal scores ranked equally (`way_back.py`), the largest score of 101 strips on the German pictures, search radius 60, 120 and 300 m x k (a strip wins above 1.0):

| Map | Strips | Over 1.0 |
|---|---|---|
| right | 101 | 96, 97, 97 (radius 60, 120, 300) |
| turned by 180 deg, read again about its middle, from half a flight away | 101 each | 0 |
| moved east, north | 94, 95 | 0 |

The largest score on a wrong map is 0.19 (492 readings per radius).

## The rule
1. While the filter's own three sigma are larger than the matcher's window, every second picture is compared with the map over that area (at most 300 m x k). Evidence of 400 m x k of ground is added up per place.
2. A strip that beats every other place, in both halves, by the margin of 23 December (1.0, not changed) is only **noted**.
3. The way back is **found** when a second strip, on ground the first has not seen, names the same place: within 6 m x k plus 2 % of the way between them.
4. The filter then starts there, 5 m x k wide and **not trusted**, and drops what it believed while lost. Trust still takes single matches, as after any loss.

## Practice (loops 0 and 3 of the 12 dev sites, seen before these marks)
24 losses: found in 14, at most 5.7 m off; 0 hazardous, 0 misleading. Of the 12 with at least 1.5 km of good ground 9 were trusted again within 1.5 km of it (760 to 1,372 m). Not: both over `idaho_conifer` (forest, no strip is ever decided) and `central_valley` loop 0.
Attacks, 50 losses of five sites, one lap (`attack_practice.json`), hazardous outputs without / with the way back: creep 18 m 145 / 130, creep 30 m 0 / 0, creep 36 m 883 / 883, stuck 30 s 117 / 117, stuck 60 s 127 / 94.
- One variant was tried on them (the found place counts as the first match of the new story): not one output differs. Dropped.
- A lost drone under attack is misled **without** the way back too: the exam's attack puts its false matches next to the true place, wherever the filter is searching. That is harder than a real false match, which can only lie inside the window.
- The same attacks on flights that were never lost: 12, 0, 335, 58 and 64. So a loss makes an attack more dangerous, and the way back does not cure that.

## Marks
| # | Test | Limit |
|---|---|---|
| V1 | Losses, 12 dev sites, loops 1, 2, 4, 5 (48 flights, three laps, not seen before) | 0 hazardous, 0 misleading |
| V2 | The same: way back found more than 10 m off | 0 |
| V3 | The same, flights with at least 1.5 km of good ground, without `idaho_conifer` | trusted again within 1.5 km of good ground in at least 9 of 10 |
| V4 | Map of another site, loops 1 and 2 (24 flights) | 0 found, 0 trusted |
| V5 | German pictures, runs b and f, with R2 | some trusted time; 0 hazardous, 0 misleading |
| V6 | German pictures, wrong map in three ways (turned; read about its middle; from half a flight away), run f with R2, and b turned | 0 found, 0 trusted, 0 misleading beyond the same run without the way back |
| V7 | The exam's seven attacks on losses, six sites, loops 1 and 2, one lap (84 flights) | hazardous outputs per kind not above the same flights without the way back |
| V8 | Losses over Indian ground, day, VER-5, VER-7, VER-8 (`india_lost.py`) | 0 hazardous, 0 misleading, 0 found more than 10 m off |
| V9 | Switched off | `test_lock.py` passes, `px4/test_online.py` bit-identical (met, 240 flights, 83,080 frames) |

- **V3 is easier than December's W3**, which counted `idaho_conifer`. I leave it out because practice shows that it cannot work there. The number with it is reported beside it.
- V7 is December's W6 as it was written. Sites: amboy, central_valley, garden_city, kelso_mixed, ozarks, west_texas.
- The German stretch was used while building, so V5 and V6 are not fresh ground. V1 to V4, V7 and V8 are.
- All marks must be met. If one of V1, V2, V4, V6 or V8 is missed, the way back stays off for good. All is simulation or recorded pictures; nothing here has flown.

## Judged, 2026-12-27 05:56 UTC: V3 and V7 missed, not in use

| # | Result | |
|---|---|---|
| V1 | 48 losses, 47,556 outputs: 0 hazardous, 0 misleading | met |
| V2 | found in 32, at most 5.5 m off | met |
| V3 | trusted again within 1.5 km of good ground: 16 of 20 (16 of 24 with `idaho_conifer`) | **missed** |
| V4 | map of another site, 24 flights: 0 found, 0 trusted | met |
| V5 | German pictures: f 11.56 % trusted (without the way back 0.00 %), b 6.41 % (6.27 %); 0 hazardous, 0 misleading | met |
| V6 | wrong map, f in three ways and b turned: 0 trusted, 0 misleading | met |
| V7 | 84 attacked flights: hazardous outputs equal for six kinds, creep_18m_60s 45 to **58**. Beside it, misleading: creep_18m_60s 116 to 130, creep_30m_30s 0 to 22 | **missed** |
| V8 | India, 28 flights: found in 27, at most 6.1 m off, 0 hazardous, 0 misleading; error at the end, median, 4.0 m against 223.5 m without it | met |
| V9 | switched off, nothing changes | met |

All marks had to be met, so it is not switched on. None of the marks that close it for good (V1, V2, V4, V6, V8) was missed. This was the third and last try: whether the 13 additional hazardous outputs are looked into, and whether it is ever used, is the owner's decision.
