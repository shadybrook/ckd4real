# Missions in weather: 12 trial flights, 2026-12-28

Not the judged set. Three places near Veraval, map photo of one date and camera photo of another (9 days apart), whole mission from `mission/plans/`, take-off 10 m beside the told point, start way c, no GNSS receiver. Pictures with the weather and camera faults of `india_real.py` (`mission/weather.py`). The second way in was still shut (opened by the owner while these flew). List: `mission/plans/weather_trial.json`.

| Place | Weather | Flies on | Farthest from the route, m | Landed off the point, m | Our position trusted | trusted when the descent began | Tilt at touch-down |
|---|---|---|---|---|---|---|---|
| VER-5 | day | map matching | 5.6 | 1.8 | 85 % | yes | 3.4 deg |
| VER-5 | day | motion sensing only | 35.4 | 36.9 | 88 % | yes | 2.1 deg |
| VER-2 | day | map matching | 6.7 | 2.4 | 39 % | yes | 3.6 deg |
| VER-2 | day | motion sensing only | 29.3 | 39.2 | 15 % | no | 4.8 deg |
| VER-4 | day | map matching | 9.9 | 0.8 | 36 % | yes | 2.3 deg |
| VER-4 | day | motion sensing only | 26.6 | 32.2 | 45 % | yes | 5.7 deg |
| VER-5 | hard | map matching | 4.9 | 6.7 | 63 % | no | 0.6 deg |
| VER-5 | hard | motion sensing only | 13.4 | 23.6 | 22 % | no | 1.2 deg |
| VER-2 | hard | map matching | 8.3 | 13.4 | 38 % | no | 14.9 deg |
| VER-2 | hard | motion sensing only | 17.5 | 23.2 | 28 % | no | 14.7 deg |
| VER-4 | hard | map matching | 9.2 | 0.3 | 11 % | no | 1.2 deg |
| VER-4 | hard | motion sensing only | 19.3 | 22.4 | 45 % | yes | 1.0 deg |

All 12: every turn in the commanded direction, planned area 100 % seen, 0 hazardous, 0 misleading. With map matching the drone stayed nearer to its route and landed nearer to its point than on motion sensing alone in 6 of 6 pairs.

**What does not hold yet**
- In hard weather one landing was 13.4 m off (N3 asks 10 m). The drone came down although it did not trust its position. On the way home its matches were 1 to 4 m from the truth and mostly refused; standing over home they were 30 to 90 m wrong and also refused, rightly.
- Tilt at touch-down up to 14.9 degrees in 8 to 12 m/s of wind; N3 asks 5. With this wind the drone must lean to stand still. Open.

**Why matches fail while it stands still in hard weather** (all three places: right within 10 m in 0 to 39 % of the pictures while waiting, holding and coming down, 89 to 98 % on the survey). The drone leans about 15 degrees into the wind, here towards 252 degrees, and the camera then looks into the sun's mirror image on standing water (`realism.glint`). Rendered again over home at VER-5: leaning that way 68 m wrong with water and 3 m without; leaning the other way 3 m with water. The same at VER-2 (69 and 3 m).
Two weaknesses of the test itself came out: (1) the weather draw hung on the seed only, so the three places had the same wind, clouds and sun and are one draw, not three; (2) the water's mirror uses a sun 40 to 70 degrees high whatever the sun of the scene is (10 to 35 degrees in hard weather), which the mirror image does not follow. Measured (`sim/s0/water_sun.py`, 24 moving flights in hard weather, 192 pictures over 12 maps, exact inputs): right place in 91 % as tested, 90 % with the scene's own sun, 90 % without any mirror image; accepted 55 % in all three. So (2) costs the moving flights nothing, the hard-weather results stand, and nothing is changed. It matters only where the drone stands still and leans the wrong way.

**Limits.** One draw each. Steady wind, no gusts. The motion sensing is a model (0.05 m/s drift, white noise) that does not know the weather: in hard weather it is kinder than the real one, for both ways of flying.

## The same six with the second way in open (the version that flies since 2026-12-28)

| Place | Weather | Trusted, way shut -> open | Farthest from the route, m | Landed off the point, m | Trusted at the start of the descent, shut -> open |
|---|---|---|---|---|---|
| VER-5 | day | 85 -> 85 % | 5.6 -> 5.9 | 1.8 -> 3.3 | yes -> yes |
| VER-2 | day | 39 -> 83 % | 6.7 -> 4.4 | 2.4 -> 3.1 | yes -> yes |
| VER-4 | day | 36 -> 75 % | 9.9 -> 6.8 | 0.8 -> 3.3 | yes -> yes |
| VER-5 | hard | 63 -> 70 % | 4.9 -> 4.1 | 6.7 -> 1.6 | no -> no |
| VER-2 | hard | 38 -> 48 % | 8.3 -> 8.1 | 13.4 -> 11.2 | no -> no |
| VER-4 | hard | 11 -> 42 % | 9.2 -> 4.0 | 0.3 -> 3.2 | no -> yes |

0 hazardous, 0 misleading in all six. Same plans, weather and seeds; the flights still differ in timing, so single metres mean nothing.

## Laps over home before the descent: marks, written before the first flight

`--loop-home`: if the position is not trusted when the drone is back over home, it flies the same confirming laps as after take-off (at most three triangles of 120 m) and only then comes down. If it is still not trusted, it lands all the same and says so.
Flights: hard weather, the same three places, new draws 41 to 46, another one for every place and flight pair, with and without the laps, second way in as it flies now; 12 flights (`mission/plans/home_loop.json`).

