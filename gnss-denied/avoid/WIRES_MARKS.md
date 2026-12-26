# Wires that show only now and then: marks

Written 00:15 UTC, 2026-12-26, before any line of the program and before any calculation. **Why:** `WIRES.md`: a wire of which the camera reports a tenth is hit in 10 of 60 worlds, hardly fewer than one it never reports, because the layer keeps single readings for 0.7 s only. The owner asked for the gaps of the research review to be closed, thin wires among them.

**Idea** (`wires.py`, on top of `moving.py`): readings that are thin (nearer than what lies above and below) are kept for a few seconds. Where several of them, from different pictures, lie on one straight line over some metres, there is a wire: the whole line counts as an obstacle, also between and a little beyond the readings, and it is kept for a while when it is out of view. Nothing else changes. No line found: the commands stay the same to the last bit.

**What it cannot do:** see a wire that is never reported. And at 8 m/s the drone needs about 12 m to stop; a wire that gives its first readings later than that is met, line or no line.

**Tuning:** worlds 0 to 199 only. **Judged on new worlds**, the simple drone (`sim.py`), at most two tries:

| # | Worlds | Mark |
|---|---|---|
| W1 | wires, 10 % of the points reported, 300 (32,000 to 32,299) | hits at most half of those of today's layer (`moving.py`) on the same worlds |
| W2 | wires, whole wire in every second picture, 300 (32,300 to 32,599) | hits at most half of today's |
| W3 | no wires, nothing moves, 300 (32,600 to 32,899) | 0 hits, at least 98 % arrive, and on the average no more than 3 % slower than today |
| W4 | things that move, 300 (32,900 to 33,199) | at most 9 hits (B1 of `MOVING_MARKS.md`) |
| W5 | odometry lost for 10 s, 300 (33,200 to 33,499) | 0 hits, and no fewer arrive than with today's layer on the same worlds, less one point (*changed before the run, see below*) |
| W6 | time | 99 % of the decisions with wires within 20 ms, alone on one core |

Reported beside it, no mark: 30 %, 3 % and 1 % of the points, and all of them, 100 worlds each (33,500 to 33,599).
**Not shown even if all are met:** a real wire in front of a real camera, wires that sag (here they are straight), wind in the wires, PX4 flying.

## Practice, 00:23 to 00:58 UTC, before the judged run (worlds 0 to 99; seven versions of the program)

1. Thin meant "nearer than what is two or more rows away": tree tops and branches made lines everywhere, 12 worlds, 33 % arrived. 2. Thin means one row only: no better, because a thin post seen aslant shows in single points as well. 3. Readings with something at the same distance above or below are left out (two of eight places): 9 of 9 arrived. 4. The same, one of twelve places: 9 of 9, and the middle column of the table below.
5. and 6. Among things that move, lines were found that were none (the test's twenty balls all fly at one height), 40 worlds took 18.4 s for 16.2: readings on the path of a thing that moves are left out, and those that run along the line with time. Hardly better. 7. The five readings of a line must lie at five different places, 0.6 m apart or more: a row of things gives many readings at few places, a wire few at many. 16.8 s. **This is the version judged.**

| Worlds | today's layer | version 4 | version 7 |
|---|---|---|---|
| 10 % of the points, 100 | 13 hits | 2 | 3 |
| whole wire in every second picture, 100 | 3 | 0 | 0 of 60 |
| 3 % of the points, 60 | 10 | 7 | not flown |
| every point, 60 | not flown | 0 | not flown |
| no wires, 100: hits, arrived, time | 0, 100 %, 16.04 s | 0, 100 %, 16.04 s | not flown |
| odometry lost, 60: hits, arrived | 0, 93.3 % | 0, 93.3 % | not flown |
| things that move, 40: hits, time | 1, 16.17 s | 0, 18.35 s | 1, 16.75 s |

In version 4 about a third of the lines found (11 of 27 in nine worlds) were none; they cost detours, no hits.
**W5 changed before the run:** the 98 % would have judged today's layer, which brings only 93.3 % of these 60 worlds to the far side; what has to be shown here is that the lines do no harm.

## Judged, first try, 02:03 UTC, 2026-12-26: all six marks met, W1 exactly on its limit (`wires_judged/`)

| # | Result, with lines | today's layer, same worlds | |
|---|---|---|---|
| W1 | 14 of 300 hit, 93.7 % arrived | 28 of 300, 89.7 % | met, not one hit to spare |
| W2 | 0 of 300, 99.3 % | 17 of 300, 94.3 % | met |
| W3 | 0 of 300, 100 %, 15.81 s | 0, 100 %, 15.81 s | met |
| W4 | 2 of 300, 99.3 % | not flown (6 of 300 on other worlds, `MOVING_MARKS.md`) | met |
| W5 | 0 of 300, 98.0 % | 0, 98.0 % | met |
| W6 | 10.9 ms alone (20 worlds with wires) | - | met |

Beside the marks, 100 worlds each:

| Points reported | with lines | today's layer |
|---|---|---|
| all | 0 hits | 1 |
| 30 % | 0 | 6 |
| 3 % | 19 | 22 |
| 1 % | 25 | 25 |

- **What it brings:** a wire that shows in 30 % of its points or in every second picture is no longer hit (0 of 400; today's layer 23). At 10 % half the hits remain, at 3 % nothing is gained: too few readings before it is too late.
- **Speed decides the rest of W1:** under 5 m/s 2 of 149 (today's layer 8), from 5 m/s on 12 of 151 (20). A drone that is to fly where wires may hang has to fly slower than 5 m/s, or carry a camera that shows them.
- W1: 15 worlds were hit by today's layer only, 1 (32,136) by the new one only.
- Among things that move the way takes longer (17.7 s here, 16.8 in practice against 16.2 with today's layer) and 99 % of the decisions stay within 21.3 ms with four programs at once; alone not measured. **Wires and moving things in one world have not been tested.**
- **Taken into the obstacle layer** (`wires.py` on top of `moving.py` on top of `layer.py`). With PX4 not flown yet.
