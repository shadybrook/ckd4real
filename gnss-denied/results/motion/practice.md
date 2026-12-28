# Motion sensing: practice flights, 2026-12-28

**Practice, not proof. In normal flight no gain; marks M2, M3, M4 and M9 would be missed as it stands, so it stays out. What is good: over an outage of the camera the way is known far better than today, and the filter says honestly how well.**

36 flights with one version (commit 4928c67), today's odometry (`pic_odo.py`) and the new one (`vio.py`) on the same route, pictures and sensor errors, each with its own navigator. Both navigators fly with `chain.StableGround` (second way shut), not with the version that opens it. VER-1, VER-2, VER-4 by day and in hard weather, VER-2 and VER-4 at dusk, in winter and in the monsoon. The filter was mended five times on flights of this set (`build_notes.md`), so these numbers flatter it. Sensors are simulated. Tables from `sim/s0/vio_score.py`.

## Against the marks (read on practice flights; nothing is judged)

| Mark | Practice | Would it hold |
|---|---|---|
| M1 hazardous, misleading 0 | 0 and 0 in 36 flights, both versions | yes |
| M2 trusted +3 points, no condition over 1 point less | all 36: 9.6 % today, 9.5 % new; the 24 of the four conditions: 10.4 and 9.5 %; day -1.8, dusk -3.3, winter -1.3 | **no** |
| M3 way over 10 s by day, 95 %, at most half of today's | 5.9 m new, 3.8 m today | **no** |
| M4 over 1.5 m off within 0.5 s, unsaid, at most 0.1 % and not more than today | day 0.00, dusk 0.05, winter 0.82, monsoon 0.00, hard 0.84 %; today 0.00, 0.00, 0.00, 0.00, 24.82 %. The filter's own speed is never 3 m/s wrong unsaid; what counts here are jumps when it corrects its place | **no** (safety mark) |
| M5 seven attacks | not flown | open |
| M6 one source off, 0 and 0 | 0 and 0 in each | yes |
| M7 with the autopilot | not flown; below stands the navigator's error, not a real distance from the route | open |
| M8 time on one core | not measured | open |
| M9 heading and scale within 2 of its sigma in 95 % of 60 s pieces | started aligned: heading 100, 100, 100, 97, 93 %, scale 100, 100, 92, 100, 94 % (day, dusk, winter, monsoon, hard); heading when started by the compass 88, 83, 100, 87, 86 % | **no** (safety mark) |

## What to assume for heading and scale (1 sigma, over 60 s)

0.5 deg would not be honest in any condition, for either version. 1 % of scale is about right by day and at dusk, too little in winter, monsoon and hard weather.

| Weather | today's: heading, scale | new, heading right at the start | new, started by the compass |
|---|---|---|---|
| day | 1.0 deg, 1.1 % | 1.2 deg, 1.3 % | 2.0 deg, 1.0 % |
| dusk | 0.9 deg, 0.9 % | 1.0 deg, 1.0 % | 2.1 deg, 1.1 % |
| monsoon | 1.4 deg, 2.3 % | 1.2 deg, 1.9 % | 2.0 deg, 1.8 % |
| winter | 25.1 deg, 11.4 % (losses bridged with the last speed) | 0.8 deg, 2.8 % | 1.4 deg, 2.8 % |
| hard | 8.7 deg, 4.4 % | 1.9 deg, 3.5 % | 2.5 deg, 3.1 % |

## Which sources are independent

Map matching and camera motion share the camera: with it dark, both are gone. Gyro and accelerometer are a source of their own, but the new version does not work without them (last row of the outage table: 431 m off the route, median, and it trusts nothing then). Compass and barometer stand beside them. So it is camera on one side, gyro and accelerometer on the other: two, not three.

## Where it is still far off

