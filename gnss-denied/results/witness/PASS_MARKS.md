# Weak matches as witnesses: pass marks

Written 2026-12-24, 13:33 UTC, before any code or run. First cause of loop round 1, first of at most two tries. Why: `results/analysis/README.md`.

**V1.** Matches the gate throws away are kept as votes for a place (match minus odometry). A *rival story* is a weak match that agrees within 6 m with at least three earlier ones of the last 40 s, spread over at least 80 m of flight, and has more votes than the filter's own position. While there is one, the protection level reaches at least from the filter's position to the rival's, plus 6 m, minus what the odometry may have drifted since (3 % of the distance flown, S1's odometry). It ends when weak matches side with the filter in the same way.
Position, used matches and alarms of the filter are untouched, the level is never lower. So no hazardous or misleading output can be added. All constants are the filter's own (6 m, 40 s, 80 m) or S1's.

| # | Mark | Limit |
|---|---|---|
| V-1 | Dev, attacks (round 12: 2,996) | at most 2,400 |
| V-2 | Dev, available (29.44 %) | at least 28.94 % |
| V-3 | 652 random flights, once, if V-1 and V-2 are met | cost per site at most 1.0 point; attacks lower |
| V-4 | Level never lower, position the same | every frame |

**Known limit.** In the exam a false match takes the place of every match while it lasts, so weak matches speak only before and after it.

## V1: all marks met at the first try (13:40 UTC, `v1_dev.md`, `v1_random.md`)

| | Round 12 | With witnesses | Mark |
|---|---|---|---|
| Dev, attacks | 2,996 (0 / 0 / 150 / 795 / 395 / 1,656 / 0) | **2,114** (0 / 0 / 91 / 388 / 349 / 1,286 / 0) | at most 2,400: met |
| Dev, available | 29.44 % | 29.44 % | at least 28.94 %: met |
| 652 random flights, attacks | 18,755 | **14,284**, fewer at 47 sites, more at none | lower: met |
| 652 random flights, available per site | 38.04 % | 37.94 % (-0.10 +- 0.20) | cost at most 1.0: met |
| Level never lower, position the same | | checked on every frame | met |

0 / 0 without attacks on both sets. Nothing was changed after the first run. Worst site: `r128`, 16.6 points of trusted time lost.
Attack placement on the random flights differs from `strips/random_s1_s2.md` (other random stream), so its totals (17,885) are not to be compared with these.
Left: creeping false matches start at the truth and move slowly, like odometry drift. They fall by only 20 % on dev and 13 % on the random flights; the stuck ones by 49 and 50 %. Next: the locked exam once, on top of whichever version is champion then.

## V1 on top of the new champion (S1 strips): marks, 13:44 UTC, before any run

S1 beat round 12 on the exam at 13:44 UTC. Candidate: `nav_system_s1witness.py` = S1's outputs, then `witness.watch` unchanged. First dev; the locked exam once, only if dev meets its marks.

| | Mark, against S1 |
|---|---|
| Dev | available at least 30.30 % (S1: 30.80); attacks at most 1,900 (S1: 2,383) |
| Test, read after the one run | 0 / 0 without attack; no kind of attack above S1 (0 / 0 / 73 / 136 / 232 / 1,026 / 0); available at most 1.0 point under S1's (38.7 %) |

**Dev on top of S1: both marks met (13:45 UTC, `v1_on_s1_dev.md`).** Available 30.80 % (unchanged), attacks 0 / 0 / 93 / 237 / 291 / 1,069 / 0 = **1,690** (S1: 2,383), 0 / 0. Next: the locked exam, once: `python evaluate_gauntlet.py --system nav_system_s1witness --out results/gauntlet/score_s1witness.json`.

## V1 passes the locked exam on top of S1, all test marks met (13:47 UTC, `results/gauntlet/score_s1witness.md`, scored once at 6d7002b)

| Test split | Round 12 | + strips (13) | + witnesses (14) |
|---|---|---|---|
| Available | 34.6 % | 38.7 % | 38.7 % |
| Hazardous / misleading without attack | 0 / 0 | 0 / 0 | 0 / 0 |
| Attacks: single, stuck 10 / 30 / 60 s, creeps | 0 / 0 / 134 / 321 / 300 / 1,296 / 0 = 2,051 | 0 / 0 / 73 / 136 / 232 / 1,026 / 0 = 1,467 | 0 / 0 / 53 / 58 / 184 / 935 / 0 = **1,230** |

Rule 4b (safety fix): PROMOTE. **Round 14, `nav_system_s1witness.py`, is the exam's champion.** 1,119 of the 1,230 left are creeping false matches (`white_sands`, `wichita`, `outer_banks`).
