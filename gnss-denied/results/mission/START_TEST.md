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
