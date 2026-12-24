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
