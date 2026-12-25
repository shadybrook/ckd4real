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
