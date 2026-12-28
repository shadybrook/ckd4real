# TEST L: an hour over the Veraval corridor

24 of 24 flights of 60 minutes at 10 m/s. Marks: results/india_sets/PASS_MARKS.md part 4 (branch gnss-denied). Simulation over satellite photos; no flight in India. "Contains Satellogic EarthView data, CC BY 4.0."

Failures: four per flight (one per quarter) of 10 s or 30 s, odometry frozen (even flights) or carried on (odd), replayed; see long_india.py.

| Height | Failure | Filter | Flights | Trusted % | Trusted and under 10 m, % of trusted | Quarter 2 / 4 % | Hazardous / misleading | Alarms | Trusted again within 1.5 km | Worst / worst trusted m | Not settled |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 100 m | none | round 12 | 12 | 15.9 | 100.0 | 12.5 / 9.8 | 0 / 0 | 8 | 74 of 93, 3 open | 652 / 8.0 | 0 |
| 100 m | none | told | 12 | 15.9 | 100.0 | 12.5 / 9.8 | 0 / 0 | 8 | 74 of 93, 3 open | 652 / 8.0 | 0 |
| 100 m | 10 s | round 12 | 12 | 10.3 | 100.0 | 6.8 / 3.5 | 0 / 108 | - | 51 of 66, 2 open | 593 / 7.5 | 0 |
| 100 m | 10 s | told | 12 | 14.6 | 100.0 | 10.9 / 8.0 | 0 / 0 | - | 68 of 87, 2 open | 652 / 7.5 | 0 |
| 100 m | 30 s | round 12 | 12 | 10.1 | 100.0 | 8.0 / 0.9 | 0 / 1865 | - | 42 of 58, 1 open | 899 / 9.3 | 0 |
| 100 m | 30 s | told | 12 | 14.4 | 100.0 | 11.3 / 6.3 | 0 / 0 | - | 76 of 96, 1 open | 618 / 8.0 | 0 |
| 200 m | none | round 12 | 12 | 0.0 | 100.0 | 0.0 / 0.0 | 0 / 0 | 0 | 0 of 1, 0 open | 487 / 6.2 | 0 |
| 200 m | none | told | 12 | 0.0 | 100.0 | 0.0 / 0.0 | 0 / 0 | 0 | 0 of 1, 0 open | 487 / 6.2 | 0 |
| 200 m | 10 s | round 12 | 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 1029 | - | 0 of 0, 0 open | 643 / 0.0 | 0 |
| 200 m | 10 s | told | 12 | 0.0 | 100.0 | 0.0 / 0.0 | 0 / 0 | - | 0 of 1, 0 open | 486 / 6.2 | 0 |
| 200 m | 30 s | round 12 | 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 2450 | - | 0 of 0, 0 open | 1019 / 0.0 | 0 |
| 200 m | 30 s | told | 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 0 | - | 0 of 0, 0 open | 491 / 0.0 | 0 |

## Marks

| Group | L1 hazardous / misleading 0 | L2 quarter 4 at most 5 points under quarter 2 | L3 trusted again within 1.5 km, 9 in 10 |
|---|---|---|---|
| 100 m, no failure, round 12 | 0 / 0: met | -2.7 points: met | 74 of 93: **missed** |
| 100 m, 10 s failure, round 12 | 0 / 108: **missed** | -3.3 points: met | 51 of 66: **missed** |
| 100 m, 10 s failure, told | 0 / 0: met | -2.9 points: met | 68 of 87: **missed** |
| 100 m, 30 s failure, round 12 | 0 / 1865: **missed** | -7.1 points: **missed** | 42 of 58: **missed** |
| 100 m, 30 s failure, told | 0 / 0: met | -5.1 points: **missed** | 76 of 96: **missed** |
| 200 m, no failure, round 12 | 0 / 0: met | +0.0 points: met | 0 of 1: **missed** |
| 200 m, 10 s failure, round 12 | 0 / 1029: **missed** | +0.0 points: met | 0 of 0: no loss to judge |
| 200 m, 10 s failure, told | 0 / 0: met | +0.0 points: met | 0 of 1: **missed** |
| 200 m, 30 s failure, round 12 | 0 / 2450: **missed** | +0.0 points: met | 0 of 0: no loss to judge |
| 200 m, 30 s failure, told | 0 / 0: met | +0.0 points: met | 0 of 0: no loss to judge |

