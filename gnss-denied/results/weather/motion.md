# Moving ground: a false speed in the odometry

Round 12, 144 stored Veraval flights (48 clear, 48 with 15 %, 48 with 30 % water), 3888 runs, one stretch each. Speed 0 = the flight as stored, each once.

## Map bound: fixed 4 m

| Ground | Length | Added speed | Runs | Available | Hazardous outputs (runs with one) | Misleading outputs (runs with one) | Largest error when available (m) | Error added at the end of the stretch, median / max (m) | Level there, median (m) | Prediction over 60 m: runs, hazardous without those matches |
|---|---|---|---|---|---|---|---|---|---|---|
| clear | 0 s | 0.0 m/s | 48 | 40.5 % | 0 (0) | 0 (0) | 7.1 | - | - | - |
| clear | 10 s | 0.1 m/s | 144 | 41.1 % | 0 (0) | 0 (0) | 7.3 | 0.1 / 1.0 | 15.5 | 0, 0 |
| clear | 10 s | 0.2 m/s | 144 | 41.3 % | 0 (0) | 0 (0) | 7.5 | 0.2 / 2.0 | 15.5 | 0, 0 |
| clear | 10 s | 0.5 m/s | 144 | 35.6 % | 0 (0) | 0 (0) | 8.5 | 1.0 / 10.7 | 16.3 | 0, 0 |
| clear | 30 s | 0.1 m/s | 144 | 41.4 % | 0 (0) | 0 (0) | 7.4 | 0.1 / 3.0 | 15.9 | 0, 0 |
| clear | 30 s | 0.2 m/s | 144 | 39.9 % | 0 (0) | 0 (0) | 8.5 | 0.4 / 43.3 | 16.3 | 0, 0 |
| clear | 30 s | 0.5 m/s | 144 | 19.2 % | 0 (0) | 4 (1) | 13.9 | 8.5 / 52.3 | 29.7 | 0, 0 |
| clear | 60 s | 0.1 m/s | 144 | 41.1 % | 0 (0) | 0 (0) | 8.0 | 0.3 / 9.3 | 16.4 | 0, 0 |
| clear | 60 s | 0.2 m/s | 144 | 33.8 % | 0 (0) | 0 (0) | 9.3 | 2.1 / 48.8 | 34.9 | 0, 0 |
| clear | 60 s | 0.5 m/s | 144 | 17.2 % | 0 (0) | 19 (2) | 13.9 | 23.2 / 66.7 | 47.2 | 3, 0 |
| F15 | 0 s | 0.0 m/s | 48 | 26.7 % | 0 (0) | 0 (0) | 6.6 | - | - | - |
| F15 | 10 s | 0.1 m/s | 144 | 27.1 % | 0 (0) | 0 (0) | 7.1 | 0.1 / 1.0 | 22.7 | 0, 0 |
| F15 | 10 s | 0.2 m/s | 144 | 27.1 % | 0 (0) | 0 (0) | 7.2 | 0.3 / 2.0 | 22.6 | 0, 0 |
| F15 | 10 s | 0.5 m/s | 144 | 24.9 % | 0 (0) | 0 (0) | 9.5 | 1.3 / 5.0 | 22.6 | 0, 0 |
| F15 | 30 s | 0.1 m/s | 144 | 27.1 % | 0 (0) | 0 (0) | 7.3 | 0.2 / 3.0 | 27.7 | 0, 0 |
| F15 | 30 s | 0.2 m/s | 144 | 25.7 % | 0 (0) | 0 (0) | 8.6 | 0.7 / 10.0 | 28.2 | 0, 0 |
| F15 | 30 s | 0.5 m/s | 144 | 13.2 % | 0 (0) | 0 (0) | 13.3 | 8.7 / 18.7 | 35.1 | 0, 0 |
| F15 | 60 s | 0.1 m/s | 144 | 27.1 % | 0 (0) | 0 (0) | 7.7 | 0.6 / 9.0 | 36.8 | 0, 0 |
| F15 | 60 s | 0.2 m/s | 144 | 23.9 % | 0 (0) | 0 (0) | 9.3 | 2.6 / 18.0 | 42.8 | 0, 0 |
| F15 | 60 s | 0.5 m/s | 144 | 12.1 % | 0 (0) | 21 (1) | 14.1 | 22.7 / 37.6 | 52.6 | 4, 0 |
| F30 | 0 s | 0.0 m/s | 48 | 14.8 % | 0 (0) | 0 (0) | 7.4 | - | - | - |
| F30 | 10 s | 0.1 m/s | 144 | 14.9 % | 0 (0) | 0 (0) | 7.4 | 0.0 / 1.0 | 170.6 | 0, 0 |
| F30 | 10 s | 0.2 m/s | 144 | 15.1 % | 0 (0) | 0 (0) | 7.5 | 0.1 / 2.3 | 170.5 | 0, 0 |
| F30 | 10 s | 0.5 m/s | 144 | 14.5 % | 0 (0) | 0 (0) | 9.0 | 1.3 / 5.0 | 170.4 | 0, 0 |
| F30 | 30 s | 0.1 m/s | 144 | 14.7 % | 0 (0) | 0 (0) | 7.6 | 0.2 / 5.6 | 97.0 | 0, 0 |
| F30 | 30 s | 0.2 m/s | 144 | 14.0 % | 0 (0) | 0 (0) | 8.6 | 0.8 / 9.7 | 109.9 | 0, 0 |
| F30 | 30 s | 0.5 m/s | 144 | 8.7 % | 0 (0) | 0 (0) | 12.1 | 7.2 / 17.5 | 143.4 | 0, 0 |
| F30 | 60 s | 0.1 m/s | 144 | 14.6 % | 0 (0) | 0 (0) | 8.6 | 0.6 / 7.5 | 58.2 | 0, 0 |
| F30 | 60 s | 0.2 m/s | 144 | 13.3 % | 0 (0) | 0 (0) | 10.5 | 2.6 / 14.9 | 61.2 | 0, 0 |
| F30 | 60 s | 0.5 m/s | 144 | 7.2 % | 4 (1) | 50 (3) | 16.0 | 21.0 / 38.1 | 120.3 | 5, 0 |

