# Things that move, in the obstacle layer: marks

Written 21:24 UTC, 2026-12-25, before any code. Simulation only. **Why:** the layer takes everything for standing still; in 19 of 100 worlds with moving things one hit the drone (`PASS_MARKS.md`, end).

**Looked at before, on 100 tuning worlds (21,000 to 21,099):** 15 collisions, all 15 with a moving thing, and in every one of them the thing had been in view for 1.1 to 4 of the last 4 seconds. So the camera sees them; what is missing is their speed.

**What is to be added:** which readings lie where a picture a moment ago saw free space (so something came there), how fast that thing moves, and where it will be during the next three seconds. Velocities that would meet it are avoided. The rule for what stands still remains as it is: a way must end in space seen to be free. **With nothing moving the commands must be the same as today to the last bit** as long as no thing is taken for moving.

**The worlds:** as `extra.py moving`: the three kinds, plus twenty things of 0.6 m across, 1 to 3 m/s, straight on in all directions, at the drone's height. They fly through trees and houses and never give way; some come from behind or from the side, where the drone has no eyes.

| # | Measure | Mark |
|---|---|---|
| B1 | 300 new worlds with moving things: collisions | at most 9 (3 %), and at most a third of those of today's layer in the same worlds |
| B2 | The same: arrived on the far side | at least 90 % |
| B3 | 300 new worlds where nothing moves: collisions; arrived | 0; at least 98 % |
| B4 | 100 new worlds where nothing moves, odometry lost for 10 s | 0 collisions |
| B5 | 99 % of the decisions, one core here, worlds with moving things | under 20 ms |
| B6 | Control: today's layer in the worlds of B1 | at least 30 collisions (10 %), otherwise the worlds are too easy |

Reported, no mark: things at 3 to 6 m/s; every collision with how long the thing had been in view.
**Seeds:** tuned on 21,000 to 21,999 and the known tuning worlds 0 to 999. Judged once: B1, B2, B5, B6 on 23,000 to 23,299, B3 on 12,000 to 12,299, B4 on 12,300 to 12,399. A second try gets new worlds. At most two.
**Not shown by any of this:** real animals or people, a real depth camera, things that turn or stop, a hovering drone that has to give way (the layer gets no wanted velocity then), the chain with PX4.

## Built and tuned, 2026-12-25, 22:03 UTC, before the judged run

`moving.py` on top of `layer.py`. A reading that lies where pictures of a quarter to three quarters of a second ago saw free space is new; the piece around it is followed, its velocity is a straight line through its last places. If the old decision would meet it within three seconds, another allowed velocity is taken.

What it took, each point a way to hit something:
1. The thing's own readings and its trail counted as solid, so every way out was forbidden and the drone braked into its path. Readings of a proven mover are now painted over with the nearest distance seen around it and left to the prediction.
2. Posts one picture point wide break into pieces that seem to slide up and down. Only movement to the side counts as proof, and a line of single points is never a mover. The same protects wires.
3. A trunk or wall cut off by the edge of the picture seems to move while it leaves. A cut-off piece gives no position.
4. The dodge changed its mind every tenth of a second. One that has begun is kept up as long as it is allowed.

`layer.py` was made faster on the way (a way is dropped as soon as one of its places is not free; distance bands looked up at once). All 11,220 commands of 42 flights are the same to the last bit as those of the judged version. This machine is slower today: the old code needed 21.4 ms where 15.5 were measured on Dec 25 in the morning.

Tuning worlds, this version: moving things 1 collision in 120 (old layer: 15 in 100); things of 2.5 to 4.5 m/s 2 in 60. The same with a slightly earlier version: nothing moving 0 in 120, odometry lost 0 in 30. Same commands as the old layer in 30 flights where nothing moves. These worlds were used for tuning, so this shows no more than that the tuning is finished.

**The judged run, fixed before it starts:** B5 first and alone, worlds 23,000 to 23,019. Then B1 and B2 on 23,000 to 23,299, B6 the same with the old layer, B3 on 12,000 to 12,299, B4 on 12,300 to 12,399; beside the marks: fast things on 23,300 to 23,399, visible wires on 23,400 to 23,459.
