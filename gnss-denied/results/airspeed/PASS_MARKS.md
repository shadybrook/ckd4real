# A second source of motion when the odometry is lost: the drone's own drag. Pass marks

Written 2026-12-25, 01:57 UTC, after the code, before its first run. Simulation of sensors only, no PX4, no map. Order of the owner, point (a): "then second motion source", with the limits set then: pass at 1 m/s per axis (1 sigma), drop it at 2 m/s.

**Idea.** Across its thrust, a quadrotor's accelerometer feels only the air: a = -c (velocity - wind) + offset. While the odometry works, c, the wind and the offset are learnt from the last two minutes. When it is lost, velocity = air speed + the wind last known, smoothed by acceleration and attitude.
**Why in our software:** PX4 v1.18 does not count its own drag estimate as aiding (results/vio_loss). So this velocity would have to be computed by us and sent in.
**What it is for:** not to navigate, but to stop the drone from drifting off with the wind, and to keep the search for a new match narrow.

**Assumed** (no flight log behind them): speed 4 to 10 m/s, legs of 15 to 60 s with turns, 100 m above ground; drag 0.2 to 0.5 per second plus a part growing with speed that the filter does not know of; steady wind of 3, 6, 9 or 12 m/s that changes slowly (15 % of its strength per axis, over 300 s); gusts by MIL-F-8785C; accelerometer offset 0.05 m/s2, thrust 0.5 deg off its axis, tilt known to 0.7 deg; odometry before the loss with 1.5 % scale and 1.5 deg heading error. The odometry fails after 180 s and stays away for 120 s.

| # | Measure, on flights not used for tuning | Mark |
|---|---|---|
| D1 | Error of the velocity per axis 60 s after the loss, 68 % of all, for each wind of 3, 6 and 9 m/s | at most 1.0 m/s. **Dropped if any is 2.0 m/s or more** |
| D2 | Honest: error within three times what the filter claims, 5 to 120 s after the loss, each of the four winds | at least 99 % |
| D3 | Needed: the same filter without the drag reading, 30 s after the loss, winds 3 to 9 | the drag reading at least halves its 68 % error |

**Reported, no mark:** wind of 12 m/s; everything again with twice the change of wind and twice the tilt error ("hard").
**Seeds:** tuned on flights 0 to 199 of each wind; judged once on flights 10,000 to 10,999 of each wind. At most two tries.
**Not shown by it:** a real drone. Its drag depends on the frame, the payload and climbing; a flight log with the odometry switched off afterwards would be the next proof.

## Tuning on flights 0 to 199 of each wind, frozen 02:43 UTC

Three versions, every one tried is listed. Error 60 s after the loss, 68 %, in m/s:

| Version | 3 m/s | 6 m/s | 9 m/s | 12 m/s | Within three times the claim |
|---|---|---|---|---|---|
| 1, linear drag | 0.77 | 1.29 | 1.79 | 2.34 | 97.9 to 98.5 % |
| 2, drag with its growing part learnt too | 0.66 | 1.24 | 1.59 | 2.12 | 97.9 to 98.5 % |
| 3, as 2, claimed error times 1.3 (1.0, 1.2, 1.3 and 1.4 looked at) | same | same | same | same | 99.7 to 99.8 % |

**The limit is the wind, not the filter.** Even if everything were known exactly at the moment of the loss, the wind has changed by 0.50 / 0.98 / 1.45 / 1.95 m/s after 60 s (68 %, gusts included).
**Expected before the judged run:** D1 missed at 6 and 9 m/s, D3 missed at 9 m/s, nothing at the 2.0 limit for dropping it. No second try is planned, since a better filter cannot get below the wind.
**Added, no mark:** how far the drone is carried off while holding its place with this velocity.

## Judged once, 2026-12-25, 02:47 UTC: D1 and D3 missed, D2 met. Not passed, not dropped

4,000 flights not used before, 1,000 per wind (`judged.json`; harder assumptions `judged_hard.json`).

| Wind | 3 m/s | 6 m/s | 9 m/s | 12 m/s |
|---|---|---|---|---|
| Velocity error 60 s after the loss, 68 %, m/s | 0.64 | 1.27 | 1.75 | 2.27 |
| the same, 95 % | 1.31 | 2.57 | 3.51 | 4.90 |
| Within three times the claim | 99.6 % | 99.6 % | 99.7 % | 99.8 % |
| 30 s after the loss: with drag / without | 0.56 / 1.98 | 0.94 / 1.87 | 1.30 / 1.91 | 1.52 / 1.86 |
| Carried off in 30 s while holding its place, median / 95 %, m | 12 / 25 | 18 / 41 | 23 / 49 | 25 / 54 |
| Hard assumptions: error after 60 s, 68 % | 0.84 | 1.79 | 2.64 | 3.47 |
| Hard assumptions: within three times the claim | 98.2 % | 97.5 % | 97.7 % | 97.2 % |

- **D1 missed:** at most 1.0 m/s was asked at 3, 6 and 9 m/s of wind; met at 3 only. Nowhere at 2.0 or more up to 9 m/s, so by the rule set beforehand it is not dropped either. At 12 m/s it is over 2.0.
- **D2 met** under the normal assumptions, not under the hard ones.
- **D3 missed:** the drag reading halves the error at 3 m/s, just not at 6 (0.502 of it is left) and not at 9 (0.68).
- **Consequence:** the third step of the order, checking the odometry against this source, was tied to a pass and is not started. As a source for navigation it is not good enough.
- **What it may still be good for:** landing. PX4 landing blind was carried off by 68 to 138 m in 30 s at 2 to 5 m/s of wind (`results/vio_loss/`). Not comparable one to one (another simulator, no landing here), so that would need its own flights in PX4 with marks first.
