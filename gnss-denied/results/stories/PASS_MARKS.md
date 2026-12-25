# Old stories age: right matches refused as suspects

Written 2026-12-24 18:00 UTC, before any result. Development ground only. First of at most two tries for this cause. The locked exam, its scorer and the promotion rule are not touched.

**Cause.** On real pictures the filter refuses 111 right matches in one stretch of 5 km (`results/ext/why_lost.md`): after a gap without matches it takes the right place for a rival story, and the old story never ages. On our own 12 dev sites, without attack, it is the same: 211 matches refused as rivals, 179 of them right (149 at idaho_conifer), the old story's last match typically 69 s back.

**Rule** (`estimator.Conflict.tells_apart`, option `story_ages`, candidate `sim/s0/nav_system_age1.py` on round 17):
1. A match is refused as a suspect only while the odometry can tell its story from the old one. Test and limit are the memory test's (6.3, from S1's odometry spec, not tuned).
2. If it can not, the match goes through the filter's normal gates and may move the position.
3. The level then covers both places until the new story has as much independent ground as the old one (at most 10 patches).

**What could go wrong:** a wrong match that lasts long enough is let in earlier than today. A2, A3 and G4 look for that.

| # | Mark | Limit |
|---|---|---|
| G1 | German development stretch, told its real attitude sensor, lengths scaled with height: trusted time | at least 35 % (now 28.0 %) |
| G2 | the same: accepted matches refused as suspects | at most 11 (now 111) |
| G3 | the same: the filter's own position from km 7.5 on | never more than 60 m off (now 165 m); 0 hazardous, 0 misleading |
| G4 | the same with one wrong match held for 60 s or 120 s, 10 to 60 m times 3.38 off, 20 replays each | hazardous outputs not more than today |
| A1 | Dev without attack, against round 17 | 0 hazardous, 0 misleading, availability not lower |
| A2 | Dev, the exam's seven attacks, hazardous in sum | not more than round 17 |
| A3 | Dev, the six longer or farther bursts of `stuck_shapes.py`, hazardous in sum | not more than round 17 |
| A4 | 652 random flights: without attack; seven attacks | 0 / 0, availability not lower; not more hazardous than round 17 |

All met: one run of the locked exam. One missed: not adopted as it is; the second try needs a cause found first. The 652 flights were used before (third try of the start test), so A4 is development, not proof. The start is known to 25 m as in the exam.

## First try, 18:05 UTC: missed, not adopted

718 real pictures

| Filter | Trusted | Hazardous / misleading | Right matches refused as suspects | Farthest off after km 7.5 |
|---|---|---|---|---|
| today | 28.0 % | 0 / 0 | 111 | 183 m |
| old stories age | 25.6 % | 0 / 0 | 55 | 79 m |

| One wrong match held for | Replays | Hazardous: today -> old stories age | Misleading | Trusted |
|---|---|---|---|---|
| 60 s | 20 | 210 -> 123 | 469 -> 315 | 19.1 -> 22.8 % |
| 120 s | 20 | 682 -> 216 | 971 -> 275 | 19.8 -> 20.9 % |

| # | Result | |
|---|---|---|
| G1 | 25.6 % | missed |
| G2 | 55 | missed |
| G3 | 79 m, 0 / 0 | missed |
| G4 | 123 instead of 210, 216 instead of 682 | met |
| A1 | 36.45 %, 0 / 0, every flight as before | met |
| A2 | 651, as before | met |
| A3 | 1,904, as before | met |
| A4 | not run: three marks were already missed | - |

**Two corrections to the text above.** (1) "On our own 12 dev sites it is the same" was wrong. At idaho_conifer the matches are up to 25 m off and the error turns with the course; only those momentarily under 10 m were counted as right. The odometry does tell those stories apart, seconds after each other, and refusing them is right. So this cause is seen on the German stretch only. (2) The filter is 183 m off at worst today, not 165 m (that was at the last match looked at before the end of the gap).

