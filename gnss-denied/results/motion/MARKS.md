# Motion sensing from camera, gyro and accelerometer: plan and marks

Written 2026-12-26 16:36 UTC, before any code. The marks may be made stricter until the judged run, not looser. Ordered by the owner (message with their Allow, 2026-12-26 16:34 UTC): real motion sensing, joined with the map matching, so that the drone keeps to its uploaded route on two or three systems; the aim is more trusted time.

## What we know before we start

36 practice flights with today's odometry from pictures, two a second (`sim/s0/pic_odo.py`, `results/india_live/practice.md`):

| | day | summer | dusk | winter fog | monsoon | hard |
|---|---|---|---|---|---|---|
| trusted | 18.0 % | 21.1 % | 8.1 % | 10.5 % | 5.5 % | 4.1 % |
| motion sensing lost | 0.0 % | 0.0 % | 0.0 % | 12.5 % | 9.3 % | 8.2 % |

By day, in summer and at dusk it was never lost, and trust was low all the same. So better motion sensing can help there only by being more exact. **Step 0 measures the most it can bring, before anything large is built.**

Gyro and accelerometer alone (computed, start speed 0.2 m/s off): with 0.5 degrees of tilt error 5 m off after 9 s, 15 m after 17 s; with 0.2 degrees 12 s and 24 s. They bridge gaps. They are not a system that keeps a route.

## Which sources are independent

| Source | Needs | Fails together with |
|---|---|---|
| map matching | camera, light, view of the ground, map, height, tilt, heading | camera motion: same camera, light, fog, height and tilt |
| camera motion | camera, light, view of the ground, height, tilt | map matching. Not the map: a wrong map does not mislead it |
| gyro and accelerometer | nothing outside the drone | with nobody, but 9 to 24 s only; its tilt goes into both others |
| barometer, compass | air pressure, magnetic field | feed all of the above |
| downward radar for speed (later, simulated first) | a radar | independent of light and fog; the only true third source for longer than seconds. Its own test, not part of this one |

## Steps

0. **Upper limit.** The practice flights replayed with the true motion in place of the odometry. If trusted time rises by less than 3 points over all of them, motion sensing is not what holds trust back; the owner is told so before the large set is flown.
1. Gyro and accelerometer in the simulator, from the exact path of `realism.WeatherLoop`: bias, wander, noise and vibration from a data sheet that has been read, with its name and link here.
2. `pic_odo.py` extended: more pictures a second (20 wanted; the rate is chosen after measuring what a picture costs), gyro for the turning between pictures, speed from the picture joined with the accelerometer in an error-state filter. No constraints between several past camera poses (patent US9766074; `research/from-scratch-stack-plan.md`). Nothing true goes in.
3. It says itself when it is lost, through the input that exists (`odo_lost`). During a gap it goes on with gyro and accelerometer and says how wrong it may be.
4. Practice on VER-1, VER-2 and VER-4 only.
5. Judged run on VER-5 to VER-8, draws not used before, after 15:00 UTC on 2026-12-28. The same routes, weather and seeds with today's version and with the new one: clear air, fog, monsoon, dusk.
6. The autopilot in the loop on the four Indian places of `results/vio_loss/FLIGHT_MARKS.md`.

## Marks

"Today's" is `pic_odo.py` at two pictures a second, same navigator, same flights.

| # | What | Mark |
|---|---|---|
| M1 | no attack, all four conditions: hazardous; misleading | 0; 0 |
| M2 | trusted time | at least 3 points more over all flights, in no condition more than 1 point less |
| M3 | error of the way over 10 s, clear air, 95 % | at most half of today's |
| M4 | wrong without saying so: over 1.5 m off within 0.5 s and not reported as lost | at most 0.1 % of the time, and not more than today's |
| M5 | the seven attacks of the exam on the same flights: dangerous outputs | not more than today's |
| M6 | one source off, in turn: map matching for 60 s, camera motion for 15 s, the whole camera for 15 s, gyro and accelerometer for the rest of the flight | 0 hazardous, 0 misleading in each |
| M7 | with the autopilot, no source off: distance from the planned route, 95 % and largest, every flight | 95 % not more than 1 m above today's; no flight ends early |
| M8 | time on one core beside the matcher | keeps up with its picture rate |
| M9 | what the odometry says of itself holds: its real heading error and its real scale error over a piece of 60 s | within 2 of its own sigma in at least 95 % of the pieces, in every condition, each of the two |

M1, M4, M5, M6 and M9 are safety marks: one missed, and it stays out. At most two tries. Reported beside the marks: distance from the route with each source off, the same for today's version, and trusted time per condition.

**It is adopted only if all marks are met.** The version in use stays as it is until then.

**Added 2026-12-28 15:42 UTC, before any judged run:** M9 (stricter, asked for by the main session). The seven attacks, M7 and M8 are unchanged.
