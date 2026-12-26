# An hour over the Veraval corridor (test L): judged, cause, and the run with the second way

Raw flights: branch `swarm/wave3-long`, 1dc8132 (sub-session B), `results/long/india/`. Recounted here from the raw files on 2026-12-25: 12 flights at 100 m, 13,733 of 86,400 outputs trusted (15.9 %), 0 hazardous, 0 misleading; 12 at 200 m, 41 trusted (0.05 %), 0 / 0. Equal to B's table. Simulation over satellite photos, no flight in India. "Contains Satellogic EarthView data, CC BY 4.0."

| Mark (`results/india_sets/PASS_MARKS.md`, part 4) | 100 m | 200 m |
|---|---|---|
| L1 hazardous / misleading 0 | 0 / 0, met | 0 / 0, met |
| L2 last quarter at most 5 points under the second | -2.7 points, met | met, but with next to no trust at all |
| L3 trusted again within 1.5 km, 9 in 10 | **74 of 93, missed** | 0 of 1, missed |

**The cause, in one line:** when matches stay away for 98 to 424 s the odometry drifts more than 60 m, the true place lies outside the search window, and nothing brings the flight back.
Recounted: the search centre is more than 60 m off in 50.1 % of the pictures at 100 m and 43.0 % at 200 m. While it is near, 57.5 % and 58.4 % of the pictures are matched; while it is far, 200 of 43,322 and 496 of 37,165. 20 of 24 flights get there. The system knows it: its level is then 2.2 to 2.9 km (median), the largest true error 652 m.
Wrong matches (over 10 m off): 0 of 24,984 at 100 m; 25 of 29,259 at 200 m, none of them did harm.
The same cause holds in the hard level of `results/india_real/`: 9,205 of 33,516 pictures with the search centre over 60 m off.
200 m has a second cause: the tilt error of 0.5 deg set for these flights keeps the level at 14.5 m or more (test H says the same).

**Told or not told about a dead odometry** (four faults per flight, replayed): round 12 without the input 108 and 1,865 misleading outputs at 100 m (10 s and 30 s), 1,029 and 2,450 at 200 m; with the input, in use since this morning, 0 everywhere.

## The run with the second way (written 2026-12-25, 13:48 UTC, before it is flown)

The same 12 flights at 100 m, same draws, front end with the second way open where the map does not repeat (`repeats.Ground`), filter as in use. Flown by sub-session B after the 13 areas. One run, whatever it shows.

| # | Mark |
|---|---|
| L4 | 0 hazardous, 0 misleading |
| L5 | matches taken over 10 m off: at most 0.1 % of all and of the second way alone |
| L6 | trusted time at least 1.2 times the 15.9 % of test L |
| L7 | reported: how often the search centre is more than 60 m off, L2 and L3 again |

## Corridor with the second way, L4 to L7: flown and counted by sub-session B (393605d), recounted here from its raw flights at 01:10 UTC, 2026-12-26, all numbers equal

12 flights of an hour at 100 m, the same draws as test L.

| | Test L, version in use | With the second way |
|---|---|---|
| Trusted | 15.9 % | **24.0 %** |
| Hazardous / misleading | 0 / 0 | 0 / 0 (**L4 met**) |
| Matches over 10 m off, all | not stored | 8 of 32,114 = 0.025 % |
| Matches over 10 m off, second way alone | - | 8 of 7,178 = 0.111 % (**L5 missed**, 0.1 % asked) |
| Trusted time against test L | 1 | 1.51 times (**L6 met**, 1.2 asked) |
| Search centre over 60 m off | 50.1 % | 46.6 % |
| Largest error while trusted | 8.0 m | 8.3 m |

- L7, reported only: the marks L2 and L3 are missed again (last quarter 5.4 points under the second; 106 of 122 losses found again within 1.5 km).
- The eight: four lie 10.3 to 11.6 m off at one place, where the two photos themselves do not fit; four are 65 to 244 m off, while the filter knew itself lost. The filter used none of the eight.
- The gain is not even: one flight fell from 45.4 to 8.6 %, others rose from 16 to 49 or from 9.5 to 43.7 %.
- For the owner's decision on the second way: Veraval 1.5 times the trusted time, corridor 1.5, final 1.07 (1.2 asked). No dangerous output in any of them. The 13 wide areas are still to come.