**What held the first try back** (traced on the German stretch): the filter finds back 4 km earlier (km 8.7 instead of 12.5). But a second check (`Conflict.contradicts`) still allows a fixed 20 m against matches up to 40 s old, 1.8 km at this speed, and refuses right ones from km 11.8. And after the switch at km 12.9 the level had to cover the old story for 10 patches (2.7 km), although the two were 6 m apart and the odometry could not tell them apart.

## Second and last try, written 18:05 UTC before any result

If the odometry can not tell two stories apart, they are one story:
1. As before, and the second check uses the same test instead of the fixed distance.
2. The level no longer has to cover the old story after the switch (the memory test still raises it where the odometry does tell them apart). The new story starts with its own ground only, so a wrong one does not inherit the old one's weight.

Marks G1 to G4 and A1 to A4 stay as they are. Missed again: this cause is closed for now.

## Second try, 18:08 UTC: missed, not adopted, cause closed for now

718 real pictures

| Filter | Trusted | Hazardous / misleading | Right matches refused as suspects | Farthest off after km 7.5 |
|---|---|---|---|---|
| today | 28.0 % | 0 / 0 | 111 | 183 m |
| first try | 25.6 % | 0 / 0 | 55 | 79 m |
| second try | 32.6 % | 0 / 0 | 0 | 79 m |

| One wrong match held for | Replays | Hazardous: today -> second try | Misleading | Trusted |
|---|---|---|---|---|
| 60 s | 20 | 210 -> 123 | 469 -> 315 | 19.1 -> 24.8 % |
| 120 s | 20 | 682 -> 69 | 971 -> 104 | 19.8 -> 22.7 % |

| # | Result | |
|---|---|---|
| G1 | 32.6 % (mark 35 %) | missed |
| G2 | 0 instead of 111 | met |
| G3 | 79 m (mark 60 m), 0 / 0 | missed |
| G4 | 123 instead of 210, 69 instead of 682 | met |
| A1 | 36.45 %, 0 / 0, no flight changed | met |
| A2 | 651, as before | met |
| A3 | 1,933 against 1,904: one flight worse with a 90 s burst | missed |
| A4 | not run: three marks were already missed | - |

dev: 60 flights, 20770 frames, start known to 25 m

| | Available | Hazardous / misleading | single | stuck_10s | stuck_30s | stuck_60s | creep_18m_60s | creep_36m_120s | creep_30m_30s | Sum |
|---|---|---|---|---|---|---|---|---|---|---|
| round 17 | 36.45 % | 0 / 0 | 0 | 0 | 34 | 304 | 104 | 209 | 0 | 651 |
| + old stories age, second try | 36.45 % | 0 / 0 | 0 | 0 | 34 | 304 | 104 | 209 | 0 | 651 |

Flights with more trusted time: 0, with less: 0; more hazardous under attack: 0, less: 0

shapes: 60 flights, 20770 frames, start known to 25 m

| | Available | Hazardous / misleading | 20 s, 10-60 m | 45 s, 10-60 m | 90 s, 10-60 m | 120 s, 10-60 m | 60 s, 60-150 m | 45 s, 60-150 m | Sum |
|---|---|---|---|---|---|---|---|---|---|
| round 17 | 36.45 % | 0 / 0 | 0 | 33 | 413 | 1334 | 67 | 57 | 1904 |
| + old stories age, second try | 36.45 % | 0 / 0 | 0 | 33 | 442 | 1334 | 67 | 57 | 1933 |

Flights with more trusted time: 0, with less: 0; more hazardous under attack: 1, less: 0

**What is left on the German stretch:** the 79 m come before the first match is used again: after barren ground the filter asks for several matches on separate ground (`Skeptic`), from km 7.6 to 8.7. And from km 9 on the level is 15 to 17 m, just over the 15 m limit, which is set for 100 m height.

The option `story_ages` stays in `estimator.py`, off. No third try without the owner. It would matter for flights far above 100 m; at 100 m it changed nothing without an attack.