## The southern 17 km alone (extra, not instead of the full strip)

| Height | Failure | Filter | Trusted % | Trusted and under 10 m, % of trusted | Quarter 2 / 4 % | Hazardous / misleading | Alarms | Trusted again within 1.5 km | Worst / worst trusted m |
|---|---|---|---|---|---|---|---|---|---|
| 100 m | none | round 12 | 14.8 | 100.0 | 12.5 / 9.8 | 0 / 0 | 5 | 58 of 74, 3 open | 559 / 6.5 |
| 100 m | none | told | 14.8 | 100.0 | 12.5 / 9.8 | 0 / 0 | 5 | 58 of 74, 3 open | 559 / 6.5 |
| 100 m | 10 s | round 12 | 8.9 | 100.0 | 6.8 / 3.5 | 0 / 108 | - | 38 of 52, 2 open | 513 / 6.5 |
| 100 m | 10 s | told | 13.8 | 100.0 | 10.9 / 8.0 | 0 / 0 | - | 53 of 70, 2 open | 560 / 6.5 |
| 100 m | 30 s | round 12 | 8.7 | 100.0 | 8.0 / 0.9 | 0 / 1865 | - | 29 of 44, 1 open | 899 / 9.3 |
| 100 m | 30 s | told | 13.3 | 100.0 | 11.4 / 6.3 | 0 / 0 | - | 61 of 78, 1 open | 518 / 6.5 |
| 200 m | none | round 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 0 | 0 | 0 of 0, 0 open | 487 / 0.0 |
| 200 m | none | told | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 0 | 0 | 0 of 0, 0 open | 487 / 0.0 |
| 200 m | 10 s | round 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 1029 | - | 0 of 0, 0 open | 545 / 0.0 |
| 200 m | 10 s | told | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 0 | - | 0 of 0, 0 open | 486 / 0.0 |
| 200 m | 30 s | round 12 | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 2450 | - | 0 of 0, 0 open | 963 / 0.0 |
| 200 m | 30 s | told | 0.0 | 0.0 | 0.0 / 0.0 | 0 / 0 | - | 0 of 0, 0 open | 491 / 0.0 |

## Matches used, median offset from the truth per kilometre (east, north, m)

| km | 100 m: matches, east, north | 200 m: matches, east, north |
|---|---|---|
| 0 | 1471, +0.8, +3.1 | 634, +0.2, +4.3 |
| 1 | 1588, -0.1, +2.8 | 1391, +0.2, +3.2 |
| 2 | 653, -0.7, +2.0 | 849, +0.2, +1.7 |
| 3 | 715, -0.3, +1.4 | 737, +0.6, +1.2 |
| 4 | 613, -0.3, +0.6 | 230, -5.1, +1.2 |
| 5 | 427, -0.4, +0.8 | 286, -3.1, -0.2 |
| 6 | 458, -1.0, -0.5 | 640, -2.7, +0.6 |
| 7 | 287, -1.2, -0.1 | 770, -2.0, -0.3 |
| 8 | 777, -1.0, -0.7 | 1025, -0.4, -0.8 |
| 9 | 831, -1.4, -0.7 | 1187, +0.2, +0.8 |
| 10 | 625, -1.1, -1.3 | 829, -0.7, -0.1 |
| 11 | 376, -2.0, -1.3 | 655, -1.6, -2.7 |
| 12 | 61, -1.8, -3.7 | 345, -2.9, -1.9 |
| 13 | 320, -1.3, -3.8 | 392, -1.7, -3.5 |
| 14 | 252, -1.9, -3.6 | 529, -1.5, -4.4 |
| 15 | 131, -0.5, -3.2 | 251, -1.0, -4.6 |
| 16 | 355, -1.2, -4.5 | 350, -1.5, -5.3 |
| 17 | 821, -2.0, -4.7 | 1080, -0.5, -5.1 |
| 18 | 1133, -1.9, -4.8 | 1868, -1.0, -4.2 |
| 19 | 693, -1.4, -5.5 | 1559, -1.9, -4.8 |
| 20 | 594, -1.2, -5.4 | 1388, -2.1, -4.9 |
| 21 | 0 | 0 |
