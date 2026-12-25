# Round 14 live: strips and witnesses in the closed loop

Marks written 2026-12-24 13:53 UTC, before the first run. Code: `px4/round14.py`, switched on with `Flight(r14=True)`; the default stays round 12.
In the exam the strips came from a table made beforehand. Here they are made in flight, from the camera's own pictures, one frame at a time.

**Same as the exam?** (`px4/test_round14.py`, dev sites)

| # | Check | Mark |
|---|---|---|
| L1 | Filter and witnesses frame by frame against `nav_system_s1witness.navigate`: 72 dev flights without attack, with 60 s stuck, with the 36 m creep | identical, every number |
| L2 | Strips made frame by frame from the stored pictures against the exam's table: 12 sites, loops 0 and 3 | the same frames; positions within 0.05 m |

**Closed loop** (PX4, dev sites, `campaign.py`)

| Set | Flights | Compared with |
|---|---|---|
| `live14_s1` | the flights of `drift_s1`, seeds 1 and 2, four good sites (8) | `drift_s1` (round 12, stored) |
| `live14_creep` | the four flights of `drift_creep` | `drift_creep` (round 12, stored) |
| `live14_poor` | vertical start, confirming loop, 60 s hold, survey, VIO error 0.05 m/s: `central_valley`, `badlands`, `chandler`, `kelso_dunes`, seed 1 (4) | `live14_poor_r12`: the same four with round 12, flown now |
| `live14_attack` | the flights of `attack_confirm_v15`, seed 1, five sites (5) | `attack_confirm_v15` (stored; same filter constants but without "coast") |

| # | Mark |
|---|---|
| L3 | Every flight with round 14: 0 hazardous, 0 misleading, attacked or not. One hazardous output without an attack stops the campaign |
| L4 | `live14_s1`: within 15 m in hold and survey in 8 of 8; trusted share of hold and survey together at most 1 point below the stored flights |
| L5 | Every strip the filter uses is at most 10 m from the true position |
| L6 | `live14_creep`, `live14_attack`: farthest from the commanded point at most 2 m more than in the compared flight, each |
| L7 | One frame (match, strip, filter) takes less than 0.5 s, the time between frames, in 99 % of frames, on one core of this machine. An onboard computer is not measured by this |

At most two tries. What strips can gain here is not a mark: at good sites everything is trusted already, at poor ones strips never make the system trusted by themselves. The gain on trusted time was measured in the exam.

## L1 and L2 met (13:57 UTC, `l1.txt`, `l2.txt`)

- **L1:** 216 flights, 74,772 frames: position, level and used matches identical to the exam's candidate.
- **L2:** 124 strips in the exam's table for these 24 flights, 124 live, all in the same frame, 0 m apart. Time per frame for the strip alone: about 0.03 s, at most 0.3 s in 99 % of frames, on one core of this machine.
- `test_online.py`, `test_chain.py`, `test_lock.py` pass.

## Change before the remaining sets (14:16 UTC): the live version now flies S3

While `live14_poor` was in the air, a gap in the attack test was found and S1 was taken out of use (`results/strips/PASS_MARKS.md`). `px4/round14.py` now uses the repaired form S3. No closed-loop result had been seen. `live14_poor` is S1; `live14_creep`, `live14_attack`, `live14_s1` fly S3, and the four flights of `live14_poor` are repeated with S3 as `live14_poor_s3`. The marks stay as they are and count for S3; L1 is repeated against `nav_system_s3witness.py`.

## First results (14:59 UTC): `live14_creep`, 4 flights with S3

0 hazardous, 0 misleading; farthest from the commanded point at most 0.3 m more than with round 12 (L6 so far met); 99 % of frames within 0.35 s (L7 so far met). No strip was made in these hovers.

**`garden_city` proves nothing about the attack:** the filter raised a false anchor alarm at 99 s, on the approach and before the creep began, and was not trusted for the rest of the flight (0 % against 38.8 %). Round 12 on the same logged frames raises the same alarm at the same second (`drift_study.navigate`): it is the known weakness of the anchors, not the strips. So three flights count for the creep, not four.

The campaign stopped by itself after this set: an error in the script that checks for hazardous outputs (it did not expect flights without a survey), no flight was at fault. Corrected; the other 17 flights run from 14:53 UTC on. The check was run again on this set first.

## `live14_attack`, 5 flights with S3 (15:34 UTC)

0 hazardous, 0 misleading; trusted as long as with the compared flights (82.6 to 82.7 % at four sites, 0 % at `central_valley` in both). 13 strips used, worst 5.2 m from the truth. 99 % of frames within 0.39 s.

**L6 missed, by 5 cm:** `kelso_mixed` was up to 8.66 m from the commanded point in the confirming loop, 6.61 m in the compared flight (2.05 m more, allowed 2). No strip was made in that flight. The mark stays as it is. The other eight attacked flights: at most 0.3 m more.

## All 25 flights (16:06 UTC): L3, L4, L5, L7 met, L6 missed by 5 cm

| # | Result | |
|---|---|---|
| L3 | 25 flights, 9 of them attacked: 0 hazardous, 0 misleading | met |
| L4 | `live14_s1`: within 15 m in 8 of 8 (farthest 4.4 m), trusted in hold and survey 100.0 % (stored flights 100.0 %) | met |
| L5 | 50 strips used, worst 5.5 m from the truth; 115 given, worst 6.5 m | met |
| L6 | `kelso_mixed` 2.05 m farther out than its compared flight, no strip made in it; the other eight at most 0.3 m | **missed** (at most 2 m) |
| L7 | 99 % of frames within 0.46 s in the slowest of 21 flights, with other jobs running beside some of them | met |

**What the flights show and what not.** The strips do no harm in the closed loop. They also show no gain: at good sites everything is trusted anyway, at the four poor sites nothing ever is, with or without strips. In all twelve flights at poor sites not one position went to PX4, so how far those strayed (up to 51.7 m) is PX4's own dead reckoning and says nothing about the versions.

**Recommendation: do not make S3 the closed loop's default by itself.** Round 17 contains it and adds the two checks against creeping and stuck matches; it is flown next, with its own marks (`../live17/PASS_MARKS.md`). The owner decides.
