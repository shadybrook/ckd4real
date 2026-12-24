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
