# Wires and moving things in one world, with PX4 flying: marks

Written 05:32 UTC, 2026-12-26, before the layer to be judged (`quick.py`, unchanged since c01b606) flew any set of such worlds; two single worlds were flown to see that the program runs. **Why:** each of the two was judged alone (`PX4_MOVING_MARKS.md`; `WIRES_MARKS.md`, simple drone). Together they can get in each other's way: things that move leave single readings that look like a wire, a wire found closes the way out of a thing's path, and wires were never flown with PX4 at all.

Worlds as in `PX4_MOVING_MARKS.md` with twenty things that move, and in addition three rows of one to three wires on poles as in `WIRES_MARKS.md`, of whose points the camera reports 30 %: that is what a camera is asked to show (`WIRES.md`). `px4_fly.py --things --wires 0.3`.

**Floor, measured first with today's layer (`layer.py`), practice worlds 0 to 59:** 13 of 60 hit, 2 of them a wire, 46 arrived. Expected of the new layer: 1.7 % from moving things with PX4, 0 of 100 from wires at 30 % with the simple drone. Twice that is allowed for the two together.

| # | Measure | Mark |
|---|---|---|
| Z1 | 200 new worlds with both, 34,000 to 34,199 | at most 8 hits (4 %), and at most a third of the share of today's layer in Z4 |
| Z2 | 100 new worlds with wires at 30 % and nothing that moves, 34,200 to 34,299 | at most 2 hits |
| Z3 | arrive in three times the straight time plus 10 s | at least 90 % in Z1 and in Z2 |
| Z4 | Control: 34,000 to 34,099 with today's layer | at least 10 hits, else the test is too easy |
| Z5 | All flights | PX4 never leaves OFFBOARD by itself |

Beside it, no mark: both, with 10 % of the points, 100 worlds (34,300 to 34,399).
**Rules** as in `PX4_MOVING_MARKS.md`: tuning on worlds 0 to 199 only and written down here; at most two judged tries, the second on new worlds; three PX4 at a time, nothing else of mine on the machine. With at most 5 hits in the first 120 practice worlds and at most 2 in 60 with wires alone it is judged as it is.
