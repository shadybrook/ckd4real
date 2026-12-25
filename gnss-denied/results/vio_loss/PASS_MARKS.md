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

## Result, 2026-12-25, 02:23 UTC: L1 to L4 met, but the 1 s setting is not good enough yet

19 flights, one after the other, nothing else on the machine, all in `flights.jsonl`.

| # | Mark | Result |
|---|---|---|
| L1 | invalid within 2 s, 10 flights | **10 of 10**, after 0.54 to 0.94 s |
| L2 | leaves position holding within 3 s | **10 of 10**, after 1.44 to 1.61 s; it changes to AUTO.LAND by itself |
| L3 | control: goes on holding when not told | 3 of 3; pulled 44 to 44 m away in 30 s without any warning |
| L4 | short gaps set nothing off | 3 of 3 |

**With PX4's default of 5 s:** invalid after 4.83 to 4.92 s, out of the mode after 5.64 to 5.74 s.
**What the drone does then:** it comes down blind and drifts with the wind: 68 to 138 m in 30 s at 2 to 5 m/s of wind, while sinking 18 to 20 m. Correct as an emergency reaction, not good as a behaviour. It needs a second source of motion (`results/airspeed/`).

**Hole in L4, found because one flight reacted after 0.54 s although 1 s was set.** While PX4 is aided it writes "last aided" one second into the past (`ekf_helper.cpp`, `updateHorizontalDeadReckoningstatus`), and it stops counting the VIO velocity as a source 0.4 s after the last sample (`ev_control.cpp`). So the real time is the setting minus 1 s, plus the time until both sources are dropped. At 1 s a gap of a little over 0.4 s is enough, **if no fix has come in just before**. In the gap flights the fixes went on and hid this. Without fixes for a while is our normal case.

## Follow-up: which setting. Marks written 02:23 UTC, before its first flight

From the source, 2 s should give 1.4 to 1.9 s. New case `alone`: our fixes stop, the VIO velocity stays good but 0.8 s are missing every 5 s, for a minute.

| # | Measure | Mark |
|---|---|---|
| L5 | `alone`, `EKF2_NOAID_TOUT` 2 s, seeds 11 to 13 | nothing is set off in 3 of 3 |
| L6 | `silent`, 2 s, seeds 11 to 15 | invalid within 2 s, out of the position-holding mode within 3 s, 5 of 5 |
| L7 | control: `alone` with 1 s, seeds 11 to 13 | set off in at least 2 of 3; otherwise the explanation above is wrong |

One try. If L5 and L6 are met, 2 s becomes the setting we ask for; a VIO that misses more than 0.8 s at a time still sets it off.

### Result of the follow-up, 02:40 UTC: L5, L6 and L7 met. The setting is 2 s

| # | Result (`flights2.jsonl`, 11 flights) | |
|---|---|---|
| L5 | 2 s, gaps of 0.8 s without fixes: nothing set off in 3 of 3; at most 2.0 m from its place after a minute | met |
| L6 | 2 s, silent: invalid after 1.81 to 1.95 s, out of position holding after 2.41 to 2.62 s, 5 of 5. The margin on the first is small (1.95 of 2 s) | met |
| L7 | control, 1 s: set off in 3 of 3, at every gap: 12 landings begun in a minute, 64 to 96 m carried off | met |

**Required set-up from now on:** `EKF2_NOAID_TOUT` = 2000000, `EKF2_EV_QMIN` = 1, and our software marks the velocity with quality 0 or stops it when it is not sure of it. A VIO that misses clearly more than 0.8 s at a time makes PX4 land; seen from the source, the limit is about 1.4 s.
**Still open:** the drone does not hold its place while landing blind.
