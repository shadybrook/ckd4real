# Long flights without pictures

864 of 864 flights of 120 minutes; every match right; see PASS_MARKS.md. Each flight counts once per duration it contains.

## Arm `nohover` (VIO velocity error 0.05 m/s)

Marks (L1, L2, L3, L4 on the 120-minute flights; L5 on each duration):

- L1 hazardous 0: met
- L2 misleading 0: met
- L3 false alarms at 10 m/s 1.28 per hour: **missed**
- L4 trusted again 4230 of 5366: **missed**
- L5 quarter 4 minus quarter 2, points: 30 min -0.9, 60 min -4.8, 90 min -5.9, 120 min -6.2: **missed**

| Group | Flights | Hours | Available % | Quarter 2 / 4 % | Hazardous / misleading | Alarms (per hour) | Trusted again within 1.5 km | Worst error m |
|---|---|---|---|---|---|---|---|---|
| 30 min | 432 | 216.0 | 34.3 | 33.2 / 32.2 | 0 / 0 | 383 (1.77) | 1323 of 1681 (79 %), 140 open | 528 |
| 60 min | 432 | 432.0 | 31.5 | 32.2 / 27.4 | 0 / 0 | 724 (1.68) | 2431 of 3117 (78 %), 121 open | 865 |
| 90 min | 432 | 648.0 | 29.3 | 30.7 / 24.8 | 0 / 0 | 1006 (1.55) | 3382 of 4313 (78 %), 89 open | 1088 |
| 120 min | 432 | 864.0 | 27.6 | 28.6 / 22.4 | 0 / 0 | 1290 (1.49) | 4230 of 5366 (79 %), 78 open | 1233 |
| 120 min, speed 5 m/s | 108 | 216.0 | 36.0 | 37.3 / 29.6 | 0 / 0 | 70 (0.32) | 936 of 1004 (93 %), 26 open | 612 |
| 120 min, speed 10 m/s | 108 | 216.0 | 28.4 | 29.5 / 22.9 | 0 / 0 | 277 (1.28) | 1190 of 1396 (85 %), 19 open | 723 |
| 120 min, speed 15 m/s | 108 | 216.0 | 24.3 | 25.4 / 19.9 | 0 / 0 | 422 (1.95) | 1042 of 1396 (75 %), 19 open | 1233 |
| 120 min, speed 20 m/s | 108 | 216.0 | 21.8 | 22.3 / 17.3 | 0 / 0 | 521 (2.41) | 1062 of 1570 (68 %), 14 open | 1104 |
| 120 min, legs 0.5 km | 108 | 216.0 | 33.1 | 31.4 / 30.3 | 0 / 0 | 469 (2.17) | 1438 of 1776 (81 %), 31 open | 487 |
| 120 min, legs 1 km | 108 | 216.0 | 30.6 | 31.9 / 26.4 | 0 / 0 | 383 (1.77) | 1227 of 1552 (79 %), 23 open | 602 |
| 120 min, legs 3 km | 108 | 216.0 | 25.1 | 26.5 / 18.8 | 0 / 0 | 268 (1.24) | 923 of 1194 (77 %), 15 open | 747 |
| 120 min, legs 10 km | 108 | 216.0 | 21.7 | 24.8 / 14.2 | 0 / 0 | 170 (0.79) | 642 of 844 (76 %), 9 open | 1233 |
| 120 min, good ground 20 % | 96 | 192.0 | 1.7 | 1.3 / 0.5 | 0 / 0 | 10 (0.05) | 136 of 221 (62 %), 6 open | 1104 |
| 120 min, good ground 40 % | 96 | 192.0 | 10.9 | 11.7 / 6.7 | 0 / 0 | 93 (0.48) | 907 of 1125 (81 %), 12 open | 1088 |
| 120 min, good ground 60 % | 96 | 192.0 | 28.2 | 29.5 / 22.3 | 0 / 0 | 207 (1.08) | 1434 of 1792 (80 %), 35 open | 813 |
| 120 min, good ground 80 % | 96 | 192.0 | 46.6 | 47.7 / 39.8 | 0 / 0 | 518 (2.70) | 1333 of 1770 (75 %), 21 open | 1233 |
| 120 min, good ground 100 % | 48 | 96.0 | 73.4 | 77.5 / 63.5 | 0 / 0 | 462 (4.81) | 420 of 458 (92 %), 4 open | 977 |
| 120 min, clumps 300 m | 240 | 480.0 | 31.8 | 33.0 / 27.0 | 0 / 0 | 841 (1.75) | 2498 of 3196 (78 %), 42 open | 1233 |
| 120 min, clumps 1500 m | 192 | 384.0 | 22.4 | 23.2 / 16.7 | 0 / 0 | 449 (1.17) | 1732 of 2170 (80 %), 36 open | 1104 |

