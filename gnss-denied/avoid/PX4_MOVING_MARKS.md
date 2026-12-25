# Things that move, with PX4 flying the drone: pass marks

Written 2026-12-25, 22:59 UTC, before any world with moving things was flown with PX4. Simulation only (PX4 v1.18, SIH, `px4_fly.py --things --layer moving`). Drone, wind, air, velocity errors, camera and delay as in `PX4_MARKS.md`; things as in `MOVING_MARKS.md`: twenty balls of 0.6 m across, 1 to 3 m/s, straight on. The layer is `moving.py` with the same vehicle data as `layer.py` had.

**What may differ from the simple drone:** PX4 leans to steer, so the camera tilts and what stands still seems to move; it goes on speeding up for 0.3 s after a command is taken back; it sinks at 1.5 m/s at most.

| # | Measure | Mark |
|---|---|---|
| Y1 | 300 new worlds with moving things, 31,000 to 31,299 | at most 9 collisions (3 %), and at most a third of the share that today's layer has in Y4 |
| Y2 | The same | at least 90 % reach the far side in three times the straight time plus 10 s |
| Y3 | 100 new worlds where nothing moves, 31,300 to 31,399, the new layer | 0 collisions, at least 98 % arrive |
| Y4 | Control: 31,000 to 31,099 with today's layer | at least 10 collisions, else the test is too easy to say anything |
| Y5 | All flights | PX4 never leaves OFFBOARD by itself |

**Rules:** debugged and tuned on worlds 0 to 199 only; what is changed gets written here; at most two judged tries, the second on new worlds. Every flight counts, except where the drone did not hover at the start; those are named. Judged flights run with nothing else of mine on the machine, three PX4 at a time.
Beside the marks: how many hits had room (`hits.py` way of reckoning), least room, time per decision.
