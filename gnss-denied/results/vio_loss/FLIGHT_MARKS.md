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
