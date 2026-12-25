# Repeating ground: does the matcher lock one field over? Pass marks

Written 2026-12-25, 02:49 UTC, after the code, before its first run. Point 5 of the owner's work order of 2026-12-24 (idea of another session). It matters for India: Punjab and Haryana are full of plots of one size.

**Question.** The search window reaches 60 m each way. When the filter is further off than that, the true place is not in the window at all. Does the front end then stay silent, or does it take the next field for the right one, and does it do so again and again at the same offset, so that a wrong story looks consistent?

**Test** (`sim/s0/next_plot.py`). The 12 dev sites of the exam, 6 loops each, the pictures stored from the flights, every second one. The window's centre is put D away from the true place, the same D for a whole loop: 90, 130, 180 and 250 m, two directions each, drawn by a fixed seed, the truth always at least 15 m outside the window. **Every accepted match is wrong.** Gates and fusion as in use, nothing is tuned. Control: D = 0.

| # | Measure | Mark |
|---|---|---|
| P1 | Accepted wrong matches, all sites | at most 0.2 % of the windows (one in about four minutes at two pictures a second) |
| P2 | The same for every single site | at most 1 % |
| P3 | A story that repeats: three accepted matches within 10 s whose errors agree within 6 m | in none of the 576 series (12 sites x 6 loops x 8 displacements) |
| P4 | Control D = 0: accepted matches more than 10 m wrong | none, and more accepted than in any displaced case |

**If P3 is missed,** the cause is looked for in the pictures of that series, and the filter's reaction is checked in a replay before anything is changed.
**Known limits:** only two of the 12 sites are farmland (chandler, central_valley), none has the tiny identical plots of Punjab. A clean result here does not clear Punjab; that needs the Indian set (`results/india_wide/`).

## Result, 2026-12-25, 03:15 UTC: P1 and P2 met, P3 and P4 missed. It does happen

72 loops, 87,477 windows without the true place, 12,443 with it (`dev.json`, scored by `next_plot_score.py`, written before the result).

| # | Result | |
|---|---|---|
| P1 | 73 accepted of 87,477 = 0.083 % | met |
| P2 | worst site garden_city, 73 of 7,324 = 1.00 % (0.997); all other sites 0 | met, by a hair |
| P3 | **9 of 576 series repeat**, all at garden_city | **missed** |
| P4 | 46 accepted matches more than 10 m wrong with the truth in the window, all at idaho_conifer (at most 26 m) | **missed** |

**Cause of P3, seen in the pictures** (`garden_city.png`: flight picture, the place taken for it, the true place). garden_city is a town. Its housing blocks repeat every 97 m, its lots every 26 m: 32 of the 73 lie one block to the side, 13 two blocks, 11 one lot (each within 12 m). Streets, driveways and house shapes fit; trees and cars do not, but they count for little.
**71 of the 73 came in through the second way of the front end**, the one that takes a weak match when both matchers point to the same place. Both see the same streets, so their agreement is no independent proof here.
**Farmland was clean:** chandler and central_valley 0 of 14,729. That says nothing about Punjab's small equal plots.
**P4:** at idaho_conifer the exam flights are 226 to 478 m above the valley, where a small tilt error is many metres (known since 2026-12-24); it has nothing to do with repeating ground.

## Next: does the filter fall for it? Marks written 2026-12-25, 03:15 UTC, before the first run

A filter that is right never looks one block over. After an odometry failure it may be off by exactly that much. All replays so far left out matches when the filter was more than 60 m off, so this has never been tested. `sim/s0/next_plot_replay.py`: the ten certified dev sites, 6 loops, the odometry lost (frozen, or the last velocity carried on) for 5, 10, 15, 20 and 30 s at three times per loop, 180 runs per site and system; both matchers really search where the filter believes it is.

| # | Measure | Mark |
|---|---|---|
| Q0 | Without a fault the replay gives the stored flights | available within 0.5 points at every site |
| Q1 | Round 12 told of the loss (`nav_system_lost12.py`) | 0 hazardous, 0 misleading |
| Q2 | Round 12 as in use, not told | reported, no mark: known to be hazardous |

**If Q1 is missed,** the input `odo_lost` alone does not make the system safe over repeating ground, and that has to go to the owner together with the open decision about it.

## Result of the replay, 2026-12-25, 04:56 UTC: Q0 and Q1 met

10 sites, 3,660 runs, not settled 0

| Site | no fault: trusted, replay / stored | not told: hazardous (runs) | misleading (runs) | wrong matches | trusted | told: hazardous | misleading | wrong matches | trusted |
|---|---|---|---|---|---|---|---|---|---|
| garden_city | 88.5 / 88.7 % | 399 (26) | 19,628 (124) | 177 | 31.9 % | 0 | 0 | 18 | 68.3 % |
| amboy | 88.9 / 88.9 % | 0 (0) | 19,602 (111) | 0 | 31.5 % | 0 | 0 | 0 | 68.6 % |
| badlands | 0.4 / 0.4 % | 0 (0) | 10,640 (67) | 0 | 0.4 % | 0 | 0 | 0 | 0.4 % |
| central_valley | 11.2 / 11.6 % | 333 (19) | 13,143 (93) | 0 | 6.2 % | 0 | 0 | 0 | 5.1 % |
| chandler | 0.0 / 0.0 % | 0 (0) | 6,118 (43) | 0 | 0.0 % | 0 | 0 | 0 | 0.0 % |
| idaho_conifer | 0.0 / 0.0 % | 0 (0) | 16,539 (103) | 2,098 | 0.0 % | 0 | 0 | 2,274 | 0.0 % |
| kelso_dunes | 0.0 / 0.0 % | 0 (0) | 7,458 (48) | 0 | 0.0 % | 0 | 0 | 0 | 0.0 % |
| kelso_mixed | 74.2 / 74.2 % | 0 (0) | 16,478 (93) | 0 | 29.7 % | 0 | 0 | 0 | 51.8 % |
| ozarks | 0.0 / 0.0 % | 0 (0) | 5,934 (44) | 0 | 0.0 % | 0 | 0 | 0 | 0.0 % |
| west_texas | 88.5 / 88.5 % | 4 (4) | 18,307 (110) | 0 | 34.2 % | 0 | 0 | 0 | 67.4 % |
| all | 35.2 / 35.2 % | 736 (49) | 133,847 (836) | 2,275 | 13.4 % | 0 | 0 | 2,292 | 26.1 % |

Q0 met: largest difference 0.39 points. Q1 met: 0 hazardous, 0 misleading in 1,800 runs, 623,100 outputs.

- **Told of the loss, the filter does not fall for the next block:** 0 hazardous and 0 misleading at every site, also at garden_city, where 18 wrong matches still got in.
- **Not told, as in use today,** it is hazardous at garden_city, central_valley and west_texas. **Mostly that is the lost odometry itself, not repeating ground:** at garden_city 347 of the 399 hazardous outputs (19 of 26 runs) come from runs without a single wrong match, 52 (7 runs) from runs with one; at the other two sites no wrong match was accepted at all.
- **How much this shows:** at 5 of the 10 sites the filter trusts itself in under 10 % of a flight even without a fault, so being clean there is cheap. The weight lies on 5 sites (garden_city, amboy, central_valley, kelso_mixed, west_texas), 900 of the 1,800 runs told.
- The price: central_valley is trusted 5.1 % of the time after a loss, told, against 11.2 % without a fault.
- US towns and farmland. Nothing here about Indian plots.
