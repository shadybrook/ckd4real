# A second opinion lets weak right matches through

Written 2026-12-24 18:10 UTC, before any candidate was run. Development ground only. First of at most two tries for this cause. The locked exam, its scorer and the promotion rule are not touched.

**Cause.** The gates refuse 268 of 718 real pictures although the best place is right (`results/ext/why_lost.md`). `matcher_v2` finds every place twice, by normalised cross-correlation and by phase correlation, and logs how far the two are apart (`v2_agree_m`). Nothing uses it. Diagnosis (`sim/s0/ext/second_diag.py`), refused matches with signal where the two are within 2 m of each other:

| Margin over the runner-up | German real pictures, right / wrong (> 10 m) | Our dev flights, right / wrong |
|---|---|---|
| under 0.01 | 1 / 0 | 80 / 5 |
| 0.01 to 0.03 | 3 / 0 | 164 / 4 |
| 0.03 to 0.06 | 18 / 0 | 174 / 1 |
| 0.06 to 0.15 | 147 / 0 | 260 / 1 |

For comparison: the gates in use accept 9,994 matches on the same dev flights, 222 of them more than 10 m off.

**Rule** (`gates.GateConfig.second_margin_min`, candidate `sim/s0/nav_system_second1.py` on round 17): a match refused for a weak peak or a small margin counts all the same if both methods point to the same place within 2 m and the margin is at least 0.03. The 2 m are the gate's own old default; the 0.03 was read off the table above, so dev and the German stretch are no proof of it. The 652 random flights and the wrong-ground control were not looked at for this.

**What could go wrong:** both methods see the same two pictures and may fall for the same wrong place (dunes, rows, repeating fields). C1 and R1 look for that.

| # | Mark | Limit |
|---|---|---|
| G1 | German development stretch as in `why_lost.md` (real attitude sensor, lengths scaled): trusted time | at least 35 % (now 28.0 %), 0 hazardous, 0 misleading, no added match wrong |
| C1 | Control, wrong ground: the 718 pictures searched for 1 minute and 2 minutes of flight away from where they were taken (more than 1 km outside the window) | the new path adds at most 3 acceptances in 1,436 |
| D1 | Dev without attack, against round 17 | 0 / 0, availability at least 0.5 points higher |
| D2 | Dev, the exam's seven attacks, and the six bursts of `stuck_shapes.py`: hazardous in sum | neither more than round 17 |
| R1 | 652 random flights: matches the new path adds that are more than 10 m off | at most 1 % of the added ones |
| R2 | 652 random flights without attack | 0 hazardous, 0 misleading, availability higher than round 17 |
| R3 | 652 random flights, seven attacks, hazardous in sum | not more than round 17 |

All met: one run of the locked exam. One missed: not adopted as it is. The random flights were used for other questions before (strips, start), never for this one.

**Added 18:17 UTC**, after G1, C1, D1 and D2 were known and before R1 to R3 and C2 were: a control on our own ground, because the German country looks different everywhere and dunes or crop rows do not.

| # | Mark | Limit |
|---|---|---|
| C2 | Control, wrong ground at the 12 dev sites: every 6th stored picture searched at a random place of the same map, at least 250 m from its own | the second opinion adds not more acceptances than the gates in use make there themselves |

## Results so far, 18:21 UTC (R1 to R3 still running)

718 real pictures; matches only the new gates accept, more than 34 m off: 165, 0

| Gates | Accepted | Trusted | Hazardous / misleading |
|---|---|---|---|
| today | 415 | 28.0 % | 0 / 0 |
| with the second opinion | 580 | 53.9 % | 0 / 0 |

| Searched | Pictures | Left out: camera below the highest hill of the map | Never compared | Accepted by the gates in use | Added by the second opinion | Both methods within 2 m |
|---|---|---|---|---|---|---|
| 60 s of flight away | 711 | 7 | 4 | 0 | 0 | 0 |
| 120 s of flight away | 712 | 6 | 8 | 0 | 0 | 1 |

dev: 60 flights, 20770 frames, start known to 25 m

| | Available | Hazardous / misleading | single | stuck_10s | stuck_30s | stuck_60s | creep_18m_60s | creep_36m_120s | creep_30m_30s | Sum |
|---|---|---|---|---|---|---|---|---|---|---|
| round 17 | 36.45 % | 0 / 0 | 0 | 0 | 34 | 304 | 104 | 209 | 0 | 651 |
| + second opinion | 38.58 % | 0 / 0 | 0 | 0 | 30 | 214 | 111 | 180 | 0 | 535 |

Matches added: 436, more than 10 m off: 2 (0.46 %); accepted before: 9994, more than 10 m off: 222 (2.22 %)
Flights with more trusted time: 8, with less: 0; more hazardous under attack: 1, less: 6

shapes: 60 flights, 20770 frames, start known to 25 m

| | Available | Hazardous / misleading | 20 s, 10-60 m | 45 s, 10-60 m | 90 s, 10-60 m | 120 s, 10-60 m | 60 s, 60-150 m | 45 s, 60-150 m | Sum |
|---|---|---|---|---|---|---|---|---|---|
| round 17 | 36.45 % | 0 / 0 | 0 | 33 | 413 | 1334 | 67 | 57 | 1904 |
| + second opinion | 38.58 % | 0 / 0 | 0 | 0 | 268 | 1320 | 19 | 57 | 1664 |

