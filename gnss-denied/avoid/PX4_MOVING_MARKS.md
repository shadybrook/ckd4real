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

## Practice, up to 03:06 UTC, 2026-12-26 (worlds 0 to 119 each time, twenty things that move, no judged flight yet)

| Version | Hit by a thing that moves | Touched something still | Arrived |
|---|---|---|---|
| today's layer before (`layer.py`), 60 worlds | 15 of 60 in all | | |
| 1. `moving.py` as judged with the simple drone | 6 | 0 | 114 |
| 2. speeding up at 2 m/s2 at most (`gentle.py`), `moving.py` | 5 | 0 | 113 |
| 3. the same on top of `wires.py` | 0 | 2 | 117 |
| 4. the same, camera looking 15 deg up | 2 | 2 | 113 |
| 5. as 3, command never more than 1.4 m/s from the drone's velocity | 5 | 1 | 111 |

**With the simple drone it was 1.5 %, with PX4 it is about 4 %**, whatever was tried; the differences between the versions are chance (5 of 120 can be 1.4 to 9.5 % in truth). What the flight recorder (`px4_fly.py --record`, `replay.py`) shows:
- **Speeding up, PX4 leans 30 deg** and the camera looks at the ground: five of the first six hits. Repaired in 2, but others took their place.
- **Touching something still:** the layer, stuck, swings between "7 m/s to the side" and "stay". Asked for more than its 5.7 m/s2, PX4's anti-windup turns its integrator the other way (`PositionControl.cpp`, tracking anti-windup), and half a second later the drone swings back at up to 1.4 m/s though it is told to stand still. Hence version 5. A second case: the velocity PX4 believes in was wrong by 0.5 m/s, and nothing in view to notice it by.
- **Too late:** of 88 things that came within 1.5 m half were taken for moving 1.4 s before the closest approach, a quarter less than 0.8 s. PX4 needs about 1.1 s to move aside by a metre (0.35 s until it leans, then 5.7 m/s2).
- **Speed:** from 5 m/s on 17 hits in 280 worlds, below 6 in 320 (all five versions).

Hence version 6 (`quick.py`): the speed of a thing is fitted with what each reading is worth in each direction (half of them known 1.56 instead of 1.40 s before, a tenth 0.6 s instead of never); things are followed from 15 m on instead of 12; and while something moves the drone flies no faster than 5 m/s.

**Version 6, worlds 0 to 197: 9 hits in 198 (4.5 %), 7 of them by something that moves, 188 arrived.** No better than the others. The seven, from the recordings:
- 16, 142: known, out of the picture, forgotten after 1.5 s, and still on its way.
- 134: never in the picture, it came from the side while the camera looked elsewhere.
- 26, 116, 176, 182: came out from behind a building and could be seen 0.6 to 1.2 s before the hit. PX4 needs about 1.1 s for one metre. **One camera and this drone cannot do much about these.**

**Version 7 (the last before the judged run):** what has left the picture is counted on for 4 s instead of 1.5, with 0.3 m more room for every second unseen. In the replay the layer now acts 1.7 and 0.7 s before the two hits of the first kind; in 3,891 s of recorded flight one thing was taken for moving where nothing moves. `moving.py` and `wires.py` themselves decide as before (26 of 26 flights with the same commands).

## Rule for the judged run, written 03:30 UTC, 2026-12-26, before version 7 was flown

Version 7 flies worlds 0 to 197 once. With at most 9 hits it is judged as it is (`--layer quick`), first try, on Y1 to Y5; with more, version 3 (`--layer all`) is judged instead. The marks stay. **From practice the expected share is about 3.5 %, so Y1 (3 %) will more likely be missed than met.** Nothing is changed after this line.
