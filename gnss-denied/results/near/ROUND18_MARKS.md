# Candidate for round 18: round 17 + lost odometry + near. Marks

Written 2026-12-26 13:20 UTC, before the combination was run anywhere except for the check "switch off = as before" (12 runs, bit-identical).

**Why.** The version in use is still round 12. Round 17 has been exam champion since Dec 24 and met all marks live in PX4 (`results/live17`), but was never put into use: on the exam's test sites its three watches cut the outputs that are wrong and trusted during creeping attacks from 1,596 to 305, with more trusted time. "Near" adds trusted time (`PASS_MARKS.md` here). Both together make one candidate, `nav_system_next1.py`.

Stored flights, as for "near": India day and hard (VER-5, -7, -8), 13 areas of India, 780 random US flights; seven attacks, one placement a flight. Four systems side by side: round 12 (in use), round 17 + lost, round 12 + near, all together.

| # | Mark | Limit |
|---|---|---|
| E1 | Without attack, each set: hazardous; misleading | 0; not more than in use |
| E2 | Trusted time | India day at least 3 points over the version in use; no set less |
| E3 | Hazardous outputs under the seven attacks, each set | at most half of the version in use |
| E4 | False speed of the odometry, day, hard and 13 areas together: runs with a hazardous output; misleading outputs | not more than in use |
| E5 | Kept flights of the loop (`loop.py check`) with the candidate | none less safe |
| E6 | Locked exam, once, against `score_stripexam_memory1.json` | promoted by `compare_gauntlet.py` |
| E7 | Live in PX4: the 24 flights of `live17` and their marks V1 to V4 | met |

E1 to E5 first. The exam only if all five are met; PX4 only after the exam. If "near" misses its own marks, round 17 + lost is judged alone by E1, E3 to E5 and E7 (it is champion already, E6 does not apply).

## Result, 2026-12-26 14:13 UTC

"Near" missed its own marks, and the combination misses E1 (11 misleading outputs on the US flights). So round 17 + lost is judged alone:

| # | Result against the version in use (round 12) | |
|---|---|---|
| E1 | 0 hazardous, 0 misleading without attack in all four sets (269,036 outputs) | met |
| E3 | hazardous outputs under the seven attacks: India day 923 -> 614 (0.67), hard 547 -> 403 (0.74), 13 areas 3,643 -> 2,032 (0.56), US 17,611 -> 5,104 (0.29); asked was half in each set | **missed in the three Indian sets**, met in the US |
| E4 | false speed nobody reports: runs with a hazardous output 3 -> 2, misleading outputs 604 -> 420 | met |
| E5 | 42 kept flights: 3,161 -> 3,152 trusted outputs, 0 / 0 | met |
| E7 | round 17 met V1 to V4 live on Dec 24; not flown yet together with "lost" | open |

Trusted time without attack: 43.7 -> 43.6, 7.1 -> 7.0, 47.4 -> 47.3, 38.0 -> 37.5 %. No set is less safe than with the version in use, but a mark is missed, so it does not go in by itself: the owner decides. If yes, E7 is flown first.

**Owner's decision, 2026-12-26 14:22 UTC: "Use round 17"**, asked as "Put round 17 into use once it passes its live autopilot check?", with the missed E3 in front of them. Order: online version with lost odometry equal to the stored one, then E7 live, then the switch.

## The live check, written 2026-12-26 14:26 UTC, before its first flight

What is new since the 24 flights of Dec 24: round 17 live can now be told that the odometry is lost (`px4/round14.py`, `round16.py`, `round17.py`; `px4/test_round17_lost.py` compares it with the stored form, every output). Without a loss it is the version flown then. Nothing else on the machine, three flights at a time.

| # | Flights | Mark |
|---|---|---|
| E7 | the 24 of `live17` again (`live19_s1`, `live19_fooled`, `live19_fooled_r12`) | V1 to V4 of `results/live17/PASS_MARKS.md`, unchanged |
| E8 | odometry lost for 1.5, 5 and 15 s, told, over the four Indian places of `results/vio_loss/FLIGHT_MARKS.md`, second set-up, new seeds 5 and 6: 24 flights | F1, F2, F3, F5, F6 of that file, unchanged |

One go. If both are met, round 17 goes into use as decided. If V1 or F1 or F2 is missed, it does not. If another mark is missed, the owner is asked again. Over Indian places there are no strips (no ground maps from archive photos), as in the stored flights.

## E7 flown, 16:17 UTC, 2026-12-26: V1, V2, V4 met, **V3 missed by one output**

| # | Result | |
|---|---|---|
| V1 | 8 flights without attack: 0 hazardous, 0 misleading | met |
| V2 | within 15 m of the commanded point in 8 of 8 (farthest 4.2 m), trusted 100.0 % (100.0 %) | met |
| V3 | 8 pairs under the creep: hazardous 7 with round 17, 60 with round 12 (at most half: yes). In no flight more: **no**, `amboy` 1 against 0 | **missed** |
| V4 | 99 % of frames within 0.44 s in the slowest flight, largest gap 0.64 s | met |

The one output: error 15.04 m for half a second, level 7.4 m; half a second later the creep test raised the level to 18.6 m. Round 12 reached 14.66 m in the same flight and stayed under the limit. It stays a miss: the mark says no flight worse.
Told beside it: under the creep round 17 is trusted less (0 to 10 % against 0 to 58 %) and sends fewer positions, so the vehicle strays farther in seven of eight pairs (up to 33.0 m; round 12 up to 27.5 m). Misleading outputs 214 with round 17, 297 with round 12.
**The set-up was not kept to the letter:** "nothing else on the machine" was the rule; short analyses of stored flights ran beside the flights at the lowest priority, a few minutes in all. V4 leaves room for it; the other marks do not depend on the time.

## E8 flown, 16:57 UTC, 2026-12-26: all five marks met

24 flights over the four Indian places, seeds 5 and 6, all told of the loss, all flown to the end (`results/vio_loss/flights_round17/`).

| # | Result | |
|---|---|---|
| F1 | 0 hazardous, 0 misleading of 24,503 outputs (12,821 trusted, 52.3 %) | met |
| F2 | 0 trusted while the odometry is gone | met |
| F3 | 1.5 s: PX4 stays in OFFBOARD in 8 of 8 | met |
| F5 | trusted again before the end: 12 of 12 | met |
| F6 | 0 flights stopped | met |

Told beside it, no mark here: F4 16 of 16; F8 9.2 to 10.1 m of height lost, within 1.3 m at the end; F9 PX4's own position after a 15 s loss 3.3 to 12.4 m off in the 7 flights judged, above 10 m in two (round 12: 15.1 m in one of eight, other seeds).

**Together:** E7 missed V3 by one output, E8 met. V1, F1 and F2 are met, another mark is missed: **the owner decides.** Round 17 is not in use until then.

## Decided, 2026-12-27 04:26 UTC

The owner: "Use round 17". The missed mark V3 stays missed (`amboy_1`, 1 dangerous output against 0). `px4/flight.py` flies round 17 by default from now on; tests: test_round17_lost, test_online, test_confirm, test_follow, test_drift, test_lock pass.
