# Where we stand, where we are weak, what is being done

Written 2026-12-26 13:18 UTC, brought up to date 2026-12-28 16:10 UTC. Everything of ours is **simulation** over real satellite and aerial photos, or a replay of recorded real pictures. No hardware has flown. Sources: the outside survey of Dec 24, the list "What is still left before real flight" of Dec 26 (both made for the owner), and `results/loop/BOARD.md`, which the loop rewrites from the stored flights.

## Against industry and research

| System | How shown | Accuracy | Position available | Says how wrong it can be? |
|---|---|---|---|---|
| **Ours**, India, ordinary day | simulation, 100 m, 68 practice flights | error while trusted: Phayeng, unseen, median 5.7 m, largest 8.1 m | trusted 47.2 % of the time (30.0 % before the second way in was opened on Dec 28); Phayeng 10.7 % (flown without it) | yes: 0 dangerous outputs in all of them; planted faults published |
| NGPS, Jul 2026 | real flights, 60 to 150 m | 2.94 m RMSE | 78 to 92 % of pictures matched (ours in India: 34 to 40 %) | no |
| GeoAnchor, Dec 2026 | replay of real survey flights, 406 to 2,572 m | 8 to 25 m median on 7 flights, 53 to 648 m on 3 | 99.7 % on the 7 | partly |
| Matcher with particle filter, 2026 | replay of 9 real flights | 7.4 m RMSE, worst 50.9 m | 100 % (anything under 100 m counts) | no |
| FoundLoc, 2023 | real flights, 50 to 100 m | 19.4 m mean | not given | no |
| Inertial Labs with Vantor, 2025 | real flights in a Cessna | 7 to 35 m a flight | not given | no |
| Palantir on a Red Cat drone, 2025 | real flights, partly simulated denial | about 7 m | not given | no |
| UAV Navigation, 2026 | satellite matching replayed from a real flight | 31 ± 9 m | not given | no |

**Ahead:** nobody else in this list publishes an error bound together with a count of confidently wrong outputs, planted faults and pass marks written before the run.
**Level:** the design, and the error in simulation.
**Behind:** real flights, a flight computer, a camera of our own, night, and above all **how much of the time there is a position we trust**. "Trusted" (error bound under 15 m) is stricter than "matched", but the gap is real on the like-for-like measure too.

## Weaknesses, worst first

| # | Weakness | Measured today | Target | What is being done | State |
|---|---|---|---|---|---|
| 1 | **Too little trusted time.** The matcher has the right place, the gate throws it away | India, since Dec 28 with the second way in: day 47.2 %, hard weather 7.0 %, 13 areas 55.8 % (second photos there mostly made from the first, so kinder than real); before it 30.0, 4.7 and 47.3 % | half of the flight time on an ordinary day over unseen Indian ground | "Near" rule (`results/near`): +3.7 points on Indian day flights, but two safety marks missed at the second and last try, **closed**. Second way in where the ground does not repeat: **in use since Dec 28 by the owner's decision**, three marks missed and listed in `results/second_door/PASS_MARKS.md`. Hard weather stays the weak point | in use; hard weather open |
| 2 | **No way back** after drifting far off | 23.1 % of the time in hard weather is spent outside the search window | back within 1.5 km of good ground, never at a wrong place | way back, third and last try (`results/recovery/THIRD.md`): seven of nine marks met, back in 16 of 20, more dangerous outputs in one kind of attack | not in use; the owner decides |
| 3 | **Motion sensing was a formula** in our simulator, too kind and too simple | 36 practice flights with the real thing: 0 hazardous, 0 misleading, 0 of 2,401 matches over 10 m off; trusted 18.0 % by day, 5.5 % in monsoon; motion sensing lost 9.3 % of the time in monsoon, 12.5 % in winter fog (`results/india_live/practice.md`) | the real thing from the same pictures, honest losses | odometry computed from the rendered pictures (`sim/s0/pic_odo.py`), four Indian seasons | practice done, judged run to come. Camera joined with gyro and accelerometer (2026-12-28, 36 practice flights, `results/motion/practice.md`): no gain in normal flight (9.6 and 9.5 % trusted), four marks missed, not used; over an outage the way is off by 1.0, 3.5 and 11.6 m (median in hard weather, after 4, 10 and 20 s) and it says so |
| 4 | **Slow, creeping wrong matches** (attack) | 72 % of all dangerous outputs under attack on 780 US flights come from three creeps | half | round 17: under the seven attacks it cuts dangerous outputs by 71 % on US flights and by 26 to 44 % on the three Indian sets, 0 / 0 without attack, trusted time -0.1 to -0.5 points. The mark asked for half in each set, so it is missed over India (`results/near/ROUND18_MARKS.md`) | in use since Dec 27, owner's decision |
| 5 | **Map off by an unknown amount** | the bound is up to 12.6 m, then nothing is trusted | bound under 6 m wherever three dates agree | moving the map: trusted time three times higher at such places, 0 / 0, but one mark missed by 2 % (`results/mapcheck/AGREE_MARKS.md`). Straightening the Phayeng map with Sentinel-2: mark missed, 3.7 to 4.3 m left instead of 2 m (`results/india_sets/PHAYENG_STRAIGHT_MARKS.md`) | owner's choice, or again after 4 |
| 6 | **Silent errors of the motion sensing** (moving water, crops) | wrong and trusted from 0.8 m/s for 30 s on | none | the proposed window over signed corrections is the same as the "pull" of Dec 25: it cost more trusted time than it was worth, not repeated. Next idea: a second, independent speed (airspeed, or the matches themselves) | open |
| 7 | **Seasons.** Crops, floods and harvest between map and flight | not measured with real pictures | known loss per season | needs Sentinel-2 scenes of two seasons (download, owner's yes) | waiting |
| 8 | **Truth from another photo,** not from the ground | product error about 17 m at 90 % (NASA) | 4 to 5 surveyed points at the first test site | owner, with the first field day | waiting |
| 11 | **Whole missions** from an uploaded plan, take-off to landing without GNSS | two trial flights in clear air: at most 4.0 and 7.3 m from the route, landed 2.0 and 3.7 m off; on motion sensing alone 25 and 32 m, 27 and 37 m (`results/mission/FIRST_MISSION.md`); six in weather with today's version: 4.0 to 8.1 m from the route, landed 1.6 to 11.2 m off, trusted 75 to 85 % by day and 42 to 70 % in hard weather, 0 / 0 (`results/mission/WEATHER_TRIAL.md`) | 0 dangerous outputs, landing within 10 m in 9 of 10, in weather, over other terrain | start test, then about 296 judged flights | started |
| 9 | **No hardware** | technology readiness 3, parts at 4 | a logging-only flight on the small quadcopter | parts list and test plan in the company session | waiting |
| 10 | Night, dust, vibration of the gyro, rolling shutter in wind | not covered | measured one by one | dusk is in the new seasons; vibration from a bench log | started |

## How the loop works

1. `python loop.py collect` reads every stored practice flight, names a cause for every second without a trusted position and ranks them. Failures and worst flights are kept for good in `results/loop/regressions.json`.
2. The top cause gets **one** change, with marks written and committed before the judged run, at most two tries.
3. `python loop.py check` flies all kept flights through the changed filter. Nothing kept may get less safe.
4. New flights on new ground feed step 1 again. Finals and sealed sites are never read.

First turn of the loop, Dec 26: cause 1 led to the "near" rule. It gave more trusted time and was dropped all the same, because it confirmed errors the filter already had. The lesson for the next turn: new trust needs a witness that does not depend on the position it confirms.
