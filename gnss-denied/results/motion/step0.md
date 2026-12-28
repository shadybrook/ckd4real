# Step 0: the most that better motion sensing can bring

Computed 2026-12-26 by `sim/s0/motion_limit.py` from the 36 stored practice flights (VER-2, VER-4). `stored` as flown, `true` the true motion and never lost, `gaps` the true motion only where the odometry was lost, `told` the true motion and a filter told that it is perfect.

**Perfect motion adds 0.6 points of trusted time with the navigator as it is. The mark for going on was 3 points; it is missed.** Filling the gaps alone adds 0.3 points, and gives 54 misleading outputs in one hard flight (cause not traced).

**What holds trust back is what the filter assumes of its odometry, not the odometry's error alone.** It assumes a heading error of 2 degrees and a scale error of 3 % (1 sigma) whatever it is given. Assuming 0.5 degrees and 1 % gives 17.9 % with the true motion. With today's odometry the same assumption gives 13.3 % and 25 misleading outputs, so it is not safe to assume it of `pic_odo.py`. The new odometry would have to earn it, and the filter's numbers would have to change with it (`nav_system.py`, not changed here).

Limits: the stored matches were searched around the position believed then, so this is an approximation. `told` and the rows "known" are bounds, not a way to fly. The simulated odometry starts with no heading error; a real one does not. The assumptions were tried on the same 36 flights, so the best row is not a result to rely on.

36 flights. Largest difference between the replay as stored and the flight, position or level: 0 m

| | flights | stored: trusted, hazardous / misleading | true: trusted, hazardous / misleading | gaps: trusted, hazardous / misleading | told: trusted, hazardous / misleading | gain of true, points | gain of gaps |
|---|---|---|---|---|---|---|---|
| day | 6 | 18.0 %, 0 / 0 | 19.7 %, 0 / 0 | 18.0 %, 0 / 0 | 45.7 %, 0 / 0 | +1.7 | +0.0 |
| dusk | 6 | 8.1 %, 0 / 0 | 8.1 %, 0 / 0 | 8.1 %, 0 / 0 | 34.8 %, 0 / 0 | +0.0 | +0.0 |
| hard | 6 | 4.1 %, 0 / 0 | 7.1 %, 0 / 0 | 4.1 %, 0 / 54 | 23.2 %, 0 / 0 | +3.0 | +0.0 |
| monsoon | 6 | 5.5 %, 0 / 0 | 3.6 %, 0 / 0 | 7.1 %, 0 / 0 | 14.5 %, 0 / 0 | -1.9 | +1.6 |
| summer | 6 | 21.1 %, 0 / 0 | 21.1 %, 0 / 0 | 21.1 %, 0 / 0 | 49.2 %, 0 / 0 | -0.0 | +0.0 |
| winter | 6 | 10.5 %, 0 / 0 | 10.5 %, 0 / 0 | 10.5 %, 0 / 0 | 39.4 %, 0 / 0 | -0.1 | +0.0 |
| all | 36 | 11.1 %, 0 / 0 | 11.7 %, 0 / 0 | 11.3 %, 0 / 54 | 33.9 %, 0 / 0 | +0.6 | +0.3 |

What the filter assumes of its odometry, all flights: trusted, hazardous / misleading

| the filter assumes | today's odometry, as stored | the true motion |
|---|---|---|
| as today | 11.1 %, 0 / 0 | 11.7 %, 0 / 0 |
| only the noise near zero | 11.7 %, 0 / 0 | 12.5 %, 0 / 0 |
| only the scale known | 12.9 %, 0 / 0 | 13.0 %, 0 / 0 |
| only the heading known | 11.8 %, 0 / 51 | 15.8 %, 0 / 0 |
| heading and scale known | 21.8 %, 0 / 86 | 29.2 %, 0 / 0 |
| heading 1 deg, scale 2 % | 12.0 %, 0 / 22 | 14.3 %, 0 / 0 |
| heading 0.5 deg, scale 1 % | 13.3 %, 0 / 25 | 17.9 %, 0 / 0 |
| heading 0.5 deg, scale 1 %, noise 0.5 % of the way | 14.0 %, 0 / 25 | 19.2 %, 0 / 0 |
