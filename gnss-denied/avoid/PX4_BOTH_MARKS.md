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

## Practice, up to 05:58 UTC, 2026-12-26: not judged yet

`quick.py` as it was: both together, worlds 0 to 119: 2 hits (one wire, one thing), 116 arrived. **Wires alone, worlds 0 to 59: 4 hits, 53 arrived. That is over the limit of 2 set above, so nothing was judged.** From the recordings:
- 0 and 38: a wire, recognised about 7 m ahead, at 6.3 and 5.7 m/s. The command to stop came at once, or after a second of wavering between over and under it (38), and the drone was 3 and 8 cm short. With things moving about, the layer had kept to 5 m/s and hit one wire in 120 worlds; with nothing moving it had no reason to.
- 57 and 58: touched a post and a tree at crawling speed, 0 and 1 cm. Both flew in the same run of PX4, whose believed velocity was 0.4 m/s off; the layer had learned half of that and thought it had 0.5 m of room. With this version 3 of 678 flights in all touched something still. Learning more boldly was tried on the recordings (six settings): the reckoning is off by 0.35 instead of 0.48 m after 3 s at best. Not worth changing judged code for; left as it is.

**Change:** `Low3` (`--layer low`): the 5 m/s that held while something moves now hold always. It is the layer for flight at heights where wires can hang. Nothing else differs from `quick.py`.
**Rule from here:** practice on worlds 0 to 119 with wires alone and 0 to 59 with both. At most 3 hits in the first and at most 3 in the second: judged as it is on Z1 to Z5, first try. More: look again.

Practice with `Low3`: both together 2 hits in 60, wires alone 2 in 120. Within the rule, so judged as it was, without a change.

## Judged, first try, 2026-12-26, 06:18 to 07:10 UTC: ALL FIVE MARKS MET (`--layer low`, files in `px4_both_judged/`)

| # | Result | Mark | |
|---|---|---|---|
| Z1 | wires and twenty things that move: **1 hit in 200 (0.5 %, 95 % range 0.0 to 2.8 %)**, 0.03 of the share of today's layer | at most 8; at most a third | met |
| Z2 | wires alone, 30 % of their points shown: **1 in 100** (0.0 to 5.4 %) | at most 2 | met |
| Z3 | 195 of 200 and 99 of 100 reached the far side | 90 % each | met |
| Z4 | today's layer: 17 hits in 100 | at least 10 | met |
| Z5 | PX4 left OFFBOARD in 0 of 500 flights | never | met |

- **Same 100 worlds (34,000 to 34,099): 0 hits instead of 17.** Time to the far side 16.5 s instead of 15.8 s (median of the 81 both crossed).
- **Beside it: with only 10 % of the points shown 2 hits in 100** (one wire, one thing), 97 arrived. With the simple drone at up to 8 m/s it was 14 in 300 with wires alone. How much of that is the lower speed was not tested apart.
- The hits: 34,150 a thing that moves, 5 cm; 34,226 a wire, a touch of 0 cm.
- Time per decision, three PX4 at once: 99 % within 19.5 ms, longest 33.1 ms.
- **Not shown:** a real wire before a real camera, wires that sag or swing, wires the camera never shows (17 of 100 hit, unsolved), flight faster than 5 m/s where wires hang, things that turn or hunt the drone.
- **Rare and left as it is:** touching something still. In practice it happened in 2 of the 60 worlds with both (6 and 54, 1 cm each; their cause was not looked at), in the 300 judged worlds not once.
