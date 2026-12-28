# Heading from the matched picture

Written 2026-12-26, 07:51 UTC, before any run. Simulation over satellite photos, development ground only (Veraval). "Contains Satellogic EarthView data, CC BY 4.0."

**Why.** The heading comes from the compass (error 2 deg, 1 sigma; in the hard level 30 to 60 deg for some seconds). In a bank it moves the picture: 5 deg at 25 to 28 deg of bank make 6 m at 100 m (`second_door/MAPS_APART.md`). A turned picture also fits the map less well. The picture, once matched, shows the turn itself; so far nothing reads it.

## Step 1: what could it bring at most? (`ceiling.py`, no change to the software)
The stored flights of VER-5, VER-7 and VER-8 (28 at day, 28 hard) are flown again with the same draws, but with a heading that is right, compass jumps included, and the filter told so (0.3 deg instead of 2 deg). Compared with the stored flights, second way in use.

**Rule, set before the run:** it is built only if the trusted time grows by at least 1.15 times at day or at least 1.5 times in the hard level. Otherwise the idea is dropped here and only said to be a small effect. No real heading estimate can be better than this.

### Result of step 1 (2026-12-26)
| Level | Flights | Matched | Trusted | times | under 10 m | Hazardous / misleading |
|---|---|---|---|---|---|---|
| day | 28 | 70.4 -> 74.2 % | 54.1 -> 65.7 % | 1.21 (1.15 asked) | 12.0 -> 23.4 % | 0 / 0 |
| hard | 28 | 38.9 -> 47.5 % | 12.4 -> 15.5 % | 1.25 (1.5 asked) | 0.2 -> 1.1 % | 0 / 0 |

Day is enough for the rule, so it is built. These are the most it can bring.

## Step 2: the reading itself (`px4/heading_link.py`, `sim/s0/heading.py`)
After a used match the picture, already laid straight with the believed heading, is compared with the map once more for the turn that is left. The filter keeps its own slow estimate of the compass error; readings with little gain or over the gate are left out. Every constant was set on 1,076 matches of VER-1, VER-2 and VER-4.

**Practice, VER-1 to VER-4, day, 40 flights:** matched 49.9 -> 53.1 %, trusted 43.4 -> 50.2 % (1.16 times), under 10 m 8.2 -> 12.9 %, at a wrong place 3 of 7,078 -> 2 of 7,532, hazardous and misleading 0 / 0. The practice in hard weather was still running when the marks below were written.

## Marks for the judged run, written 09:27 UTC, 2026-12-26
Once, on VER-5, VER-7, VER-8 (28 flights at day, 28 hard, same draws as the stored flights) and on the 13 wide areas. At most two tries; the second only after a cause is found on practice ground.

| # | Measure | Mark |
|---|---|---|
| T1 | Hazardous and misleading outputs, all flights | none more than in the stored flights |
| T2 | Matches at a wrong place (over 10 m), share of all matches, per set | at most 0.05 points above the stored flights |
| T3 | Trusted time at day | at least 1.10 times |
| T4 | Trusted time in the hard level | at least 1.00 times |
| T5 | Trusted time on the 13 areas | at least 1.00 times |

Reported without a mark: under 10 m, largest error while trusted, flights that lose more than 10 points. It is taken into use only if all five are met.

## Before the judged run, 18:00 UTC, 2026-12-28
The run was held back on 2026-12-26 because the second way in asked its rule at a mirrored place. That is repaired, all stored flights were flown again with the repaired rule (`day_second2`, `hard_second2`, `flights_second2`), and they are what the marks compare with. Marks, constants and program are unchanged since 09:27 UTC on 2026-12-26; the practice there still had the faulty rule.
Added, not a mark: VER-5 by day once with the reading switched off (`OFF=1`), to see how much this machine alone changes against the stored flights.
If all five are met, it still has to be joined with round 17 and its watches (the stored flights and this run use the round 12 filter), and be judged there before the drone flies with it.

## Judged, day and hard, 19:00 UTC, 2026-12-28: **T2 missed in hard weather. Not used.** (13 areas stopped, see below)

Control: VER-5 by day with the reading switched off gives the 12 stored flights to the last bit, so the differences below come from the reading.

| # | Measure | Stored -> with the reading | |
|---|---|---|---|
| T1 | hazardous / misleading | day 0 / 0 -> 0 / 0, hard 0 / 0 -> 0 / 0 | met in what was flown |
| T2 | matches over 10 m off | day 0 of 6,693 -> 0 of 7,010; **hard 4 of 5,081 (0.079 %) -> 10 of 5,224 (0.191 %), 0.11 points more, 0.05 allowed** | **MISSED** |
| T3 | trusted by day | 56.0 -> 62.3 %, 1.11 times | met |
| T4 | trusted in hard weather | 10.5 -> 13.2 %, 1.26 times | met |
| T5 | trusted on the 13 areas | | not judged |

Without a mark: under 10 m by day 11.6 -> 19.2 %, hard 0.2 -> 0.1 %; largest error while trusted 7.7 m by day, 7.0 m hard. One flight loses more than 10 points (VER-5_1101_1124_H100d/314521 by day, 75.1 -> 24.9 %), 8 flights by day and 3 in hard weather gain more than 10.
All 14 wrong matches, before and now, are in one flight (VER-7_1023_1124_H100d/381437, 102 to 127 s), 10.0 to 11.0 m off; the drone was lost there (level over 1,300 m) and none was used. That explains the number, it does not excuse it: the mark counts matches, used or not.
A second try is allowed only after a cause is found on practice ground (VER-1, VER-2, VER-4), and needs its marks again.

**The 13 areas were stopped after 2 of them (rayalaseema, bundelkhand; 8 flights, kept in `judged/flights_second2`).** T2 was missed already, so they could not have changed the answer, and the machine was needed. T5 is therefore neither met nor missed.

**Cause of the wrong matches, found on practice ground (VER-1, VER-2, VER-4, stored hard flights):** the height. With the believed height more than 8 m off, 3 of 77 accepted matches lie over 10 m wrong; below 8 m it is 1 of 3,787. The flight with all the wrong matches of the judged run had its height 8 to 9 m off at that time. The reading only finds more matches where the height was wrong already.

**The flight that lost 50 points by day** (VER-5_1101_1124_H100d/314521): at 62 s the place was 0.9 m off and every match right, then the watch against creeping matches (`anchor_alarm`) gave a false alarm, went back to an older place 8 m off, and from then on held all the right matches for suspects, 30 of 30 in every 15 s, to the end of the flight. False alarms of this kind cost 0.8 % of the time by day and 1.1 % in hard weather over all stored flights.