## Arm `hover` (VIO velocity error 0 m/s)

Marks (L1, L2, L3, L4 on the 120-minute flights; L5 on each duration):

- L1 hazardous 0: met
- L2 misleading 0: met
- L3 false alarms at 10 m/s 1.02 per hour: **missed**
- L4 trusted again 4978 of 6285: **missed**
- L5 quarter 4 minus quarter 2, points: 30 min +0.9, 60 min -2.0, 90 min -3.0, 120 min -2.6: met

| Group | Flights | Hours | Available % | Quarter 2 / 4 % | Hazardous / misleading | Alarms (per hour) | Trusted again within 1.5 km | Worst error m |
|---|---|---|---|---|---|---|---|---|
| 30 min | 432 | 216.0 | 36.3 | 34.5 / 35.4 | 0 / 0 | 317 (1.47) | 1369 of 1717 (80 %), 150 open | 522 |
| 60 min | 432 | 432.0 | 35.1 | 35.2 / 33.2 | 0 / 0 | 583 (1.35) | 2611 of 3313 (79 %), 161 open | 727 |
| 90 min | 432 | 648.0 | 34.0 | 34.8 / 31.8 | 0 / 0 | 827 (1.28) | 3807 of 4834 (79 %), 134 open | 913 |
| 120 min | 432 | 864.0 | 33.3 | 33.8 / 31.2 | 0 / 0 | 1080 (1.25) | 4978 of 6285 (79 %), 134 open | 913 |
| 120 min, speed 5 m/s | 108 | 216.0 | 45.2 | 45.1 / 43.3 | 0 / 0 | 36 (0.17) | 1245 of 1289 (97 %), 51 open | 328 |
| 120 min, speed 10 m/s | 108 | 216.0 | 34.9 | 36.6 / 33.6 | 0 / 0 | 220 (1.02) | 1360 of 1574 (86 %), 31 open | 492 |
| 120 min, speed 15 m/s | 108 | 216.0 | 28.8 | 29.7 / 25.9 | 0 / 0 | 365 (1.69) | 1224 of 1656 (74 %), 33 open | 883 |
| 120 min, speed 20 m/s | 108 | 216.0 | 24.1 | 24.0 / 21.9 | 0 / 0 | 459 (2.12) | 1149 of 1766 (65 %), 19 open | 913 |
| 120 min, legs 0.5 km | 108 | 216.0 | 39.7 | 38.3 / 39.8 | 0 / 0 | 302 (1.40) | 1624 of 1984 (82 %), 53 open | 177 |
| 120 min, legs 1 km | 108 | 216.0 | 37.6 | 37.6 / 37.9 | 0 / 0 | 312 (1.44) | 1498 of 1906 (79 %), 41 open | 258 |
| 120 min, legs 3 km | 108 | 216.0 | 31.1 | 33.3 / 26.8 | 0 / 0 | 289 (1.34) | 1108 of 1430 (77 %), 21 open | 555 |
| 120 min, legs 10 km | 108 | 216.0 | 24.7 | 26.1 / 20.3 | 0 / 0 | 177 (0.82) | 748 of 965 (78 %), 19 open | 913 |
| 120 min, good ground 20 % | 96 | 192.0 | 4.1 | 3.2 / 3.5 | 0 / 0 | 8 (0.04) | 353 of 461 (77 %), 31 open | 820 |
| 120 min, good ground 40 % | 96 | 192.0 | 15.7 | 16.5 / 13.7 | 0 / 0 | 71 (0.37) | 1164 of 1423 (82 %), 36 open | 913 |
| 120 min, good ground 60 % | 96 | 192.0 | 34.6 | 34.7 / 32.1 | 0 / 0 | 189 (0.98) | 1712 of 2147 (80 %), 42 open | 616 |
| 120 min, good ground 80 % | 96 | 192.0 | 55.4 | 56.7 / 52.3 | 0 / 0 | 431 (2.24) | 1412 of 1876 (75 %), 22 open | 883 |
| 120 min, good ground 100 % | 48 | 96.0 | 79.9 | 82.4 / 77.4 | 0 / 0 | 381 (3.97) | 337 of 378 (89 %), 3 open | 533 |
| 120 min, clumps 300 m | 240 | 480.0 | 37.0 | 37.3 / 35.8 | 0 / 0 | 700 (1.46) | 2877 of 3699 (78 %), 66 open | 913 |
| 120 min, clumps 1500 m | 192 | 384.0 | 28.7 | 29.5 / 25.5 | 0 / 0 | 380 (0.99) | 2101 of 2586 (81 %), 68 open | 861 |
