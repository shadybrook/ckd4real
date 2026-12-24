| Stretch (speed at 100 m) | Odometry | False alarms per hour | Available | Worst error | Hazardous / misleading |
|---|---|---|---|---|---|
| 131000 (7 m/s) | VIO, positions | 9.0 (18 in 2.0 h) | 59.8 % | 36.0 m | 0 / 0 |
| 131000 (7 m/s) | VIO, velocity summed up | 4.5 (9 in 2.0 h) | 77.0 % | 33.6 m | 0 / 0 |
| 131000 (7 m/s) | S1's model | 1.0 (2 in 2.0 h) | 92.4 % | 33.0 m | 0 / 0 |
| 131000 (7 m/s) | no VIO error | 0.0 (0 in 2.0 h) | 96.8 % | 4.8 m | 0 / 0 |
| 167000 (13 m/s) | VIO, positions | 18.0 (36 in 2.0 h) | 55.2 % | 45.8 m | 0 / 0 |
| 167000 (13 m/s) | VIO, velocity summed up | 3.0 (6 in 2.0 h) | 91.0 % | 36.9 m | 0 / 0 |
| 167000 (13 m/s) | S1's model | 3.0 (6 in 2.0 h) | 91.9 % | 52.3 m | 0 / 0 |
| 167000 (13 m/s) | no VIO error | 0.0 (0 in 2.0 h) | 98.2 % | 5.7 m | 0 / 0 |
| 203000 (10 m/s) | VIO, positions | 4.0 (8 in 2.0 h) | 84.7 % | 40.9 m | 0 / 0 |
| 203000 (10 m/s) | VIO, velocity summed up | 0.5 (1 in 2.0 h) | 95.8 % | 38.3 m | 0 / 0 |
| 203000 (10 m/s) | S1's model | 3.5 (7 in 2.0 h) | 89.4 % | 68.1 m | 0 / 0 |
| 203000 (10 m/s) | no VIO error | 0.0 (0 in 2.0 h) | 97.4 % | 5.4 m | 0 / 0 |
| all (10 m/s) | VIO, positions | 10.3 (62 in 6.0 h) | 66.6 % | 45.8 m | 0 / 0 |
| all (10 m/s) | VIO, velocity summed up | 2.7 (16 in 6.0 h) | 87.9 % | 38.3 m | 0 / 0 |
| all (10 m/s) | S1's model | 2.5 (15 in 6.0 h) | 91.2 % | 68.1 m | 0 / 0 |
| all (10 m/s) | no VIO error | 0.0 (0 in 6.0 h) | 97.5 % | 5.7 m | 0 / 0 |

When the alarms came (s into the stretch, all seeds; the seeds share one VIO run, so alarms at one time are one event):
- 131000, VIO, positions: [58, 60, 60, 60, 64, 66, 69, 69, 70, 70, 70, 72, 188, 190, 190, 218, 224, 342]
- 131000, VIO, velocity summed up: [66, 70, 77, 80, 80, 82, 84, 84, 89]
- 167000, VIO, positions: [139, 142, 156, 170, 176, 205, 205, 205, 205, 205, 205, 205, 206, 206, 206, 206, 206, 206, 206, 208, 278, 294, 295, 295, 296, 296, 296, 296, 296, 296, 297, 300, 300, 300, 301, 306]
- 167000, VIO, velocity summed up: [181, 188, 190, 192, 194, 200]
- 203000, VIO, positions: [127, 130, 131, 132, 133, 134, 160, 164]
- 203000, VIO, velocity summed up: [180]
