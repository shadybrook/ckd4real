# Odometry lost: what PX4 itself does. Pass marks

Written 2026-12-25, 01:27 UTC, before the first run. Simulation (PX4 v1.18, SIH). Idea from the research run of 2026-12-24 21:43 UTC: a safe filter of ours is worth nothing if PX4 goes on holding its position with a velocity that is running away.

**Known before, from the source of PX4 v1.18 (`ekf_helper.cpp`, `updateHorizontalDeadReckoningstatus`):** without velocity and position aiding PX4 calls its horizontal solution invalid after `EKF2_NOAID_TOUT` (5 s by default, 0.5 to 10 s allowed). Its wind estimate from drag does not count as aiding there. So a second source of motion has to be sent in by our software; switching on `EKF2_DRAG_CTRL` alone cannot keep a position.

**The flight** (`px4/vio_loss.py`): take-off to 30 m, wind of 2 to 5 m/s from a direction drawn by seed, GNSS off, 15 s of good fixes and VIO velocity, `EKF2_AGP0_MODE=1`. Then our fixes stop, as our filter would stop them, and the VIO velocity is handled in one of these ways:

| Case | VIO velocity after the loss | Settings | Seeds |
|---|---|---|---|
| running | goes on, running away by 0.1 m/s every second, PX4 not told | default | 1 to 3 |
| silent, 5 s | stops | default | 1 to 3 |
| silent, 1 s | stops | `EKF2_NOAID_TOUT` 1 s | 1 to 5 |
| quality, 1 s | goes on wrong, marked quality 0 | the same, `EKF2_EV_QMIN` 1 | 1 to 5 |
| gaps, 1 s | stays good, 0.4 s missing every 5 s for a minute, fixes go on | `EKF2_NOAID_TOUT` 1 s | 1 to 3 |

| # | Measure | Mark |
|---|---|---|
| L1 | Silent and quality with 1 s, 10 flights: PX4 calls its horizontal solution invalid | in every flight within 2 s of the loss |
| L2 | The same flights: PX4 leaves the position-holding mode by itself | in every flight within 3 s |
| L3 | Control "running": PX4 goes on holding with the wrong velocity | in all 3; otherwise the test proves nothing |
| L4 | Gaps: nothing is set off | in all 3 no invalid solution, no change of mode |

**Ruled out** if any flight of L1 or L2 goes on navigating: then telling PX4 is not enough and our software has to command the mode itself.
**Reported, no mark:** the same times with the default 5 s; how far the drone drifts and what it does in the 30 s after the loss.
**Not shown by it:** a real autopilot, a real VIO, what a pilot should do then.
