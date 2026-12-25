# Obstacle avoidance, a layer of its own: pass marks

Written 2026-12-24, 23:06 UTC, before any code and any run. Simulation only. Order of the owner, 18:57 UTC: "Also apply the dodging obstacles part in the software."

**What it is for.** Take-off, landing and flying low. At survey height, about 100 m above the highest ground, there is next to nothing to hit.
**What it may do.** It gets the wanted velocity, the newest depth pictures, the attitude and the velocity from the odometry. It returns a velocity. It never gets a position, neither the map's nor PX4's, so it works on when that is lost.
**The rule** (idea: SUPER, 2025, "always hold a path through space known to be free"; own code, theirs has no licence; depth pictures kept and asked directly instead of a map of the surroundings, after NanoMap 2018 and RAPPIDS 2020): a velocity is allowed only if flying it until the next decision *and then braking to a stop* stays wholly inside space that a recent depth picture has seen to be free. What was not seen counts as occupied. Among the allowed ones the closest to the wanted velocity is taken; if there is none, it brakes.

**The simulated drone:** radius 0.35 m; depth camera to the front, 90 x 60 deg, 64 x 48 points, 0.4 to 20 m, 15 pictures a second, 0.1 s old when used, noise growing with the square of the distance (0.2 m at 10 m), 2 % of the points missing; velocity known to 0.1 m/s; acceleration at most 4 m/s2; wind up to 5 m/s with gusts. These numbers are assumptions, no camera has been chosen.
**The worlds,** 60 m to cross, drawn by seed, one third each: wood (trunks of 0.3 to 1 m, one per 30 to 80 m2, some with crowns), posts and masts (0.1 to 0.4 m), buildings (boxes of 4 to 15 m with gaps). Wanted speed 2 to 8 m/s, 2 to 6 m above ground.

| # | Measure | Mark |
|---|---|---|
| V0 | Free space, wanted velocity in the direction of view | the velocity comes back unchanged, to the last bit |
| V1 | 1,000 new worlds | 0 collisions (then under 0.3 % at 95 %) |
| V2 | The same | at least 90 % reach the far side in three times the straight time |
| V3 | Position left out | by construction: no input for it. Checked by moving the whole world and drone by 100 km: same commands |
| V4 | 300 new worlds, odometry lost for 10 s in the middle | 0 collisions |
| V5 | 300 new worlds, no depth picture for 2 s in the middle | 0 collisions |
| V6 | Control: the same 1,000 worlds without the layer | at least half collide, otherwise the worlds are too easy |
| V7 | Computing time per decision, one core here | 99 % under 20 ms |

**Reported, no mark:** closest distance; time lost against the straight line; wires (1 cm: such a camera hardly sees them, so expect collisions); things that move.
**Seeds:** built and tuned on worlds 0 to 199. V1, V2, V4, V5, V6 judged once on worlds from 10,000 on. A second try gets new worlds. At most two.
**Not shown by any of this:** a real camera in sun, rain, dust or at night; glass, water, thin branches, wires. Next step after these marks: the layer in the PX4 simulation, then a real depth camera carried by hand.

## Built and tuned, 2026-12-25, 00:52 UTC, before the judged run

`layer.py` (the layer), `sim.py` (worlds, camera, drone). On the tuning worlds 0 to 199, the version committed with this text:

| Case | Collisions | Closest distance beyond the drone's radius, least / median | Reached the far side | 99 % of decisions, four runs at once |
|---|---|---|---|---|
| no fault | 0 of 200 | 0.42 / 0.94 m | 100 % | 19.5 ms |
| odometry lost for 10 s | 0 of 200 | 0.31 / 0.84 m | 97.5 % | 20.4 ms |
| no depth picture for 2 s | 0 of 200 | 0.21 / 0.93 m | 100 % | 19.6 ms |
| without the layer | 158 of 200 | | | |

These worlds were used for tuning, so the table shows no more than that the tuning is finished. What it took, because each point is a way to hit something:
1. Braking alone is not enough. Closer than 0.4 m the camera reads nothing, so the layer keeps its distance and backs off.
2. A place beside the drone counted as free because nothing was remembered there. Now it has to have been in view within the last second.
3. Without odometry the drone drifts. How fast is read from pairs of depth pictures. The first form believed noise: a plain wall seemed to hold it in all directions. Surfaces are now fitted in 1/distance and the faked part is taken off; in buildings, claims wrong by more than three times fell from 14.6 % to 0.3 %.
4. Turning in circles leaves each side unseen for five seconds. Now it looks where the danger has grown most.
5. A post of 0.1 m can stay between two picture points during a whole straight approach. The heading now sways by about one point.
6. Remembered readings that a newer picture looks through are dropped.