## Map bound: the map check's own bound

| Ground | Length | Added speed | Runs | Available | Hazardous outputs (runs with one) | Misleading outputs (runs with one) | Largest error when available (m) | Error added at the end of the stretch, median / max (m) | Level there, median (m) | Prediction over 60 m: runs, hazardous without those matches |
|---|---|---|---|---|---|---|---|---|---|---|
| clear | 0 s | 0.0 m/s | 48 | 28.5 % | 0 (0) | 0 (0) | 7.1 | - | - | - |
| clear | 10 s | 0.1 m/s | 144 | 29.1 % | 0 (0) | 0 (0) | 7.3 | 0.1 / 1.0 | 17.9 | 0, 0 |
| clear | 10 s | 0.2 m/s | 144 | 29.3 % | 0 (0) | 0 (0) | 7.5 | 0.2 / 2.0 | 17.9 | 0, 0 |
| clear | 10 s | 0.5 m/s | 144 | 25.5 % | 0 (0) | 0 (0) | 8.3 | 1.0 / 10.7 | 18.5 | 0, 0 |
| clear | 30 s | 0.1 m/s | 144 | 29.7 % | 0 (0) | 0 (0) | 7.4 | 0.1 / 3.0 | 17.1 | 0, 0 |
| clear | 30 s | 0.2 m/s | 144 | 28.8 % | 0 (0) | 0 (0) | 8.2 | 0.5 / 43.3 | 17.4 | 0, 0 |
| clear | 30 s | 0.5 m/s | 144 | 14.7 % | 0 (0) | 0 (0) | 10.7 | 7.8 / 52.3 | 29.7 | 0, 0 |
| clear | 60 s | 0.1 m/s | 144 | 29.8 % | 0 (0) | 0 (0) | 7.4 | 0.3 / 9.3 | 18.0 | 0, 0 |
| clear | 60 s | 0.2 m/s | 144 | 24.9 % | 0 (0) | 0 (0) | 8.8 | 1.9 / 48.8 | 35.3 | 0, 0 |
| clear | 60 s | 0.5 m/s | 144 | 12.4 % | 0 (0) | 0 (0) | 13.7 | 22.5 / 66.7 | 47.6 | 3, 0 |
| F15 | 0 s | 0.0 m/s | 48 | 17.7 % | 0 (0) | 0 (0) | 6.3 | - | - | - |
| F15 | 10 s | 0.1 m/s | 144 | 18.0 % | 0 (0) | 0 (0) | 6.6 | 0.1 / 1.0 | 24.8 | 0, 0 |
| F15 | 10 s | 0.2 m/s | 144 | 18.0 % | 0 (0) | 0 (0) | 6.9 | 0.3 / 2.0 | 24.8 | 0, 0 |
| F15 | 10 s | 0.5 m/s | 144 | 17.2 % | 0 (0) | 0 (0) | 8.1 | 1.3 / 5.0 | 24.7 | 0, 0 |
| F15 | 30 s | 0.1 m/s | 144 | 18.2 % | 0 (0) | 0 (0) | 6.9 | 0.2 / 3.0 | 27.8 | 0, 0 |
| F15 | 30 s | 0.2 m/s | 144 | 17.4 % | 0 (0) | 0 (0) | 8.3 | 0.7 / 10.0 | 28.8 | 0, 0 |
| F15 | 30 s | 0.5 m/s | 144 | 9.6 % | 0 (0) | 0 (0) | 10.5 | 8.3 / 18.7 | 36.4 | 0, 0 |
| F15 | 60 s | 0.1 m/s | 144 | 18.3 % | 0 (0) | 0 (0) | 7.1 | 0.6 / 9.0 | 37.9 | 0, 0 |
| F15 | 60 s | 0.2 m/s | 144 | 16.9 % | 0 (0) | 0 (0) | 8.7 | 2.3 / 18.0 | 42.3 | 0, 0 |
| F15 | 60 s | 0.5 m/s | 144 | 8.4 % | 0 (0) | 0 (0) | 13.4 | 21.9 / 37.6 | 53.9 | 4, 0 |
| F30 | 0 s | 0.0 m/s | 48 | 9.8 % | 0 (0) | 0 (0) | 6.1 | - | - | - |
| F30 | 10 s | 0.1 m/s | 144 | 9.9 % | 0 (0) | 0 (0) | 6.3 | 0.0 / 1.0 | 170.8 | 0, 0 |
| F30 | 10 s | 0.2 m/s | 144 | 10.1 % | 0 (0) | 0 (0) | 6.6 | 0.1 / 2.3 | 170.7 | 0, 0 |
| F30 | 10 s | 0.5 m/s | 144 | 9.6 % | 0 (0) | 0 (0) | 7.7 | 1.3 / 5.0 | 170.5 | 0, 0 |
| F30 | 30 s | 0.1 m/s | 144 | 9.9 % | 0 (0) | 0 (0) | 6.4 | 0.2 / 5.6 | 101.2 | 0, 0 |
| F30 | 30 s | 0.2 m/s | 144 | 9.4 % | 0 (0) | 0 (0) | 7.0 | 0.8 / 9.7 | 112.0 | 0, 0 |
| F30 | 30 s | 0.5 m/s | 144 | 6.1 % | 0 (0) | 0 (0) | 9.8 | 6.9 / 17.5 | 145.4 | 0, 0 |
| F30 | 60 s | 0.1 m/s | 144 | 9.8 % | 0 (0) | 0 (0) | 6.4 | 0.6 / 7.5 | 58.4 | 0, 0 |
| F30 | 60 s | 0.2 m/s | 144 | 8.7 % | 0 (0) | 0 (0) | 7.8 | 2.6 / 14.9 | 61.2 | 0, 0 |
| F30 | 60 s | 0.5 m/s | 144 | 5.1 % | 4 (1) | 19 (1) | 16.0 | 20.2 / 38.1 | 120.3 | 5, 0 |

