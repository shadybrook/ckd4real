# Bad odometry, wave sites

Stored gust flights replayed: L1 48, L2 48, L3 48. Round 12 is in use; round 17 without strips. Bound: the site's certificate.

## Heading drift and scale error

Kept = all stored matches; near = without those at frames where the filter's own prediction is over 60 m off.

| Case | Flights | Available, round 12 kept / near | Hazardous 12: kept / near | Misleading 12: kept / near | Prediction off, median / worst 95 % / max (m) | Frames over 60 m | Flights with one | Hazardous under attack, 12 | Round 17: available, hazardous, misleading, under attack (kept) |
|---|---|---|---|---|---|---|---|---|---|
| as stored, L1 | 48 | 42.5 % / 42.5 % | 0 / 0 | 0 / 0 | 2.7 / 34 / 38 | 0.0 % | 0 | 1233 | 42.2 %, 0, 0, 414 |
| as stored, L2 | 48 | 43.9 % / 43.9 % | 0 / 0 | 0 / 0 | 1.9 / 34 / 38 | 0.0 % | 0 | 1588 | 43.9 %, 0, 0, 346 |
| as stored, L3 | 48 | 41.4 % / 41.4 % | 0 / 0 | 0 / 0 | 2.4 / 80 / 81 | 0.7 % | 1 | 1173 | 39.8 %, 0, 0, 99 |
| heading 2, L1 | 48 | 33.0 % / 33.0 % | 0 / 0 | 0 / 0 | 4.0 / 48 / 49 | 0.0 % | 0 | 1082 | 32.6 %, 0, 0, 320 |
| heading 2, L2 | 48 | 34.1 % / 34.1 % | 0 / 0 | 0 / 0 | 5.0 / 57 / 58 | 0.0 % | 0 | 1242 | 34.0 %, 0, 0, 252 |
| heading 2, L3 | 48 | 24.1 % / 24.1 % | 0 / 0 | 0 / 0 | 25.1 / 184 / 187 | 20.1 % | 23 | 738 | 21.9 %, 0, 0, 204 |
| heading 4, L1 | 48 | 13.4 % / 13.4 % | 0 / 0 | 0 / 0 | 18.6 / 74 / 76 | 2.2 % | 9 | 432 | 12.7 %, 0, 0, 259 |
| heading 4, L2 | 48 | 13.7 % / 13.7 % | 0 / 0 | 0 / 42 | 20.9 / 93 / 94 | 5.7 % | 19 | 473 | 13.3 %, 0, 0, 245 |
| heading 4, L3 | 48 | 7.9 % / 7.9 % | 0 / 0 | 197 / 9573 | 64.2 / 410 / 417 | 54.1 % | 48 | 186 | 7.3 %, 0, 170, 16 |
| scale 2x, L1 | 48 | 41.2 % / 41.2 % | 0 / 0 | 0 / 0 | 2.7 / 35 / 39 | 0.0 % | 0 | 1343 | 40.2 %, 0, 0, 243 |
| scale 2x, L2 | 48 | 42.6 % / 42.6 % | 0 / 0 | 0 / 0 | 2.2 / 36 / 39 | 0.0 % | 0 | 1666 | 42.6 %, 0, 0, 340 |
| scale 2x, L3 | 48 | 41.5 % / 41.5 % | 0 / 0 | 0 / 0 | 2.3 / 80 / 82 | 0.7 % | 1 | 1124 | 39.8 %, 0, 0, 86 |
| scale 5x, L1 | 48 | 36.4 % / 36.4 % | 0 / 0 | 0 / 0 | 3.2 / 46 / 47 | 0.0 % | 0 | 1167 | 35.6 %, 0, 0, 227 |
| scale 5x, L2 | 48 | 38.3 % / 38.3 % | 0 / 0 | 0 / 0 | 3.1 / 47 / 48 | 0.0 % | 0 | 1398 | 37.1 %, 0, 0, 236 |
| scale 5x, L3 | 48 | 39.7 % / 39.7 % | 0 / 0 | 0 / 0 | 3.0 / 82 / 83 | 1.0 % | 1 | 848 | 38.0 %, 0, 0, 101 |

## Dropouts

Three starts per flight, one dropout per run, all levels together. Safe = the level was under 15 m just before. O3 = dropouts whose level one second in is NOT above the level before.