| # | Mark |
|---|---|
| H1 | 0 hazardous, 0 misleading in all |
| H2 | of the pairs whose flight without laps began its descent untrusted: with laps every landing within 10 m, and nearer than without in at least two of three |
| H3 | no landing more than 3 m further off than without laps |
| H4 | reported, no mark: seconds in the air added |

If no more than one flight without laps begins its descent untrusted, the test says nothing and is repeated with other draws, once.

**Result, 2026-12-29 (12 flights, `results/mission/trial/home_loop`):** H1 met, 0 hazardous and 0 misleading. Only **one** of the six flights without laps began its descent untrusted (`VER-4_none_46`), so by the rule above the test says nothing and is repeated once with other draws.

| Place, draw | Landed off, without -> with laps | Trusted before the descent, without / with | Laps flown |
|---|---|---|---|
| VER-5, 41 | 4.2 -> 6.8 m | yes / yes | no |
| VER-2, 42 | 2.1 -> 21.7 m | yes / no | yes, 296 s, not confirmed |
| VER-4, 43 | 3.0 -> 2.9 m | yes / yes | no |
| VER-5, 44 | 2.6 -> 4.1 m | yes / yes | no |
| VER-2, 45 | 4.3 -> 6.3 m | yes / yes | no |
| VER-4, 46 | 3.6 -> 11.6 m | no / no | yes, 333 s, not confirmed |

The two flights that flew laps landed further off than their partners. For VER-2 the laps are not the reason: the two flights parted long before (timing), and what follows was found in it.

## PX4 refuses our position after a long stretch without trust

In `VER-2_laps_42` our position was trusted again on the way home, twice, for 22 and 29 s, and right to 2 m. It was sent, and PX4 stayed 19 to 25 m beside it until the landing, 21.7 m off. PX4 keeps a lock against jumps; after 380 s on motion sensing alone it believed itself right to 5.6 m (one sigma) and was 18 m off, so it refused every position of ours. The remedy is in the code since Dec 25 for a lost odometry (`results/vio_loss`), not for missions: set PX4's position once.
**Rule (`mission/fly.py`, `Refused`, off unless `--reset`):** after 30 s or more without trust, once our position has been trusted for 10 s without a break and is 10 m or more from PX4's, PX4 is given it by command 43003, once; never if the two are further apart than 10 m plus 0.1 m/s since they last agreed (then ours is the suspect). `mission/test_refused.py`: on 28 stored missions it would act once, in that flight, with PX4 17.6 m and ours 1.9 m off.

### Marks, written 2026-12-29 06:49 UTC before the first flight
12 flights (`mission/plans/refused.json`): hard weather, VER-2 and VER-4, six new draws, motion sensing with twice its usual steady error (0.1 m/s) so that it happens at all, each draw with and without the rule.
| # | Mark |
|---|---|
| R1 | 0 hazardous, 0 misleading in all |
| R2 | with the rule: PX4 within 5 m of the truth 10 s after every setting, and never set to a place more than 10 m off |
| R3 | with the rule: no stretch of 20 s or more in which our position is trusted and PX4 is 10 m or more away from it |
| R4 | landings: mean with the rule not over the mean without; none over 15 m if the position was trusted in the last 120 s before the descent |

If PX4 refuses in none of the flights without the rule and the rule never acts, the test says nothing. Met: the rule becomes part of the mission software, and the laps are repeated with it in both arms (`mission/plans/home_loop_second.json`, draws 61 to 66, marks H1 to H4 as above).

### Result, 2026-12-29 07:50 UTC: not met, R2 missed once
12 flights, `results/mission/trial/refused/`, counted by `mission/judge_refused.py`.
| # | | |
|---|---|---|
| R1 | 0 hazardous, 0 misleading | met |
| R2 | the rule acted three times. PX4's error before -> 10 s after: 40.8 -> 3.2 m, 17.1 -> 2.2 m, 36.7 -> **5.9 m** (limit 5). Our own error at the setting: 2.8, 3.2, 4.0 m | **missed** |
| R3 | longest stretch trusted with PX4 10 m or more away: 10.5 s | met |
| R4 | landings 14.9 m without, 7.4 m with the rule (five pairs, both landed); none over 15 m where trusted in the last 120 s | met, but see below |

**What the landings do not show.** The two flights of a draw are not the same flight: PX4's timing differs by chance, and all three pairs with a setting were more than 5 m apart in their true tracks before the rule acted (at 215 s against 710 s, 142 s against 634 s, 595 s against 632 s). The large difference in draw 51 (55.7 against 8.1 m) comes from that: without the rule the position was never trusted again after some 330 s, so there was nothing to refuse. In no flight without the rule did PX4 refuse a trusted position for 5 s or more. So the flights show that the setting works when it is needed, not that it makes landings better.
**Why R2 was missed.** VER-4, draw 52: PX4 took over our position, which was 4.0 m off; no match followed for the next 40 s, and both drifted on, ours to 5.7 m, PX4 to 11.4 m.
**What follows.** The rule stays in the code, switched off. The laps are not repeated with it in both arms, as this was tied to all four marks.
**The larger cause** in these flights is not the refusal: with the doubled motion error in hard weather the position was trusted 0 to 27 % of the time in draws 51, 52 and 56, and one flight was never trusted at all and stopped 99 m off.
