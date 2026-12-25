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

## First try, judged 2026-12-25, 22:28 UTC (version 9ca0333): B1, B2, B3, B6 met, **B4 and B5 missed**

| # | Mark | Result | |
|---|---|---|---|
| B1 | at most 9 of 300, at most a third of today's layer | **3 of 300** (1.0 %); today's layer 56 | met |
| B2 | at least 90 % arrived | 99.0 % (today's layer 81.3 %) | met |
| B3 | nothing moves: 0 collisions, at least 98 % arrived | 0 of 300, 100 %; nothing was taken for moving | met |
| B4 | odometry lost for 10 s: 0 collisions in 100 | **1** (world 12,341, 98 % arrived) | **missed** |
| B5 | 99 % of decisions under 20 ms, one run alone | **20.8 ms** | **missed** |
| B6 | today's layer at least 30 collisions | 56 | met |

Beside the marks: things at 2.5 to 4.5 m/s 4 of 100. (The part with wires was not flown with this version.)

**B4:** the judged layer of the morning (`layer.py`) hits the same wall in the same world, so this is its weakness, not one of the new part: 0 of 300 then, now 1 of 100. Cause: two depth pictures in front of a wall were laid over each other wrongly; within 0.2 s the believed drift jumped from +0.3 to -1.2 m/s upwards (true: 0.3), and the layer "corrected" it by flying into the ground.
**B1, the three hits looked at:** in all three there would have been room. Two had two moving things close together: each was painted over with the distance of the other, so there stood a wall that does not exist and every way out was closed. In all three it braked at the end although braking meant a certain hit.
**B5:** measured while I fetched from git once; the mark stays missed all the same.

## Second and last try

Changed: a drift that jumps is not believed (by chance once in a thousand), and upwards it may run away only at 0.3 of the pace sideways (barometer); all moving things are painted over together; if no way is proven free and braking means contact, a way is taken on which no picture of the last 0.7 s shows anything.

**Before the run, 22:35 UTC.** On tuning worlds: moving things 1 collision in 120 (21,300 to 21,419), odometry lost 0 in 90 with at least 0.31 m of room (in the morning's judged run the least was 6 mm). `layer.py` gives the same 11,220 commands to the last bit; the new part gives the same as `layer.py` in all 24 flights where nothing moves and the odometry is good. With the odometry lost it differs on purpose.

**New worlds, marks unchanged except that B4 is made harder (300 worlds instead of 100, still 0):** B5 first and alone on 24,000 to 24,019; B1, B2 on 24,000 to 24,299; B6 the same with today's layer; B3 on 12,400 to 12,699; B4 on 12,700 to 12,999. Beside the marks: fast things 24,300 to 24,399, visible wires 24,400 to 24,459.

## Second try, judged 2026-12-25, 22:58 UTC (version 66612cf): all six marks met

| # | Mark | Result | |
|---|---|---|---|
| B1 | at most 9 of 300, at most a third of today's layer | **6 of 300** (2.0 %); today's layer 61 | met |
| B2 | at least 90 % arrived | 98.0 % (today's layer 79.7 %) | met |
| B3 | nothing moves: 0 collisions, at least 98 % arrived | 0 of 300, 100 %, least room 0.40 m | met |
| B4 | odometry lost for 10 s: 0 collisions, made harder to 300 worlds | **0 of 300**, 98.0 % arrived, least room 0.23 m | met |
| B5 | 99 % of decisions under 20 ms, one run alone | 16.6 ms | met |
| B6 | today's layer at least 30 collisions | 61 | met |

Beside the marks: things at 2.5 to 4.5 m/s 2 of 100; wires that the camera sees 0 of 60. All flights: `moving_judged/`.

**Read with care**
- Both tries together: 9 collisions in 600 worlds with moving things, 1.5 %. **That is far from "never".** In at least five of the six of this run the thing had been in view for 1.7 to 3 seconds and, by the plain sum of reaction and braking way, there was room (`hits.py`). So these are the layer's faults, not physics. No third try is made of it.
- **The repair for B4 is not proven by B4.** It stepped in in 1 of the 300 worlds, and there the old layer gets through as well. It is shown in world 12,341 only, where the old layer flies into the ground and the new one does not. The old layer failed in 1 of 400 worlds; 0 of 300 cannot be told from that.
- The emergency rule (a way on which nothing was seen, when braking means contact) was used in 7 of 300 worlds.
- Real animals, people and birds turn and stop; these things fly straight on, through trees and houses too. A hovering drone does not give way yet. **Not flown with PX4 yet:** the 500 PX4 flights of today were with the old layer.

**Correction, 23:06 UTC.** The sentence "Before the run" above gives tuning results of an in-between version. After them I changed one more thing (the new drift filter only while the odometry is lost, so that the commands stay the same to the last bit where nothing moves) and did not fly the tuning worlds again. Made up for now: the judged version also hits in 1 of the 120 tuning worlds, but in another one (21,368 instead of 21,381), and in all three worlds that the first try had failed in, two of which the in-between version had passed. The judged results themselves are not touched by this: they were flown with the committed version.
**What it teaches:** a change too small to see decides which world is hit; the rate stays. Passing the worlds that failed before proves nothing by itself. Only the rate over many new worlds counts. All failures are now kept and can be flown again in 20 seconds: `regress.py`, `../results/regressions/`.
