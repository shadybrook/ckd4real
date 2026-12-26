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
| W5 | odometry lost for 10 s, 300 (33,200 to 33,499) | 0 hits, at least 98 % arrive |
| W6 | time | 99 % of the decisions with wires within 20 ms, alone on one core |

Reported beside it, no mark: 30 %, 3 % and 1 % of the points, and all of them, 100 worlds each (33,500 to 33,599).
**Not shown even if all are met:** a real wire in front of a real camera, wires that sag (here they are straight), wind in the wires, PX4 flying.
