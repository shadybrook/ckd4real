# Candidate for round 18: round 17 + lost odometry + near. Marks

Written 2026-12-26 13:20 UTC, before the combination was run anywhere except for the check "switch off = as before" (12 runs, bit-identical).

**Why.** The version in use is still round 12. Round 17 has been exam champion since Dec 24 and met all marks live in PX4 (`results/live17`), but was never put into use: on the exam's test sites its three watches cut the outputs that are wrong and trusted during creeping attacks from 1,596 to 305, with more trusted time. "Near" adds trusted time (`PASS_MARKS.md` here). Both together make one candidate, `nav_system_next1.py`.

Stored flights, as for "near": India day and hard (VER-5, -7, -8), 13 areas of India, 780 random US flights; seven attacks, one placement a flight. Four systems side by side: round 12 (in use), round 17 + lost, round 12 + near, all together.

| # | Mark | Limit |
|---|---|---|
| E1 | Without attack, each set: hazardous; misleading | 0; not more than in use |
| E2 | Trusted time | India day at least 3 points over the version in use; no set less |
| E3 | Hazardous outputs under the seven attacks, each set | at most half of the version in use |
| E4 | False speed of the odometry, day, hard and 13 areas together: runs with a hazardous output; misleading outputs | not more than in use |
| E5 | Kept flights of the loop (`loop.py check`) with the candidate | none less safe |
| E6 | Locked exam, once, against `score_stripexam_memory1.json` | promoted by `compare_gauntlet.py` |
| E7 | Live in PX4: the 24 flights of `live17` and their marks V1 to V4 | met |

E1 to E5 first. The exam only if all five are met; PX4 only after the exam. If "near" misses its own marks, round 17 + lost is judged alone by E1, E3 to E5 and E7 (it is champion already, E6 does not apply).

## Result, 2026-12-26 14:13 UTC

"Near" missed its own marks, and the combination misses E1 (11 misleading outputs on the US flights). So round 17 + lost is judged alone:

| # | Result against the version in use (round 12) | |
|---|---|---|
| E1 | 0 hazardous, 0 misleading without attack in all four sets (269,036 outputs) | met |
| E3 | hazardous outputs under the seven attacks: India day 923 -> 614 (0.67), hard 547 -> 403 (0.74), 13 areas 3,643 -> 2,032 (0.56), US 17,611 -> 5,104 (0.29); asked was half in each set | **missed in the three Indian sets**, met in the US |
| E4 | false speed nobody reports: runs with a hazardous output 3 -> 2, misleading outputs 604 -> 420 | met |
| E5 | 42 kept flights: 3,161 -> 3,152 trusted outputs, 0 / 0 | met |
| E7 | round 17 met V1 to V4 live on Dec 24; not flown yet together with "lost" | open |

Trusted time without attack: 43.7 -> 43.6, 7.1 -> 7.0, 47.4 -> 47.3, 38.0 -> 37.5 %. No set is less safe than with the version in use, but a mark is missed, so it does not go in by itself: the owner decides. If yes, E7 is flown first.
