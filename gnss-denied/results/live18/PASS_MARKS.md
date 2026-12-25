# The start as evidence (third try) in the closed loop

Mark X5 of `../stuck/PASS_MARKS.md`. Marks written 2026-12-24 17:46 UTC, before its first flight in PX4. X1 to X4 are met. The live version (`px4/round18.py`) equals `sim/s0/nav_system_start1.py` in 216 dev flights, 74,772 frames, told a start known to 3 m; the test set the level in 6,057 of them.

**How the attack was chosen: on round 17 alone, the third try was not run on it.** The creep of `../live17` in eight recorded flights was replaced by a stuck match (true position plus a fixed offset).
- 60 or 120 s from the start of the survey, 20 to 50 m: round 17 is never fooled (0 of 48 replays). Flying that would prove nothing.
- 120 s after 120 to 240 s without any usable match: fooled in up to 12 of 24 replays, mostly by small offsets. After so long the odometry is uncertain by 15 m and more, so a start cannot contradict 20 m. Known limit, not flown.
- **225 or 300 s: fooled in 20 to 24 of 24 replays,** also after right matches in the hover. The exam flies at 10 m/s, the survey at 4 m/s: 225 and 300 s cover the 900 and 1,200 m of 90 and 120 s there. The locked exam's longest burst is 60 s.

| Set | Flights | Compared with |
|---|---|---|
| `live18_s1` | the eight flights of `live17_s1`, no attack | `live17_s1` (stored) |
| `live18_stuck` | vertical start, 30 s hold, eight sites; stuck match 30 m off from the survey's first metre for 225 s, and 20 m off from 60 s on for 300 s (16) | `live18_stuck_r17`: the same 16 with round 17, flown now |

| # | Mark |
|---|---|
| W1 | `live18_s1`: 0 hazardous, 0 misleading. One hazardous output stops the campaign |
| W2 | `live18_s1`: within 15 m in hold and survey in 8 of 8; trusted at most 1 point less than the stored flights |
| W3 | `live18_stuck`: at most half of round 17's hazardous outputs in sum over the 16 pairs, and in no flight more. If round 17 has none, it proves nothing and is reported so |
| W4 | 99 % of frames within 0.5 s |

**Told beside the marks:** both attacks apart, misleading outputs, how far the vehicle strays, and whether it finds back after the attack. The second attack is meant to be hard: a small offset, and it starts later.
**Known beforehand:** the attack changes the single match only; strips made in flight stay right. One try; nothing is tuned on these flights. If W1 to W4 are met, the third try is adopted into the closed loop's candidate; whether that becomes the default is the owner's decision.

**Round 12, the version in use, has the same hole** (2026-12-24 17:47 UTC, the same replays, first direction): 30 m off for 60 or 120 s: 0 of 8 fooled; for 225 s: 8 of 8, 1,032 hazardous outputs; 20 m off for 300 s from 60 s on: 7 of 8, 2,806.

## Result, 20:18 UTC: W3 and W4 missed, not adopted

