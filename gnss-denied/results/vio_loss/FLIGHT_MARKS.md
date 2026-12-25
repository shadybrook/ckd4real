# The odometry fails in flight, with the whole chain in PX4: pass marks

Written 2026-12-25, 06:16 UTC. Seen before: one trial (VER-5, 5 s, seed 1; deleted, it is flown again with the others): nothing trusted during the loss, PX4 out of OFFBOARD after 3 s, back after 7 s, trusted again after 61 s, at most 9 m from its path. The marks were set after it.

**Flights** (`px4/loss_flights.py`): PX4 v1.18 (SIH) and the filter in use with its input `odo_lost`, over four windows of Indian development photos (Veraval, camera and map from different dates), two seeds each, wind 0 to 5 m/s by seed. GNSS off, 20 s of hover, survey at 4 m/s. 20 s into the survey the odometry fails. PX4 then hears no velocity (`EKF2_NOAID_TOUT` 2 s, `EKF2_EV_QMIN` 1). 2 s after it is back our side asks for OFFBOARD again. At most three flights at a time, nothing else on the machine.

| Case | Odometry gone for | Filter told | Flights |
|---|---|---|---|
| 1.5 | 1.5 s | yes | 8 |
| 5 | 5 s | yes | 8 |
| 15 | 15 s | yes | 8 |
| 15u | 15 s | no (as before 2026-12-25) | 8 |

| # | Mark | Limit |
|---|---|---|
| F1 | Told: hazardous outputs; misleading outputs | 0; 0 |
| F2 | Told: outputs trusted while the odometry is gone | 0 |
| F3 | 1.5 s: PX4 stays in OFFBOARD | 8 of 8 |
| F4 | 5 and 15 s: PX4 leaves OFFBOARD by itself within 4 s, and is back in it within 5 s after the odometry | 16 of 16 |
| F5 | Told: trusted again before the flight ends, of the flights trusted when the loss began | at least 80 % |
| F6 | Told: flights stopped because they were over 100 m from their path | 0 |
| F7 | Control 15u: something trusted while the odometry is gone | at least half of the flights that were trusted when it began; otherwise the test does not show what the input is good for |

Told beside them: farthest distance from the path, time until trusted again.
**Not shown by it:** a real autopilot, a real tracker and how soon it notices; losses in the hover.

**Found while preparing it (2026-12-25, 06:16 UTC):** `px4/geo.py` only knew the map zones of the USA. Until now no flight in PX4 over Indian photos was possible; there is none in our results, so nothing has to be taken back. It now takes both families of zones and refuses the southern hemisphere.

## First try judged, 19:40 UTC, 2026-12-25: safe, but **F3, F4, F5 and F6 missed**

32 flights, 19:01 to 19:38 UTC, nothing changed.

| # | Result | |
|---|---|---|
| F1 | told, 24 flights: 0 hazardous, 0 misleading | met |
| F2 | told: 0 trusted while the odometry is gone | met |
| F3 | 1.5 s: PX4 stays in OFFBOARD in 6 of 8 | **MISSED** |
| F4 | leaves within 4 s in 16 of 16 (2.0 to 3.4 s); back: 5 s 8 of 8 (within 2.5 s after the odometry), **15 s 0 of 8** | **MISSED** |
| F5 | trusted again: 11 of the 17 that were trusted when it began (65 %); 1.5 and 5 s all, 15 s none | **MISSED** |
| F6 | stopped over 100 m from the commanded point: all 8 of 15 s | **MISSED** |
| F7 | control, not told: trusted while gone in 7 of the 7 that were trusted; 55 hazardous and 460 misleading outputs | met |

**What happened in the 15 s flights, and it matters for a real drone.** The drone did not run away: it slowed down in the wind and ended 29 to 51 m from where the odometry failed. But PX4 never came back to OFFBOARD, though the odometry was back and we asked once a second for 50 s. **It went on landing blind, down to 24 to 107 m, until the test stopped it.** The commanded point meanwhile flew on along its path, so the distance grew past 100 m.
- Cause, read in PX4's source (`estimatorCheck.cpp`, `offboardCheck.cpp`): OFFBOARD with positions is refused while PX4 reckons its own position to be worse than `COM_POS_FS_EPH` (5 m). After 5 s without velocity it is still better than that, after 15 s not. It gets better only with a fix from us, and we send none until we trust our position again. Each waits for the other.
- F3: the two flights that left had no trusted position before the loss. PX4 then lives on the odometry alone, and its 2 s run out in a 1.5 s gap plus the time to take the odometry in again. With position fixes coming in it stayed.

## Second and last try: what is changed, and marks

1. `COM_POS_FS_EPH=-1`: PX4 no longer judges how good its position is. Our protection level does that. The end of OFFBOARD when the velocity is gone does not hang on this setting but on `EKF2_NOAID_TOUT`.
2. `EKF2_NOAID_TOUT` 2.5 s instead of 2 s.
3. Our side: while PX4 is out of OFFBOARD the commanded point stands still. Afterwards it moves from where PX4 believes to be to that point at 4 m/s, and the path goes on from there.

4. **Added 19:54 UTC, before the judged run, after the debugging flights showed a fault none of the marks sees.** With 1 to 3 the drone came back, but PX4's own position stayed 30 to 36 m wrong to the end of the flight, although ours was right again within 3 m. The whole path was flown that much beside its place. Cause: `EKF2_AGP0_MODE=1` forbids PX4 to jump to a fix while it hears a velocity, and a fix 30 m away is outside its 3-sigma gate, so every correct fix was thrown away. The lock is meant (it saved a drone from a stuck wrong match) and stays. New: once after a reported loss, and only when our position has been trusted for 10 s without a break and is 10 m or more from PX4's, our side sets PX4's position with its own command for this (43003, external position estimate). The path is then taken up at 4 m/s from there.

Debugged on seed 1 only (6 flights, seen: three cases with 1 to 3, three 15 s flights with 1 to 4). **Judged on new seeds 3 and 4**, all four places, all four cases, 32 flights, marks F1 to F7 unchanged, once. One more:

| # | Mark | Limit |
|---|---|---|
| F8 | 15 s, told: height lost; height at the end against the commanded one | at most 40 m; within 5 m |
| F9 | 15 s, told, flights trusted again at least 30 s before the end: PX4's own position from 15 s after the first 10 s of unbroken trust to the end, against the truth | at most 10 m, all |
