# Motion sensing: state of the build, 2026-12-26

**Not finished. No whole practice flight has been flown with it, nothing is joined to the navigator, no mark is judged.** Stopped because of the usage limit.

Built: `sim/s0/imu.py` (gyro and accelerometer from the exact path), `sim/s0/vio.py` (error-state filter: gyro, accelerometer, barometer, compass, way between two pictures), `sim/s0/test_vio.py` (6 tests, all pass: perfect sensors return the path; drift without pictures as computed; it says how wrong it may be; pictures hold the speed; a loss is reported and ends; pictures that contradict gyro and accelerometer are refused and reported).

## Measured on clips of 20 s (`vio_clips_render.py`, `vio_clips.py`), one flight each of VER-2 and VER-4 per weather

| Weather | place | speed error, median / 95 %, m/s | what the filter says, 1 sigma | position off after 20 s | lost |
|---|---|---|---|---|---|
| day | VER-2 | 0.10 / 0.13 | 0.15 | 0.5 m | 0 % |
| day | VER-4 | 0.36 / 0.54 | 0.22 | 4.1 m | 0 % |
| dusk | VER-2 | 0.25 / 0.30 | 0.23 | 2.5 m | 0 % |
| dusk | VER-4 | 0.33 / 0.44 | 0.23 | 4.2 m | 0 % |
| monsoon | VER-2 | 0.07 / 0.13 | 0.15 | 0.5 m | 0 % |
| monsoon | VER-4 | 0.42 / 0.49 | 0.23 | 4.9 m | 0 % |
| winter, fog 0.2 km | VER-2 | 1.24 / 2.46 | 1.07 | 25.8 m | 84 % |
| winter, fog 0.5 km | VER-4 | 0.27 / 0.46 | 0.15 | 4.3 m | 0 % |

Four pictures a second. Each flight has the same random sensor errors in every weather, so these are 2 cases seen in 4 weathers, not 8. Used for tuning, so no result.

## Not good yet

- On VER-4 the error is 2 to 3 times what the filter says (95 % of the ratio 2.0 to 2.9, except in dense fog). A heading error of 0.5 degrees after 18 s and a wrong height scale are part of it; the cause is open. Until that is solved the filter must not be believed.
- In dense fog (0.2 km) no pair of pictures at 4 a second gave an answer in that clip: the gap is not closed, only reported.
- `imu.py`: the chip's values come from search excerpts of the data sheet; the document could not be opened from this machine. The errors left after calibration are assumptions.

## Changed against the plan, and why

- **4 pictures a second, not 20.** A picture costs 0.16 s to draw (hard weather 0.26 s) and 0.013 s to evaluate. The error of a pair is about the same, 0.07 to 0.13 m (median), whether 0.05 or 0.5 s lie between, so short pairs give a worse speed; patterns that stand still in the picture pull each pair by 0.01 to 0.05 m. At 10 a second the position after 20 s was further off in every clip that saw the ground. In dense fog 20 a second got an answer in 84 % of pairs against 50 % at 5 a second, but with errors up to 0.8 m a pair.
- **Every point stands on the terrain map at its own height** (`vio.Pair`); `pic_odo.py` takes the ground as flat. `pic_odo.py` itself is unchanged.
- The gyro's offset is the flight's own draw `turn_deg_min`, the same fault today's version has, so that neither gains by a kinder assumption.

## Next

1. Find the cause on VER-4. 2. Fly both versions side by side in one flight (same pictures, each with its own navigator; today's must come back exactly as stored). 3. 24 practice flights, one source off in turn, distance from the route.