Two winter flights in dense fog (VER-2_1023_1101, VER-2_1023_1124) see no ground for a long time: up to 572 m off (today's version up to 915 m); both versions say so and trust nothing. After an outage of 15 s two flights of the new version do not find back (VER-4_1023_1124 in hard weather, 221 m, and in the monsoon, 157 m); today's version ends over 130 m off in at least six cases. None was trusted.

## Trusted time and distance from the route

| Weather | Flights | today: trusted, hazardous / misleading | new | gain, points | today: off the planned route*, median / 95 % / largest | new |
|---|---|---|---|---|---|---|
| day | 9 | 23.3 %, 0 / 0 | 21.6 %, 0 / 0 | -1.8 | 3.4 / 15.0 / 20.9 m | 4.1 / 15.1 / 22.3 m |
| dusk | 6 | 8.0 %, 0 / 0 | 4.7 %, 0 / 0 | -3.3 | 4.2 / 16.0 / 19.1 m | 7.9 / 18.0 / 23.2 m |
| winter | 6 | 10.5 %, 0 / 0 | 9.2 %, 0 / 0 | -1.3 | 4.7 / 427.9 / 914.7 m | 5.1 / 327.0 / 572.1 m |
| monsoon | 6 | 5.6 %, 0 / 0 | 5.0 %, 0 / 0 | -0.6 | 8.1 / 59.5 / 65.4 m | 10.1 / 22.8 / 28.5 m |
| hard | 9 | 2.6 %, 0 / 0 | 5.9 %, 0 / 0 | +3.3 | 27.0 / 99.6 / 137.6 m | 14.0 / 36.4 / 82.2 m |
| all | 36 | 9.6 %, 0 / 0 | 9.5 %, 0 / 0 | -0.0 | 6.7 / 86.5 / 914.7 m | 7.4 / 31.7 / 572.1 m |

* No autopilot in these flights: the distance between where the drone is and where its navigator believes it is, which is how far off the route an autopilot following it would steer it.

## Gaps: camera motion lost, matches off

A copy of the filter flies on every 5 s from 15 s on. Compass and barometer keep running, and the start has a compass error (2 deg, half constant), so it is not gyro and accelerometer strictly alone. Gaps overlap, so they are not independent. None is begun while the filter calls itself lost; how many that leaves out is in the table per flight.

| Weather | Gap | Course | Gaps | Error of the way, median / 95 % / largest | heading before the gap known | what the filter says, 1 sigma, median; heading known | within 2 sigma (86 % would be honest); heading known | last speed laid on (today) | Way flown, median |
|---|---|---|---|---|---|---|---|---|---|
| day | 4 s | all | 298 | 0.9 / 3.1 / 4.7 m | 0.7 / 1.5 / 3.4 m | 1.4; 1.4 m | 96 %; 100 % | 6.2 / 13.0 / 18.4 m | 35 m |
| day | 4 s | under 2 deg/s | 172 | 1.0 / 3.1 / 4.7 m | 0.7 / 1.5 / 2.7 m | 1.6; 1.5 m | 93 %; 100 % | 4.5 / 9.5 / 12.1 m | 38 m |
| day | 4 s | turns, over 2 deg/s | 126 | 0.8 / 3.1 / 4.2 m | 0.7 / 1.6 / 3.4 m | 1.3; 1.3 m | 99 %; 100 % | 9.1 / 15.3 / 18.4 m | 30 m |
| day | 10 s | all | 298 | 3.0 / 8.9 / 14.3 m | 2.7 / 6.0 / 13.2 m | 4.6; 4.6 m | 98 %; 100 % | 27.0 / 56.6 / 74.5 m | 86 m |
| day | 10 s | under 2 deg/s | 163 | 3.1 / 9.0 / 14.3 m | 2.8 / 5.8 / 9.8 m | 5.0; 4.9 m | 98 %; 100 % | 19.1 / 37.8 / 49.1 m | 95 m |
| day | 10 s | turns, over 2 deg/s | 135 | 2.9 / 8.2 / 14.2 m | 2.7 / 6.7 / 13.2 m | 4.4; 4.3 m | 99 %; 100 % | 38.6 / 61.8 / 74.5 m | 78 m |
| day | 20 s | all | 298 | 10.8 / 26.3 / 45.8 m | 10.1 / 23.3 / 43.8 m | 15.3; 15.2 m | 99 %; 99 % | 89.9 / 180.5 / 222.7 m | 169 m |
| day | 20 s | under 2 deg/s | 155 | 11.2 / 23.9 / 32.1 m | 10.2 / 22.5 / 26.9 m | 15.5; 15.4 m | 99 %; 100 % | 61.7 / 120.6 / 163.3 m | 186 m |
| day | 20 s | turns, over 2 deg/s | 143 | 10.7 / 28.4 / 45.8 m | 9.4 / 24.1 / 43.8 m | 15.0; 14.9 m | 98 %; 98 % | 119.5 / 196.6 / 222.7 m | 153 m |
| dusk | 4 s | all | 187 | 0.9 / 3.7 / 5.2 m | 0.7 / 1.6 / 2.7 m | 1.6; 1.5 m | 93 %; 100 % | 7.3 / 13.1 / 15.6 m | 37 m |
| dusk | 4 s | under 2 deg/s | 105 | 1.1 / 4.4 / 5.2 m | 0.9 / 1.6 / 2.7 m | 1.8; 1.7 m | 90 %; 100 % | 5.4 / 10.1 / 12.0 m | 44 m |
| dusk | 4 s | turns, over 2 deg/s | 82 | 0.7 / 2.8 / 3.9 m | 0.6 / 1.6 / 2.4 m | 1.2; 1.2 m | 95 %; 100 % | 10.5 / 14.4 / 15.6 m | 28 m |
| dusk | 10 s | all | 187 | 3.2 / 9.3 / 14.3 m | 2.8 / 6.9 / 10.9 m | 4.9; 4.9 m | 96 %; 99 % | 31.8 / 56.2 / 64.1 m | 93 m |
| dusk | 10 s | under 2 deg/s | 99 | 3.6 / 10.7 / 14.3 m | 3.0 / 6.9 / 9.9 m | 5.5; 5.4 m | 95 %; 100 % | 22.0 / 39.6 / 43.9 m | 109 m |
| dusk | 10 s | turns, over 2 deg/s | 88 | 2.8 / 7.8 / 12.7 m | 2.5 / 6.1 / 10.9 m | 4.4; 4.3 m | 98 %; 99 % | 44.5 / 59.3 / 64.1 m | 73 m |
| dusk | 20 s | all | 187 | 10.6 / 27.4 / 36.4 m | 9.9 / 24.7 / 41.0 m | 16.0; 15.8 m | 98 %; 99 % | 100.2 / 179.7 / 204.5 m | 178 m |
| dusk | 20 s | under 2 deg/s | 91 | 12.0 / 27.5 / 36.4 m | 12.2 / 23.6 / 26.7 m | 16.4; 16.1 m | 98 %; 100 % | 73.8 / 130.0 / 159.8 m | 211 m |
| dusk | 20 s | turns, over 2 deg/s | 96 | 10.2 / 27.3 / 34.9 m | 9.3 / 26.2 / 41.0 m | 15.4; 15.2 m | 99 %; 99 % | 139.6 / 190.0 / 204.5 m | 148 m |
| winter | 4 s | all | 161 | 0.8 / 3.1 / 4.6 m | 0.8 / 1.8 / 3.0 m | 1.6; 1.6 m | 99 %; 100 % | 8.3 / 14.3 / 75.4 m | 39 m |
| winter | 4 s | under 2 deg/s | 89 | 0.9 / 3.4 / 4.6 m | 0.8 / 1.9 / 3.0 m | 1.8; 1.8 m | 99 %; 100 % | 5.7 / 10.7 / 75.4 m | 44 m |
| winter | 4 s | turns, over 2 deg/s | 72 | 0.8 / 1.8 / 4.1 m | 0.7 / 1.8 / 2.6 m | 1.3; 1.2 m | 99 %; 100 % | 10.8 / 14.8 / 58.0 m | 29 m |
| winter | 10 s | all | 161 | 3.0 / 9.0 / 13.6 m | 3.0 / 7.0 / 9.2 m | 5.1; 5.0 m | 99 %; 99 % | 34.8 / 58.6 / 191.0 m | 96 m |
| winter | 10 s | under 2 deg/s | 86 | 3.1 / 10.3 / 13.6 m | 3.1 / 6.9 / 8.4 m | 5.6; 5.6 m | 99 %; 100 % | 25.0 / 43.6 / 191.0 m | 111 m |
| winter | 10 s | turns, over 2 deg/s | 75 | 3.0 / 7.1 / 10.3 m | 2.8 / 7.4 / 9.2 m | 4.6; 4.4 m | 100 %; 99 % | 46.1 / 63.9 / 150.3 m | 75 m |
| winter | 20 s | all | 161 | 10.7 / 26.0 / 32.7 m | 11.3 / 25.5 / 36.5 m | 16.4; 16.1 m | 100 %; 99 % | 111.9 / 190.0 / 407.5 m | 185 m |
| winter | 20 s | under 2 deg/s | 72 | 11.4 / 24.1 / 31.8 m | 11.7 / 25.0 / 29.5 m | 17.1; 17.0 m | 100 %; 100 % | 73.5 / 152.7 / 407.5 m | 214 m |
| winter | 20 s | turns, over 2 deg/s | 89 | 9.9 / 28.6 / 32.7 m | 10.5 / 25.3 / 36.5 m | 15.9; 15.5 m | 100 %; 98 % | 140.9 / 195.8 / 328.6 m | 155 m |
| monsoon | 4 s | all | 222 | 1.0 / 3.0 / 4.7 m | 0.8 / 1.9 / 2.9 m | 1.3; 1.3 m | 95 %; 100 % | 5.1 / 12.7 / 25.5 m | 31 m |
| monsoon | 4 s | under 2 deg/s | 140 | 1.1 / 3.2 / 4.7 m | 0.9 / 2.1 / 2.9 m | 1.5; 1.4 m | 91 %; 100 % | 4.0 / 9.9 / 21.9 m | 36 m |
| monsoon | 4 s | turns, over 2 deg/s | 82 | 0.7 / 1.9 / 3.6 m | 0.7 / 1.6 / 2.6 m | 1.2; 1.1 m | 100 %; 100 % | 9.1 / 14.9 / 25.5 m | 23 m |
| monsoon | 10 s | all | 222 | 3.2 / 8.5 / 14.1 m | 3.1 / 6.7 / 10.0 m | 4.4; 4.4 m | 97 %; 100 % | 22.0 / 54.6 / 77.0 m | 78 m |
| monsoon | 10 s | under 2 deg/s | 134 | 3.6 / 9.4 / 14.1 m | 3.2 / 7.2 / 10.0 m | 4.7; 4.6 m | 95 %; 100 % | 15.0 / 37.9 / 62.3 m | 88 m |
| monsoon | 10 s | turns, over 2 deg/s | 88 | 2.7 / 6.2 / 7.6 m | 2.9 / 6.0 / 9.7 m | 4.1; 4.0 m | 100 %; 99 % | 36.9 / 59.2 / 77.0 m | 62 m |
| monsoon | 20 s | all | 222 | 11.0 / 25.9 / 34.1 m | 10.9 / 25.3 / 37.8 m | 15.0; 14.8 m | 98 %; 99 % | 71.4 / 168.8 / 200.3 m | 152 m |
| monsoon | 20 s | under 2 deg/s | 126 | 11.8 / 25.9 / 34.1 m | 11.2 / 25.4 / 31.2 m | 15.1; 15.0 m | 98 %; 100 % | 47.0 / 122.4 / 174.4 m | 175 m |
| monsoon | 20 s | turns, over 2 deg/s | 96 | 10.7 / 23.9 / 32.6 m | 10.3 / 24.2 / 37.8 m | 14.9; 14.6 m | 99 %; 98 % | 110.7 / 187.8 / 200.3 m | 130 m |
| hard | 4 s | all | 433 | 1.0 / 2.3 / 3.8 m | 0.9 / 2.0 / 3.8 m | 1.4; 1.4 m | 99 %; 100 % | 4.3 / 9.9 / 21.6 m | 19 m |
| hard | 4 s | under 2 deg/s | 333 | 1.0 / 2.5 / 3.8 m | 0.9 / 2.1 / 3.8 m | 1.5; 1.5 m | 99 %; 99 % | 4.2 / 9.8 / 21.6 m | 21 m |
| hard | 4 s | turns, over 2 deg/s | 100 | 0.9 / 1.9 / 3.2 m | 0.9 / 1.8 / 2.8 m | 1.2; 1.2 m | 99 %; 100 % | 4.7 / 10.2 / 14.7 m | 17 m |
| hard | 10 s | all | 433 | 3.5 / 7.4 / 15.5 m | 3.4 / 7.4 / 15.4 m | 4.9; 4.9 m | 100 %; 100 % | 13.7 / 35.7 / 60.3 m | 49 m |
| hard | 10 s | under 2 deg/s | 341 | 3.5 / 7.5 / 15.5 m | 3.3 / 7.8 / 15.4 m | 5.1; 5.0 m | 100 %; 99 % | 11.9 / 28.8 / 60.3 m | 50 m |
| hard | 10 s | turns, over 2 deg/s | 92 | 3.4 / 6.8 / 9.2 m | 3.5 / 6.7 / 9.4 m | 4.5; 4.4 m | 100 %; 100 % | 19.6 / 41.4 / 48.6 m | 46 m |
| hard | 20 s | all | 433 | 11.6 / 25.3 / 59.0 m | 11.9 / 25.8 / 58.7 m | 16.9; 16.9 m | 100 %; 99 % | 36.6 / 107.0 / 141.8 m | 97 m |
| hard | 20 s | under 2 deg/s | 337 | 11.6 / 25.2 / 59.0 m | 11.7 / 25.8 / 58.7 m | 17.2; 17.1 m | 99 %; 99 % | 31.3 / 77.1 / 133.6 m | 99 m |
| hard | 20 s | turns, over 2 deg/s | 96 | 11.7 / 25.3 / 35.0 m | 12.8 / 25.7 / 35.7 m | 15.9; 15.7 m | 100 %; 99 % | 63.7 / 127.7 / 141.8 m | 96 m |

## Heading and scale

Heading and scale error of the way; 10 s: error of the way over 10 s. 'aligned': heading right at the start; 'compass': new version starting with the compass's error. Lost steps are in the way as each version bridges them.

| Weather | Version | whole flight: heading, 1 sigma (largest) | scale | 60 s pieces: heading, 1 sigma (largest) | scale | left over, m | says itself: heading, scale (median) | pieces within 2 of its sigma: heading, scale | 10 s: median / 95 % | over 1.5 m/s wrong and not said | lost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| day | today, aligned | 0.9 (1.5) deg | 1.0 (1.8) % | 1.0 (2.7) deg | 1.1 (2.6) % | 0.6 | - | - | 1.7 / 3.8 m | 1.35 % | 0.0 % |
| day | new, aligned | 1.0 (1.8) deg | 1.0 (1.8) % | 1.2 (3.0) deg | 1.3 (2.6) % | 1.1 | 1.4 deg, 3.2 % | 100 %, 100 % of 40 | 2.4 / 5.9 m | 2.26 % | 0.0 % |
| day | new, compass | 1.9 (4.2) deg | 0.9 (1.6) % | 2.0 (4.3) deg | 1.0 (2.2) % | 1.1 | 1.7 deg, 3.2 % | 88 %, 100 % of 40 | 2.6 / 7.2 m | 2.67 % | 0.0 % |
| dusk | today, aligned | 0.9 (1.7) deg | 0.6 (1.0) % | 0.9 (1.4) deg | 0.9 (2.7) % | 0.7 | - | - | 1.8 / 3.4 m | 0.69 % | 0.0 % |
| dusk | new, aligned | 1.0 (1.6) deg | 0.8 (1.5) % | 1.0 (1.6) deg | 1.0 (2.0) % | 1.4 | 1.4 deg, 3.2 % | 100 %, 100 % of 24 | 2.3 / 5.5 m | 2.47 % | 0.0 % |
| dusk | new, compass | 2.2 (5.0) deg | 1.2 (1.9) % | 2.1 (5.2) deg | 1.1 (2.5) % | 1.3 | 1.6 deg, 3.2 % | 83 %, 100 % of 24 | 2.7 / 9.3 m | 3.66 % | 0.0 % |
| winter | today, aligned | 13.6 (29.1) deg | 14.2 (34.5) % | 25.1 (90.1) deg | 11.4 (49.8) % | 23.8 | - | - | 1.8 / 146.4 m | 0.00 % | 12.5 % |
| winter | new, aligned | 0.9 (1.6) deg | 2.3 (4.2) % | 0.8 (1.5) deg | 2.8 (7.7) % | 4.0 | 1.4 deg, 3.2 % | 100 %, 92 % of 24 | 2.6 / 18.3 m | 3.18 % | 9.2 % |
| winter | new, compass | 1.5 (3.5) deg | 2.8 (5.1) % | 1.4 (3.2) deg | 2.8 (8.9) % | 4.3 | 1.7 deg, 3.2 % | 100 %, 92 % of 24 | 2.4 / 20.8 m | 2.97 % | 9.7 % |
| monsoon | today, aligned | 1.6 (2.9) deg | 1.5 (2.5) % | 1.4 (3.4) deg | 2.3 (6.7) % | 1.9 | - | - | 2.2 / 5.2 m | 4.49 % | 9.3 % |
| monsoon | new, aligned | 1.0 (1.5) deg | 1.4 (2.4) % | 1.2 (2.0) deg | 1.9 (3.7) % | 1.2 | 1.4 deg, 3.2 % | 97 %, 100 % of 31 | 2.5 / 5.8 m | 2.67 % | 0.0 % |
| monsoon | new, compass | 1.9 (4.1) deg | 1.9 (2.9) % | 2.0 (4.5) deg | 1.8 (3.5) % | 1.1 | 1.7 deg, 3.2 % | 87 %, 100 % of 31 | 2.7 / 6.9 m | 2.71 % | 0.0 % |
| hard | today, aligned | 7.2 (10.4) deg | 4.1 (6.9) % | 8.7 (17.4) deg | 4.4 (19.2) % | 2.5 | - | - | 6.3 / 16.3 m | 63.75 % | 8.5 % |
| hard | new, aligned | 1.3 (2.6) deg | 1.9 (2.8) % | 1.9 (7.3) deg | 3.5 (8.9) % | 1.5 | 1.6 deg, 3.2 % | 93 %, 94 % of 69 | 2.3 / 5.7 m | 15.35 % | 5.0 % |
| hard | new, compass | 2.1 (3.5) deg | 1.2 (1.8) % | 2.5 (5.8) deg | 3.1 (7.3) % | 1.4 | 1.9 deg, 3.2 % | 86 %, 94 % of 69 | 2.5 / 5.8 m | 14.64 % | 5.0 % |

The column "over 1.5 m/s wrong" is over 0.5 s and stricter than mark M4 (1.5 m within 0.5 s).

## One source off

Same moment for both versions, 0.4 of the way through the flight.

| Source off | Version | Flights | trusted while off | after | hazardous / misleading | off the route while off, median / 95 % / largest | from its return to the end |
|---|---|---|---|---|---|---|---|
| map, 60 s | today | 36 | 3.7 % | 1.4 % | 0 / 0 | 10.4 / 64.3 / 277.8 m | 18.9 / 100.5 / 1024.8 m |
| map, 60 s | new | 36 | 2.8 % | 2.9 % | 0 / 0 | 10.2 / 29.7 / 217.8 m | 15.7 / 68.2 / 604.2 m |
| motion, 15 s | today | 36 | 0.0 % | 1.8 % | 0 / 0 | 22.2 / 89.6 / 136.7 m | 72.7 / 135.9 / 1004.0 m |
| motion, 15 s | new | 36 | 6.2 % | 3.6 % | 0 / 0 | 13.0 / 51.7 / 78.5 m | 32.8 / 155.4 / 606.7 m |
| camera, 15 s | today | 36 | 0.0 % | 1.8 % | 0 / 0 | 23.3 / 89.6 / 136.7 m | 72.5 / 135.9 / 1004.0 m |
| camera, 15 s | new | 36 | 6.2 % | 3.5 % | 0 / 0 | 13.0 / 51.7 / 78.5 m | 32.5 / 155.3 / 606.7 m |
| imu, to the end | new | 36 | 0.0 % | - | 0 / 0 | 431.1 / 1267.7 / 1546.8 m | - |

## Every flight

| Weather | Flight | wind, sight, camera late | lost: today / new | over 1.5 m/s wrong and not said, 0.5; 1; 2 s: today | new; its own speed | begun again | gaps, left out because lost | 4 s: median / 95 % / largest | 10 s | 20 s | within 2 sigma: 4, 10, 20 s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| day | VER-1_1023_1101_H100a | 6.1 m/s, 17.8 km, 11 ms | 0.0 / 0.0 % | 0.3; 0.0; 0.0 % | 0.8; 0.8; 0.0; 0.0 % | 0 | 37, 0 | 1.1 / 2.5 / 3.5 m | 3.3 / 8.2 / 9.1 m | 9.9 / 20.9 / 31.5 m | 100, 100, 100 % |
| day | VER-1_1023_1124_H100a | 4.1 m/s, 13.0 km, 13 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 0.0; 0.0; 0.0; 0.0 % | 0 | 32, 0 | 0.8 / 1.5 / 1.5 m | 2.8 / 5.1 / 6.3 m | 8.0 / 18.2 / 23.5 m | 100, 100, 100 % |
| day | VER-1_1101_1124_H100a | 3.0 m/s, 13.6 km, 19 ms | 0.0 / 0.0 % | 0.3; 0.0; 0.0 % | 6.1; 1.6; 0.3; 0.0 % | 0 | 29, 0 | 2.4 / 4.1 / 4.3 m | 5.7 / 12.3 / 14.2 m | 14.1 / 29.7 / 45.8 m | 86, 93, 97 % |
| day | VER-2_1023_1101_H100a | 7.2 m/s, 6.6 km, 12 ms | 0.0 / 0.0 % | 3.5; 0.0; 0.0 % | 0.2; 0.0; 0.0; 0.0 % | 0 | 46, 0 | 1.6 / 3.4 / 3.8 m | 4.0 / 9.0 / 11.6 m | 11.8 / 26.3 / 32.1 m | 83, 93, 98 % |
| day | VER-2_1023_1124_H100a | 2.7 m/s, 13.4 km, 20 ms | 0.0 / 0.0 % | 0.3; 0.0; 0.0 % | 1.3; 0.0; 0.0; 0.0 % | 0 | 28, 0 | 0.6 / 1.0 / 1.4 m | 2.4 / 3.6 / 3.9 m | 7.8 / 16.2 / 19.1 m | 100, 100, 100 % |
| day | VER-2_1101_1124_H100a | 5.4 m/s, 18.7 km, 11 ms | 0.3 / 0.0 % | 0.3; 0.0; 0.0 % | 3.1; 0.6; 0.0; 0.0 % | 0 | 33, 0 | 0.9 / 1.6 / 1.6 m | 3.5 / 5.2 / 5.5 m | 13.5 / 17.8 / 21.0 m | 100, 100, 100 % |
| day | VER-4_1023_1101_H100a | 6.8 m/s, 5.8 km, 13 ms | 0.0 / 0.0 % | 4.7; 0.0; 0.0 % | 4.1; 0.9; 0.0; 0.0 % | 0 | 32, 0 | 0.8 / 1.5 / 2.0 m | 3.0 / 5.8 / 6.2 m | 11.3 / 20.1 / 22.0 m | 100, 100, 100 % |
| day | VER-4_1023_1124_H100a | 3.3 m/s, 12.0 km, 14 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 5.5; 0.0; 0.0; 0.0 % | 0 | 27, 0 | 1.1 / 3.6 / 4.7 m | 4.6 / 11.1 / 14.3 m | 18.3 / 31.5 / 34.6 m | 96, 96, 93 % |
| day | VER-4_1101_1124_H100a | 4.8 m/s, 8.1 km, 15 ms | 0.0 / 0.0 % | 1.6; 0.0; 0.0 % | 1.1; 0.6; 0.0; 0.0 % | 0 | 34, 0 | 0.7 / 1.6 / 1.8 m | 2.4 / 4.6 / 5.0 m | 8.0 / 15.5 / 16.0 m | 100, 100, 100 % |
| dusk | VER-2_1023_1101_H100a | 4.1 m/s, 5.6 km, 6 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 2.6; 0.6; 0.3; 0.0 % | 0 | 32, 0 | 2.8 / 5.0 / 5.2 m | 6.8 / 13.7 / 14.1 m | 12.2 / 35.2 / 36.4 m | 59, 81, 94 % |
| dusk | VER-2_1023_1124_H100a | 4.0 m/s, 4.6 km, 15 ms | 0.0 / 0.0 % | 0.6; 0.0; 0.0 % | 0.0; 0.0; 0.0; 0.0 % | 0 | 31, 0 | 1.1 / 2.3 / 2.7 m | 3.3 / 7.3 / 9.0 m | 10.1 / 22.1 / 26.7 m | 100, 100, 100 % |
| dusk | VER-2_1101_1124_H100a | 5.7 m/s, 3.6 km, 14 ms | 0.0 / 0.0 % | 1.7; 0.0; 0.0 % | 3.9; 0.8; 0.6; 0.0 % | 0 | 33, 0 | 0.6 / 1.6 / 2.0 m | 3.0 / 5.4 / 6.3 m | 12.5 / 18.8 / 19.5 m | 100, 100, 100 % |
| dusk | VER-4_1023_1101_H100a | 5.2 m/s, 9.6 km, 15 ms | 0.0 / 0.0 % | 1.8; 0.0; 0.0 % | 1.8; 0.9; 0.0; 0.0 % | 0 | 30, 0 | 0.8 / 1.5 / 1.8 m | 2.7 / 6.1 / 7.5 m | 10.6 / 24.1 / 27.3 m | 100, 100, 100 % |
| dusk | VER-4_1023_1124_H100a | 2.1 m/s, 4.0 km, 18 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 4.8; 2.7; 1.0; 0.0 % | 0 | 27, 0 | 0.9 / 3.5 / 4.7 m | 4.1 / 9.9 / 14.3 m | 17.1 / 33.0 / 34.9 m | 96, 96, 96 % |
| dusk | VER-4_1101_1124_H100a | 0.7 m/s, 6.3 km, 11 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 1.9; 1.1; 0.6; 0.0 % | 0 | 34, 0 | 0.5 / 1.4 / 2.2 m | 1.6 / 4.2 / 8.1 m | 6.6 / 14.9 / 26.7 m | 100, 100, 100 % |
| winter | VER-2_1023_1101_H100a | 2.6 m/s, 3.6 km, 20 ms | 37.1 / 25.6 % | 0.0; 0.0; 0.0 % | 5.8; 4.5; 2.6; 0.0 % | 0 | 20, 9 | 2.2 / 3.7 / 4.0 m | 6.1 / 11.0 / 11.7 m | 13.4 / 32.4 / 32.7 m | 100, 100, 100 % |
| winter | VER-2_1023_1124_H100a | 0.0 m/s, 3.8 km, 16 ms | 41.5 / 33.2 % | 0.0; 0.0; 0.0 % | 3.7; 3.3; 1.7; 0.0 % | 0 | 17, 11 | 0.8 / 1.4 / 2.6 m | 2.6 / 6.1 / 9.0 m | 8.8 / 23.6 / 27.4 m | 100, 100, 100 % |
| winter | VER-2_1101_1124_H100a | 3.5 m/s, 3.8 km, 8 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 1.4; 0.3; 0.0; 0.0 % | 0 | 33, 0 | 0.7 / 1.4 / 1.8 m | 2.8 / 4.7 / 5.2 m | 11.0 / 17.0 / 18.5 m | 100, 100, 100 % |
| winter | VER-4_1023_1101_H100a | 2.1 m/s, 2.0 km, 11 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 1.2; 0.9; 0.0; 0.0 % | 0 | 30, 0 | 0.9 / 1.5 / 1.6 m | 2.9 / 5.1 / 6.5 m | 9.4 / 19.9 / 22.0 m | 100, 100, 100 % |
| winter | VER-4_1023_1124_H100a | 3.4 m/s, 5.7 km, 5 ms | 1.4 / 0.0 % | 0.0; 0.0; 0.0 % | 4.8; 1.0; 0.0; 0.0 % | 0 | 27, 0 | 1.1 / 3.8 / 4.6 m | 4.8 / 10.3 / 13.6 m | 18.0 / 30.4 / 31.0 m | 93, 96, 100 % |
| winter | VER-4_1101_1124_H100a | 0.4 m/s, 1.6 km, 12 ms | 0.0 / 0.0 % | 0.0; 0.0; 0.0 % | 2.7; 1.4; 0.0; 0.0 % | 0 | 34, 0 | 0.7 / 1.5 / 1.6 m | 2.0 / 5.0 / 5.7 m | 6.9 / 15.4 / 19.9 m | 100, 100, 100 % |
| monsoon | VER-2_1023_1101_H100a | 7.0 m/s, 7.1 km, 13 ms | 0.0 / 0.0 % | 4.6; 0.0; 0.0 % | 0.2; 0.2; 0.0; 0.0 % | 0 | 46, 0 | 1.6 / 3.5 / 3.5 m | 4.2 / 9.8 / 11.8 m | 12.4 / 28.6 / 33.4 m | 76, 87, 93 % |
| monsoon | VER-2_1023_1124_H100a | 8.0 m/s, 5.9 km, 17 ms | 22.5 / 0.0 % | 15.8; 0.6; 0.0 % | 0.2; 0.0; 0.0; 0.0 % | 0 | 48, 0 | 0.9 / 1.7 / 1.9 m | 3.1 / 5.1 / 5.2 m | 10.4 / 18.8 / 19.8 m | 100, 100, 100 % |
| monsoon | VER-2_1101_1124_H100a | 5.1 m/s, 6.8 km, 13 ms | 0.3 / 0.0 % | 1.1; 0.0; 0.0 % | 3.4; 0.0; 0.0; 0.0 % | 0 | 33, 0 | 0.9 / 2.2 / 2.4 m | 3.2 / 7.1 / 8.2 m | 11.3 / 20.6 / 25.7 m | 100, 100, 100 % |
| monsoon | VER-4_1023_1101_H100a | 7.2 m/s, 5.9 km, 6 ms | 0.5 / 0.0 % | 0.0; 0.0; 0.0 % | 1.4; 0.8; 0.3; 0.0 % | 0 | 34, 0 | 1.0 / 2.3 / 2.7 m | 3.0 / 7.0 / 8.5 m | 10.6 / 21.2 / 22.0 m | 100, 100, 100 % |
| monsoon | VER-4_1023_1124_H100a | 4.2 m/s, 7.1 km, 17 ms | 15.3 / 0.0 % | 0.3; 0.0; 0.0 % | 7.2; 1.4; 0.0; 0.0 % | 0 | 27, 0 | 1.0 / 3.6 / 4.7 m | 4.7 / 11.6 / 14.1 m | 17.3 / 32.5 / 34.1 m | 96, 96, 96 % |
| monsoon | VER-4_1101_1124_H100a | 5.0 m/s, 5.9 km, 7 ms | 16.2 / 0.0 % | 0.0; 0.0; 0.0 % | 6.3; 0.3; 0.0; 0.0 % | 0 | 34, 0 | 0.7 / 1.4 / 1.5 m | 2.5 / 4.6 / 5.7 m | 7.9 / 14.9 / 19.5 m | 100, 100, 100 % |
| hard | VER-1_1023_1101_H100a | 11.0 m/s, 1.9 km, 44 ms | 15.7 / 18.8 % | 72.1; 37.6; 5.2 % | 30.9; 1.8; 0.2; 0.0 % | 0 | 47, 10 | 0.8 / 1.6 / 1.8 m | 3.1 / 5.5 / 7.1 m | 10.4 / 20.5 / 23.1 m | 100, 100, 100 % |
| hard | VER-1_1023_1124_H100a | 8.4 m/s, 1.6 km, 49 ms | 4.0 / 1.1 % | 78.6; 40.3; 16.9 % | 28.0; 3.7; 0.0; 0.0 % | 0 | 52, 0 | 0.8 / 2.0 / 2.6 m | 3.2 / 7.0 / 9.3 m | 11.1 / 24.0 / 33.0 m | 100, 100, 100 % |
| hard | VER-1_1101_1124_H100a | 11.8 m/s, 3.5 km, 30 ms | 6.7 / 1.5 % | 69.1; 30.9; 3.4 % | 11.9; 0.8; 0.0; 0.0 % | 0 | 57, 0 | 0.8 / 2.3 / 3.8 m | 3.2 / 8.4 / 15.5 m | 11.9 / 30.9 / 59.0 m | 98, 98, 98 % |
| hard | VER-2_1023_1101_H100a | 10.8 m/s, 2.4 km, 31 ms | 2.2 / 0.0 % | 75.1; 31.8; 9.4 % | 10.5; 0.3; 0.0; 0.0 % | 0 | 57, 0 | 1.1 / 2.5 / 2.7 m | 4.0 / 7.4 / 8.8 m | 10.9 / 23.8 / 27.5 m | 98, 100, 100 % |
| hard | VER-2_1023_1124_H100a | 10.8 m/s, 3.9 km, 31 ms | 1.3 / 0.0 % | 71.8; 37.3; 11.4 % | 11.5; 0.7; 0.0; 0.0 % | 0 | 57, 0 | 1.3 / 2.5 / 2.9 m | 3.7 / 7.4 / 8.7 m | 11.0 / 19.8 / 23.8 m | 100, 100, 100 % |
| hard | VER-2_1101_1124_H100a | 9.1 m/s, 3.5 km, 21 ms | 4.2 / 0.0 % | 50.1; 18.9; 11.0 % | 11.2; 4.0; 1.9; 0.0 % | 0 | 40, 0 | 1.2 / 2.7 / 3.2 m | 4.4 / 8.5 / 10.1 m | 15.4 / 26.7 / 27.3 m | 98, 100, 100 % |
| hard | VER-4_1023_1101_H100a | 9.2 m/s, 3.4 km, 24 ms | 18.4 / 6.5 % | 42.0; 11.4; 3.4 % | 18.2; 3.6; 0.7; 0.0 % | 0 | 36, 3 | 0.9 / 2.6 / 3.2 m | 3.7 / 7.8 / 9.9 m | 15.0 / 25.2 / 27.5 m | 97, 100, 100 % |
| hard | VER-4_1023_1124_H100a | 9.7 m/s, 1.7 km, 22 ms | 16.0 / 7.5 % | 44.2; 14.5; 2.7 % | 6.9; 0.7; 0.0; 0.0 % | 0 | 40, 3 | 1.0 / 2.3 / 2.9 m | 4.0 / 8.8 / 10.9 m | 12.1 / 33.4 / 38.6 m | 100, 100, 98 % |
| hard | VER-4_1101_1124_H100a | 8.6 m/s, 2.7 km, 30 ms | 11.4 / 8.9 % | 55.6; 27.6; 15.4 % | 7.0; 1.1; 0.0; 0.0 % | 0 | 47, 5 | 1.0 / 1.9 / 2.3 m | 3.4 / 6.5 / 7.6 m | 11.3 / 23.5 / 28.0 m | 100, 100, 100 % |