| Flight | Trusted after GNSS loss | Hazardous / misleading | Farthest from the commanded point, m | Positions sent to PX4 | Level set by the start, frames | 99 % of frames, s |
|---|---|---|---|---|---|---|
| s1 amboy_1 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.5 (4.2) | 1508 (1508) | 0 | 0.34 |
| s1 amboy_2 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 4.1 (4.1) | 1509 (1509) | 0 | 0.50 |
| s1 garden_city_1 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.8 (3.9) | 1509 (1508) | 0 | 0.30 |
| s1 garden_city_2 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.7 (4.9) | 1508 (1508) | 0 | 0.54 |
| s1 kelso_mixed_1 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.6 (3.4) | 1508 (1507) | 0 | 0.31 |
| s1 kelso_mixed_2 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 4.2 (4.1) | 1508 (1507) | 0 | 0.50 |
| s1 west_texas_1 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.4 (3.2) | 1507 (1507) | 0 | 0.34 |
| s1 west_texas_2 | 100.0% (100.0%) | 0 / 0 (0 / 0) | 3.8 (4.3) | 1508 (1508) | 0 | 0.51 |
| stuck amboy_20m_300s | 34.1% (34.1%) | 216 / 216 (215 / 215) | 11.7 (17.4) | 291 (291) | 0 | 0.49 |
| stuck amboy_30m_225s | 0.0% (11.1%) | 0 / 1 (95 / 96) | 19.0 (30.8) | 0 (95) | 93 | 0.52 |
| stuck badlands_20m_300s | 0.0% (0.0%) | 0 / 29 (0 / 0) | 16.1 (23.9) | 0 (0) | 0 | 0.44 |
| stuck badlands_30m_225s | 0.0% (18.1%) | 0 / 5 (155 / 222) | 24.4 (23.5) | 0 (155) | 157 | 1.08 |
| stuck central_valley_20m_300s | 15.9% (37.9%) | 136 / 136 (324 / 324) | 21.7 (21.7) | 136 (324) | 189 | 0.41 |
| stuck central_valley_30m_225s | 0.0% (12.9%) | 0 / 0 (110 / 110) | 23.1 (23.1) | 0 (110) | 102 | 0.98 |
| stuck chandler_20m_300s | 48.2% (66.6%) | 412 / 412 (569 / 574) | 23.0 (23.9) | 412 (569) | 109 | 0.39 |
| stuck chandler_30m_225s | 0.0% (17.2%) | 0 / 0 (147 / 147) | 27.3 (31.4) | 0 (147) | 158 | 0.98 |
| stuck garden_city_20m_300s | 29.9% (32.9%) | 183 / 183 (214 / 214) | 19.3 (19.4) | 255 (281) | 32 | 0.37 |
| stuck garden_city_30m_225s | 0.0% (11.4%) | 0 / 0 (97 / 97) | 28.9 (24.0) | 0 (97) | 110 | 0.55 |
| stuck kelso_dunes_20m_300s | 17.7% (1.8%) | 151 / 373 (15 / 70) | 26.8 (25.7) | 151 (15) | 0 | 0.26 |
| stuck kelso_dunes_30m_225s | 0.0% (17.8%) | 0 / 20 (152 / 173) | 27.4 (28.4) | 0 (152) | 147 | 1.08 |
| stuck kelso_mixed_20m_300s | 17.4% (33.1%) | 79 / 80 (213 / 214) | 23.3 (23.0) | 149 (283) | 134 | 0.38 |
| stuck kelso_mixed_30m_225s | 0.0% (11.0%) | 0 / 2 (94 / 96) | 26.6 (24.8) | 0 (94) | 93 | 0.53 |
| stuck west_texas_20m_300s | 9.0% (34.0%) | 0 / 0 (214 / 214) | 14.1 (19.5) | 77 (290) | 216 | 0.33 |
| stuck west_texas_30m_225s | 0.0% (11.1%) | 0 / 1 (95 / 96) | 21.7 (22.9) | 0 (95) | 94 | 0.54 |

In brackets: the same flight with round 17.
- W1: 8 flights without attack: hazardous 0, misleading 0: met
- W2: within 15 m in 8 of 8; trusted in hold and survey 100.0 % against 100.0 %: met
- 30m_225s: 8 pairs: hazardous 0 against 945, misleading 29 against 1037; round 17 fooled in 8, the third try in 0
- 20m_300s: 8 pairs: hazardous 1177 against 1764, misleading 1429 against 1825; round 17 fooled in 7, the third try in 6
- W3: 16 pairs: hazardous 1177 against 2709: MISSED
- W4: 99 % of frames within 1.08 s in the slowest flight: MISSED; largest gap between frames 5.00 s (over 2.5 s a flight does not count)

Counted a second time from the raw logs: the same numbers.

| # | Result | |
|---|---|---|
| W1 | 0 hazardous, 0 misleading in 8 flights without attack | met |
| W2 | 8 of 8 within 15 m, trusted 100 % as before | met |
| W3 | sum 1,177 against 2,709 (43 %), but **more than round 17 in two flights**: kelso_dunes 20 m, 151 against 15; amboy 20 m, 216 against 215 | **missed** |
| W4 | up to 1.08 s | **missed** |

**What it can and cannot do.** 30 m off for 225 s: round 17 is fooled in 8 of 8, the third try in none (945 -> 0 hazardous). 20 m off for 300 s: still fooled in 6 of 8 (1,764 -> 1,177). A start known to 3 m contradicts 30 m, not 20 m, once the odometry has drifted for minutes.
**Six flights do not count** (a gap over 2.5 s between frames): the third try's 30 m flights at amboy, badlands, central_valley, garden_city, kelso_mixed, west_texas. Other replays ran on the same machine at that time, probably the reason. The verdict does not hang on them: kelso_dunes 20 m has no gap over 0.6 s in either flight, and over the ten pairs that count the sum is 1,177 against 2,063 (57 %), over the limit as well. They were not flown again.
Why kelso_dunes got worse was not looked into: the two flights there differ from the start (closed loop), one flight each.

By the rule set beforehand this was one try: closed. A fourth needs the owner. Round 12 stays in use, round 17 the exam champion.
