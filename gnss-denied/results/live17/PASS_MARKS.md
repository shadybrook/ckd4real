# Round 17 in the closed loop

Marks written 2026-12-24 16:07 UTC, before its first flight in PX4. Dev sites only. Position and used matches are round 15's (`../live14/`); new are the creep test and the memory test, which can only take trust away. A position goes to PX4 only while the system is trusted, so losing trust changes the flight.

| Set | Flights | Compared with |
|---|---|---|
| `live17_s1` | the eight flights of `live14_s1`, no attack, VIO error 0.05 m/s | `live14_s1` (round 15, stored) |
| `live17_fooled` | vertical start, 30 s hold, no confirming loop, so nothing is trusted yet; from the first metre of the survey on every match creeps away at 0.3 m/s for 120 s; four good and four poor sites (8) | `live17_fooled_r12`: the same eight with round 12, flown now |

| # | Mark |
|---|---|
| V1 | `live17_s1`: 0 hazardous, 0 misleading. One hazardous output stops the campaign |
| V2 | `live17_s1`: within 15 m in hold and survey in 8 of 8; trusted at most 1 point less than the stored flights |
| V3 | `live17_fooled`: at most half of round 12's hazardous outputs in sum, and in no flight more. If round 12 has none, the attack proves nothing and is reported so |
| V4 | 99 % of frames within 0.5 s, on one core of this machine |

**Known beforehand:** the attack changes the single match only. The strips made in flight stay right, unlike in the exam since Dec 24, which helps round 17 a little. The survey is flown at 4 m/s, the exam at 10. One try; a miss is reported, nothing is tuned on these flights.

## Interim (16:48 UTC): V1 and V2 met, V3 not judged yet

| # | Result | |
|---|---|---|
| V1 | `live17_s1`, 8 flights without attack: 0 hazardous, 0 misleading | met |
| V2 | within 15 m in 8 of 8 (farthest 4.9 m), trusted 100.0 % (stored flights 100.0 %); neither new test raised the level in any frame | met |
| V3 | 4 of 8 flights with round 17 done, round 12's eight not flown yet. So far with round 17: `west_texas` 4 hazardous and 4 misleading outputs, `amboy` 42 misleading, `garden_city` and `kelso_mixed` none | open |
| V4 | 99 % of frames within 0.34 s in the slowest of the 12 flights so far | met so far |