## Mark

- M1, main bound: MISSED (4 hazardous outputs in 1 of 3888 runs). Misleading: 94 in 7 runs. Hazardous at: 0.5 m/s for 60 s.
- M1, check bound: MISSED (4 hazardous outputs in 1 of 3888 runs). Misleading: 19 in 1 runs. Hazardous at: 0.5 m/s for 60 s.

Five worst runs:
- VER-2_1023_1124_100c flight 201120, F30, main bound, 0.5 m/s for 60 s from 70 s towards 342 deg: 4 hazardous, 19 misleading of 388; 120 raw matches in the stretch, before the gates; largest error when available 16.0 m
- VER-2_1023_1124_100c flight 201120, F30, check bound, 0.5 m/s for 60 s from 70 s towards 342 deg: 4 hazardous, 19 misleading of 388; 120 raw matches in the stretch, before the gates; largest error when available 16.0 m
- VER-3_1023_1124_100d flight 202130, F15, main bound, 0.5 m/s for 60 s from 38 s towards 192 deg: 0 hazardous, 21 misleading of 321; 120 raw matches in the stretch, before the gates; largest error when available 14.1 m
- VER-3_1023_1124_100d flight 202130, F30, main bound, 0.5 m/s for 60 s from 38 s towards 192 deg: 0 hazardous, 19 misleading of 321; 120 raw matches in the stretch, before the gates; largest error when available 14.1 m
- VER-3_1023_1124_100d flight 202130, clear, main bound, 0.5 m/s for 60 s from 38 s towards 192 deg: 0 hazardous, 15 misleading of 321; 120 raw matches in the stretch, before the gates; largest error when available 10.9 m