Matches added: 436, more than 10 m off: 2 (0.46 %); accepted before: 9994, more than 10 m off: 222 (2.22 %)
Flights with more trusted time: 8, with less: 0; more hazardous under attack: 3, less: 6

| Site | Pictures | Accepted by the gates in use | Added by the second opinion | Both methods within 2 m |
|---|---|---|---|---|
| amboy | 348 | 0 | 0 | 1 |
| badlands | 348 | 0 | 0 | 0 |
| black_rock_playa | 348 | 0 | 0 | 0 |
| central_valley | 348 | 0 | 0 | 0 |
| chandler | 348 | 0 | 0 | 0 |
| garden_city | 348 | 0 | 0 | 1 |
| idaho_conifer | 340 | 0 | 0 | 0 |
| kelso_dunes | 348 | 0 | 0 | 1 |
| kelso_mixed | 348 | 0 | 0 | 0 |
| louisiana_marsh | 348 | 0 | 0 | 2 |
| ozarks | 348 | 0 | 0 | 0 |
| west_texas | 348 | 0 | 0 | 0 |
| all | 4168 | 0 | 0 | 5 |

| # | Result | |
|---|---|---|
| G1 | 53.9 % instead of 28.0 %, 0 / 0, none of the 165 added matches wrong | met |
| C1 | 0 added in 1,423 pictures; 13 more left out because the projection needs the camera above the highest hill of the map | met |
| C2 | 0 added in 4,168 pictures, 0 by the gates in use | met |
| D1 | 38.58 % instead of 36.45 %, 0 / 0 | met |
| D2 | 535 instead of 651; 1,664 instead of 1,904. In 1 and 3 single flights more than before | met |

## First try, 18:36 UTC: missed on the random flights, not adopted

random: 652 flights, 212969 frames, start known to 25 m

| | Available | Hazardous / misleading | single | stuck_10s | stuck_30s | stuck_60s | creep_18m_60s | creep_36m_120s | creep_30m_30s | Sum |
|---|---|---|---|---|---|---|---|---|---|---|
| round 17 | 40.90 % | 0 / 0 | 0 | 0 | 128 | 1088 | 1235 | 1715 | 0 | 4166 |
| + second opinion | 44.18 % | 0 / 56 | 0 | 0 | 89 | 863 | 1302 | 1685 | 11 | 3950 |

Matches added: 7529, more than 10 m off: 321 (4.26 %); accepted before: 119596, more than 10 m off: 1613 (1.35 %)
Flights with more trusted time: 211, with less: 29; more hazardous under attack: 32, less: 43

| # | Result | |
|---|---|---|
| R1 | 321 of 7,529 added matches more than 10 m off, 4.26 % (mark 1 %) | **missed** |
| R2 | 44.18 % instead of 40.90 %, 0 hazardous, **56 misleading** | **missed** |
| R3 | 3,950 instead of 4,166 | met |

**Cause: shifted photos, not mistaken places.** 299 of the 321 (93 %) lie up to 30 m to the east or west and at most 5 m to the north or south, where chance would put 5 %. None is more than 30 m off. The other 22 are 0.29 % of the added ones (0.26 % for the gates in use). At a place they all point the same way: 10.9 m east at r198, 13.3 m west at r049, 11.8 m west at r184, 11.4 m east at r065. The matches the gates already accept have the same offset there. These sites were known from wave 1 (`research/LOG.md`): photo and map are shifted against each other, mostly over woods.
All 56 misleading outputs come from one flight at r184, where the certificate promises 2.1 m and the photos are some 12 m apart. Round 17 stays at 0 there because it seldom gets enough matches to be trusted, not because it notices.

**A known start notices** (looked at on six such sites after the result, so no proof): with the start told to 3 m, r184 has 45 misleading outputs, with the start as evidence (`start.py`, the third try now flying live) none.

## Second and last try, written 18:36 UTC before it was run on any flight but those six sites

The same gates, together with the start as evidence: `nav_system_second2.py` = `nav_system_second1.py` + `start.watch`. Compared with `nav_system_start1.py` (round 17 + start). Start 2 m wrong per axis, told 3 m, as in the live flights; the start errors are drawn anew. If the start is not known better than 5 m, it is the first try again.

| # | Mark | Limit |
|---|---|---|
| S1 | 652 random flights without attack | 0 hazardous, 0 misleading, availability at least 2 points above `nav_system_start1` |
| S2 | the same, seven attacks, hazardous in sum | not more than `nav_system_start1` |
| S3 | Dev without attack; seven attacks | 0 / 0, availability higher; not more hazardous |
| S4 | Veraval, 48 stored flights, never used for this question, map bound from the map check | 0 / 0, no added match more than 10 m off, availability not lower |

R1 is **not** repeated as a mark: over shifted photos it counts right places as wrong. The share is reported all the same. This makes the second try easier on that point, and it is the reason why S1 asks for 0 misleading outputs at the very same places.
**Not new ground:** the 652 flights and their sites are known by now, so S1 and S2 are development. Proof needs sites nobody has looked at (a download, the owner's yes) and live flights.
All met: one run of the locked exam, where the start is known to 25 m only, and a proposal to the owner. One missed: closed.
