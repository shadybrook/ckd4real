# The obstacle layer with PX4 flying the drone: pass marks

Written 2026-12-25, 03:44 UTC, before any world was flown with PX4. Simulation only (PX4 v1.18, its own simulator SIH, `px4_fly.py`). Follows the marks in `PASS_MARKS.md`, where the drone was a simple model of our own.

**What is new against that:** PX4's own controllers, estimator and tilting drone. GNSS is off after take-off, PX4 gets a VIO velocity (25 Hz, 0.1 m/s noise, constant error 0.1 m/s 1 sigma per axis) and no position. The layer (`layer.py`, unchanged since the judged run) sees PX4's estimates only. Camera, noise, worlds and delay as before. PX4 is frozen while the picture is drawn and the layer computes, so this machine's speed plays no part; the time a real computer needs is in the 0.12 s delay.

**Measured first, vehicle data, no world flown:** the layer reckons with a stopping distance. With PX4's standard velocity gains the drone goes further than that at 2 to 6 m/s (2.3 m instead of 1.0 m at 2 m/s). With `MPC_XY_VEL_P_ACC=4`, `MPC_XY_VEL_I_ACC=1.5` it stops sooner than reckoned at 4 to 8 m/s in five of five winds, and at 2 m/s up to the slow drift from the velocity error. That setting is used. **So the layer demands something of the drone: a new airframe has to show this stopping distance before the layer may be switched on.**

| # | Measure | Mark |
|---|---|---|
| X1 | 300 new worlds, 30,000 to 30,299 | 0 collisions (then under 1 % at 95 %) |
| X2 | The same | at least 90 % reach the far side in three times the straight time plus 10 s |
| X3 | 100 new worlds, 30,300 to 30,399, no depth picture for 2 s | 0 collisions (under 3 %) |
| X4 | Control: 30,000 to 30,099 without the layer | at least half collide |
| X5 | All flights | PX4 never leaves OFFBOARD by itself |

**Rules:** debugged and, if needed, tuned on worlds 0 to 199 only, which are tuning worlds already; what is changed gets written here. Judged once; a second try gets new worlds; at most two. Every flight counts, except where the drone did not hover at the start; those are named. Up to three PX4 at a time, nothing else on the machine.
**Left out on purpose: lost odometry.** In `PASS_MARKS.md` the drone then held its place because the autopilot went on flying velocities. The real PX4 lands blind about 2.5 s after the velocity is gone (`../results/vio_loss`), and the layer cannot steer that. Mark V4 does not carry over to PX4. A way out would be to give PX4 the velocity that the layer measures from its depth pictures; that is a step of its own.

## Debugged and tuned on worlds 0 to 99, 2026-12-25, 04:31 UTC, before the judged run

Three things had to change. The marks did not.

| Version | Worlds | Collisions | Closest distance beyond the drone's radius, least |
|---|---|---|---|
| first form, PX4's simulator as delivered | 0 to 11 | **5 of 12** | -0.11 m |
| lean limited to 25 deg, picture and attitude paired by time | 0 to 11 | **6 of 12** | -0.25 m |
| and the layer told the acceleration and how the drone speeds up | 0 to 11 | **6 of 12** | -0.09 m |
| and air drag of 0.2 to 0.5 per second, lean up to 30 deg | 0 to 99 | **0 of 100** | 0.29 m |
| the same drone, layer as judged on Dec 25 (no vehicle data) | 0 to 59 | **0 of 60** | 0.00 m |

1. **The air.** PX4's simulator comes with a drag of 1.0 per second: 5 m/s of wind push with 5 m/s2, more than a drone leaning 25 deg can hold against. It was told to go left, leaned left as far as it may, and stayed where the wind kept it. No layer can steer that. Now each flight draws a drag of 0.2 to 0.5 per second, the range already assumed in `../results/airspeed`, not measured on a drone of ours. **So the layer has a wind limit: the drone needs more pull to the side than the wind takes. This has to be a check before take-off.**
2. **The lean.** `MPC_TILTMAX_AIR=30`. PX4 leans to 45 deg by default, and a camera fixed to the drone with 30 deg of view up and down then looks into the ground or the sky.
3. **The prediction.** PX4 goes on speeding up for about 0.3 s after a command is taken back, and it speeds up harder (up to 6.6 m/s2) than the layer reckoned (3.2). The simple drone of the first test did not show that. The layer now takes the present acceleration and separate figures for speeding up and braking as **vehicle data** (`Avoid(lag=0.3, rise=6.6, rise_gain=4.0)`). Without them it calculates bit for bit as in the judged version (checked on 4 flights).

What item 3 is worth: on the same 60 worlds the least distance goes from 0.00 to 0.31 m, the median from 0.84 to 0.94 m, at the same speed. The judged version had one pass at 0.002 m; that it hit nothing was luck.
Stopping, measured again with this drone in three winds: always shorter than the layer expects after 1 and 2 s, except slow drift at 2 m/s.

**The judged run, fixed before it starts:** this version. X1, X2: 30,000 to 30,299. X3: 30,300 to 30,399. X4: 30,000 to 30,099 without the layer. Three PX4 at a time, nothing else of mine on the machine.

## The judged run, first try: X1 and X2, 18:48 UTC, 2026-12-25

300 new worlds (100 wood, 100 posts, 100 buildings), flown once, 18:23 to 18:48 UTC, nothing changed. Every flight hovered at the start and counts.

| # | Result | |
|---|---|---|
| X1 | **0 collisions in 300** (at 95 % under 1 %) | met |
| X2 | 299 of 300 reached the far side in time (99.7 %) | met |
| X5, so far | PX4 stayed in OFFBOARD in all 300 | met so far |

- Closest distance beyond the drone's radius: least 0.10 m, median 0.97 m. On the 100 tuning worlds the least was 0.29 m, so new worlds are harder on it than those.
- Time: 1.16 times the planned time in the median.
- The one that did not arrive (30,219, wood, 7.3 m/s): stood still 46 m along with 0.45 m of room and hit nothing.
- The layer needs 10 ms per picture in the median, 26 ms in 99 %, 48 ms at most on this machine; 120 ms are reckoned.
- Still true: ideal shapes, still things only, no wires (17 of 100 hit when unseen), no sun, dust or rain.

## The judged run, X3 to X5, 19:31 UTC, 2026-12-25: every mark met at the first try

| # | Result | |
|---|---|---|
| X3 | no depth picture for 2 s, 100 new worlds: **0 collisions** (at 95 % under 3 %), 100 of 100 arrived; least room 0.08 m, median 0.84 m | met |
| X4 | control without the layer, the first 100 worlds of X1: **81 of 100 collide** (buildings 32, wood 28, posts 21); with the layer 0 of the same 100 | met |
| X5 | PX4 stayed in OFFBOARD in all 500 flights | met |

Raw results: `../results/avoid_px4/` (every fifth point of each track). Not covered: wires, moving things, sun, dust, rain, lost odometry (F marks in `../results/vio_loss/FLIGHT_MARKS.md`), a real camera, a real drone. Before the layer may be switched on for a drone, that drone has to show the stopping distance and the wind limit written above.