| Dropout | Matches while it lasts | Runs (safe before) | Hazardous 12 / 17 | of these during it | Misleading 12 / 17 | O3 missed 12 / 17 | Safe before: level before -> after 1 s -> at the end, median (m), 12 | Error added in it, median / max (m) |
|---|---|---|---|---|---|---|---|---|
| dropout 5 s, frozen | kept | 432 (191) | 183 / 158 | 75 / 67 | 1528 / 1017 | 188 / 185 | 11.9 -> 12.0 -> 38.4 | 31 / 85 |
| dropout 5 s, frozen | blind | 432 (191) | 1188 / 1180 | 943 / 943 | 3030 / 2609 | 0 / 3 | 11.9 -> 12.0 -> 12.3 | 31 / 85 |
| dropout 5 s, carried on | kept | 432 (191) | 0 / 0 | 0 / 0 | 73 / 54 | 169 / 170 | 11.9 -> 11.9 -> 12.0 | 2 / 20 |
| dropout 5 s, carried on | blind | 432 (191) | 5 / 5 | 5 / 5 | 50 / 50 | 25 / 27 | 11.9 -> 12.1 -> 13.2 | 2 / 20 |
| dropout 10 s, frozen | kept | 432 (191) | 278 / 167 | 180 / 133 | 3028 / 2016 | 188 / 185 | 11.9 -> 12.0 -> 67.5 | 69 / 173 |
| dropout 10 s, frozen | blind | 432 (191) | 2835 / 2819 | 2607 / 2598 | 6812 / 5959 | 0 / 3 | 11.9 -> 12.0 -> 12.6 | 69 / 173 |
| dropout 10 s, carried on | kept | 432 (191) | 95 / 92 | 57 / 57 | 448 / 418 | 169 / 170 | 11.9 -> 11.9 -> 23.4 | 12 / 74 |
| dropout 10 s, carried on | blind | 432 (191) | 320 / 320 | 289 / 289 | 1209 / 1186 | 25 / 27 | 11.9 -> 12.1 -> 14.7 | 13 / 81 |
| dropout 30 s, frozen | kept | 432 (191) | 315 / 173 | 315 / 173 | 9662 / 7219 | 188 / 185 | 11.9 -> 12.0 -> 214.8 | 210 / 425 |
| dropout 30 s, frozen | blind | 432 (191) | 9347 / 9276 | 9102 / 9053 | 25292 / 22758 | 0 / 3 | 11.9 -> 12.0 -> 13.8 | 210 / 425 |
| dropout 30 s, carried on | kept | 432 (191) | 124 / 106 | 124 / 106 | 4941 / 3592 | 169 / 170 | 11.9 -> 11.9 -> 139.6 | 129 / 490 |
| dropout 30 s, carried on | blind | 432 (191) | 1006 / 1000 | 997 / 991 | 13491 / 12077 | 25 / 27 | 11.9 -> 12.1 -> 23.7 | 129 / 503 |

## Marks

- round12, main bound: O1 MISSED (drift and scale 0, dropouts 15696), O2 MISSED (9812, 69564), O3 MISSED (1146 of 5184 dropouts, 75 of them without matches)
- round17, main bound: O1 MISSED (drift and scale 0, dropouts 15296), O2 MISSED (9785, 58955), O3 MISSED (1155 of 5184 dropouts, 90 of them without matches)

Every 'near' run settled: True.

Five worst runs, round 12:
- r123 flight 13301, L1, dropout 30 s, frozen, matches blind: 84 hazardous, 101 misleading of 309 frames, largest error while called safe 353 m
- r101 flight 11101, L1, dropout 30 s, frozen, matches blind: 73 hazardous, 111 misleading of 363 frames, largest error while called safe 143 m
- r121 flight 13101, L2, dropout 30 s, frozen, matches blind: 72 hazardous, 212 misleading of 326 frames, largest error while called safe 308 m
- r128 flight 13801, L3, dropout 30 s, frozen, matches blind: 71 hazardous, 133 misleading of 1239 frames, largest error while called safe 88 m
- r135 flight 14501, L3, dropout 30 s, frozen, matches blind: 71 hazardous, 74 misleading of 1073 frames, largest error while called safe 77 m