**Added to the plan before the judged run, no mark changed:**
- Rehearsal on worlds 200 to 999, never used so far (no fault: all 800; each fault: 200 to 499). They count as tuning worlds from then on. The judged worlds stay 10,000 and up, once.
- V7 is measured with a single run at a time and nothing else of mine on the machine: judged worlds 10,000 to 10,039, all three cases together.
- V3 is flown with the odometry lost in the middle, 131,072 m away. Places are rounded to 2^-30 m in this check, so that the simulator itself does not calculate differently there. At 100,000 m without that rounding the simulator's last digits differed, and after some seconds so did the flight.

**Rehearsal, worlds 200 to 999, 01:18 UTC, code unchanged since 4fab4a6:**

| Case | Collisions | Closest distance beyond the drone's radius, least / median | Reached the far side |
|---|---|---|---|
| no fault | 0 of 800 | 0.13 / 0.96 m | 99.8 % |
| odometry lost for 10 s | 0 of 300 | 0.16 / 0.86 m | 98.3 % |
| no depth picture for 2 s | 0 of 300 | 0.11 / 0.91 m | 99.7 % |

**The judged run, fixed before it starts:** same code. V7 first and alone: worlds 10,000 to 10,039, each of the three cases, one at a time. V1, V2: 10,000 to 10,999. V6: the same without the layer. V4: 11,000 to 11,299. V5: 11,300 to 11,599. Every flight counts, whatever happens in it.

## Result of the judged run, 2026-12-25, 01:53 UTC: V0 to V7 met, first try

| # | Mark | Result |
|---|---|---|
| V0 | velocity unchanged in free space | unchanged in 60 of 60 decisions |
| V1 | 0 collisions in 1,000 new worlds | **0** (true rate under 0.3 % at 95 %) |
| V2 | at least 90 % reach the far side | **100.0 %**, median time 1.12 of the straight line |
| V3 | same commands far away | difference 0.0 m/s, 131 km away, odometry lost on the way |
| V4 | 0 collisions in 300, odometry lost for 10 s | **0** (under 1.0 %); 98.7 % arrived |
| V5 | 0 collisions in 300, no picture for 2 s | **0** (under 1.0 %); 100.0 % arrived |
| V6 | without the layer at least half collide | 832 of 1,000 |
| V7 | 99 % of decisions under 20 ms, one core | 15.5 / 17.2 / 15.9 ms (no fault / odometry / picture) |

Closest distance beyond the drone's radius, least / median: V1 0.42 / 0.96 m, V4 0.006 / 0.88 m, V5 0.31 / 0.96 m.

**Read V4 with care.** World 11,290 (posts) passed at 6 mm and world 11,079 (wood) at 5 cm. No collision, so the mark is met, but the first was luck. Without odometry the hold is not good enough yet to be relied on among thin posts.
**What the numbers do not say:** these are worlds of three kinds that I drew myself, with an ideal camera of 64 x 48 points. No wires, nothing that moves, no rain, sun or dust. Every flight is in `judged.json`.

## Beside the marks: wires and moving things, 2026-12-25, 02:58 UTC

Not judged and never a pass. 100 new worlds each (20,000 to 20,099, `extra.py`, `extra.json`), the judged version of the layer.

| 100 worlds with | Collisions with the layer | without | Reached the far side with it |
|---|---|---|---|
| Wires, seen where a picture point hits them | **0** | 85 | 99 |
| The same wires, never in the picture, only their poles | **17** | 85 | 83 |
| Twenty things of 0.6 m, 1 to 3 m/s, straight on | **19** | 88 | 81 |

- **Wires of 6 to 12 mm:** as long as single picture points catch them, the layer steers clear. That is kinder than reality: a stereo camera often gives no distance for such a wire. If it never sees them, it hits them. So near power lines this layer is no protection; that takes a detector for wires in the colour picture, or a map of the lines.
- **Moving things:** the layer takes everything for standing still. About one flight in five is hit. The next step would be to estimate the speed of what is near and to plan with that; marks first.
