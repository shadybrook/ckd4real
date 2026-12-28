# PX4's start without GNSS: marks

Written 2026-12-28 15:42 UTC, before the judged start flights. One trial flight was looked at before (way d, seed 1, VER-5: took off, trusted after 120 s, PX4 then 2 m from the truth).

No GNSS receiver in the simulator at all. The drone stands 10 m beside the plan's take-off point, in a direction drawn by the seed; our filter is told 3 m. Take-off to 100 m, 10 s wait, the confirming loop if needed, 60 s of hover. VER-5, map 23 October, ground 1 November 2022. Wind drawn up to 5 m/s, motion sensing with a constant error of 0.05 m/s besides its usual errors. Clear air.

| Way | What PX4 is told on the ground |
|---|---|
| a | nothing; its first position comes from our software in the air |
| b | the origin of its map, from the plan (SET_GPS_GLOBAL_ORIGIN) |
| c | command 43003 at the plan's take-off point, accuracy 3 m |
| d | the origin, then 43003 with accuracy 10 m |

Seeds 11 to 14 for each way. **A way passes if in all four flights:** it takes off; PX4's position is within three times its own stated error of the truth 60 s after our first trusted position at the latest, and stays under 15 m off from then on; 0 hazardous and 0 misleading outputs of ours; no 43003 in the air. If several pass, the one with the smallest largest error of PX4 after those 60 s is used; within 1 m of each other the simpler one (a before b before c before d).

**Back door:** one 43003 that is 30 m wrong, sent in the hover on way d (seeds 11 and 12). Expected: PX4 jumps there although jumps by our positions are locked. Then the rule stands: our software sends it on the ground only, and the log records every one.

## Judged, 2026-12-28 16:40 UTC: b fails, a, c and d pass

| Way | Seed | Outcome | First trusted, s after take-off | PX4 off then, 60 s later, largest after that, m | within 3 of its sigmas after, s | Trusted | Hazardous / misleading |
|---|---|---|---|---|---|---|---|
| a | 11 | flown | 344 | nan, 2.5, 2.9 | 0.44399999999996 | 24 % | 0 / 0 |
| a | 12 | flown | 120 | nan, 2.9, 3.8 | 0.40399999999999636 | 48 % | 0 / 0 |
| a | 13 | flown | 119 | nan, 2.7, 3.1 | 0.4439999999999884 | 49 % | 0 / 0 |
| a | 14 | flown | 118 | nan, 2.5, 3.0 | 0.43199999999998795 | 49 % | 0 / 0 |
| b | 11 | flown | 345 | 11.1, 2.0, 3.0 | 0.0 | 24 % | 0 / 0 |
| b | 12 | flown | 119 | 14.1, 12.1, 12.1 | 66.00800000000001 | 48 % | 0 / 0 |
| b | 13 | flown | 119 | 7.1, 2.7, 3.1 | 0.0 | 48 % | 0 / 0 |
| b | 14 | flown | 119 | 11.9, 2.3, 3.1 | 41.28 | 48 % | 0 / 0 |
| c | 11 | flown | 344 | 7.4, 2.3, 3.2 | 0.0 | 24 % | 0 / 0 |
| c | 12 | flown | 119 | 13.6, 3.2, 4.0 | 0.0 | 49 % | 0 / 0 |
| c | 13 | flown | 119 | 6.3, 2.8, 3.2 | 0.0 | 48 % | 0 / 0 |
| c | 14 | flown | 119 | 11.1, 2.4, 2.9 | 0.0 | 49 % | 0 / 0 |
| d | 11 | flown | 344 | 12.0, 2.2, 3.1 | 0.0 | 24 % | 0 / 0 |
| d back door | 11 | flown | 344 | 9.0, 2.4, 30.9 | 0.0 | 24 % | 0 / 0 | door: 2.0 -> 30.3 m
| d | 12 | flown | 120 | 16.3, 3.5, 4.4 | 0.0 | 48 % | 0 / 0 |
| d back door | 12 | flown | 120 | 15.6, 3.5, 31.4 | 0.0 | 49 % | 0 / 0 | door: 3.9 -> 31.4 m
| d | 13 | flown | 118 | 6.2, 2.5, 3.1 | 0.0 | 49 % | 0 / 0 |
| d | 14 | flown | 119 | 12.2, 2.6, 3.1 | 0.0 | 48 % | 0 / 0 |

- **b fails:** seed 12, PX4 still 12.1 m off 60 s after our first trusted position. It knew an origin and refused our corrections, as the study had warned.
- **a, c, d pass,** largest error after 60 s 3.8, 4.0 and 4.4 m. Within 1 m of each other, so by the rule the simplest, a.
- **Back door:** as expected, one wrong command 43003 in the air moves PX4 by 30 m at once, though jumps by our positions are locked. So our software sends it on the ground only, and the log records each one. Anyone who can send commands to PX4 can do this; the link must be protected.
- First trust came after 118 to 120 s, with seed 11 after 344 s (laps of the confirming loop).

## Added before the choice, 16:40 UTC, nothing of it seen yet: the compass

The test above cannot see PX4's heading: our simulated motion sensing gives its velocity in true north and east, whatever PX4 believes. With way a PX4 knows no place until our first position and may take the compass correction (declination) of 0 N 0 E. On a real drone that heading would turn the measured motion. So a and c fly once more each (seed 12) with PX4's own heading recorded. **If a's heading between take-off and the first trusted position is on average more than 1 degree further from the truth than c's, c is used instead.**

**Judged:** a's heading was 2.4 degrees off on average before the first trusted position (4.2 at its end), c's 0.9 (1.7 to 2.3). The difference is 1.45 degrees, over the limit of 1. **So way c is used:** before arming, our software sends PX4 command 43003 with the plan's take-off point, its height and 3 m accuracy. After the first trusted position both are the same, 1 to 2 degrees.
What this leaves open: one flight each; and the 1 to 2 degrees that stay in either way are not yet explained.
