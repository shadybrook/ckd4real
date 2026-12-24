# Bad odometry, Veraval

Stored gust flights replayed: L1 48, L2 48, L3 48. Round 12 is in use; round 17 without strips. Bound: fixed 4 m; the map check's own bound where named.

## Heading drift and scale error

Kept = all stored matches; near = without those at frames where the filter's own prediction is over 60 m off.

| Case | Flights | Available, round 12 kept / near | Hazardous 12: kept / near | Misleading 12: kept / near | Prediction off, median / worst 95 % / max (m) | Frames over 60 m | Flights with one | Hazardous under attack, 12 | Round 17: available, hazardous, misleading, under attack (kept) |
|---|---|---|---|---|---|---|---|---|---|
| as stored, L1 | 48 | 40.8 % / 40.8 % | 0 / 0 | 0 / 0 | 4.0 / 39 / 40 | 0.0 % | 0 | 1661 | 40.6 %, 0, 0, 405 |
| as stored, L2 | 48 | 42.1 % / 42.1 % | 0 / 0 | 0 / 0 | 4.6 / 40 / 40 | 0.0 % | 0 | 1770 | 41.7 %, 0, 0, 528 |
| as stored, L3 | 48 | 31.6 % / 31.6 % | 0 / 0 | 0 / 0 | 5.4 / 45 / 46 | 0.0 % | 0 | 3041 | 31.5 %, 0, 0, 438 |
| heading 2, L1 | 48 | 28.6 % / 28.6 % | 0 / 0 | 0 / 0 | 8.0 / 57 / 57 | 0.0 % | 0 | 1948 | 27.6 %, 0, 0, 690 |
| heading 2, L2 | 48 | 25.8 % / 25.8 % | 0 / 0 | 0 / 0 | 7.2 / 57 / 61 | 0.0 % | 1 | 1989 | 24.8 %, 0, 0, 746 |
| heading 2, L3 | 48 | 13.3 % / 13.3 % | 0 / 0 | 0 / 0 | 32.1 / 162 / 164 | 27.6 % | 40 | 1613 | 12.6 %, 0, 0, 533 |
| heading 4, L1 | 48 | 11.5 % / 11.5 % | 0 / 0 | 0 / 0 | 21.0 / 89 / 89 | 5.1 % | 13 | 808 | 11.0 %, 0, 0, 520 |
| heading 4, L2 | 48 | 10.6 % / 10.6 % | 0 / 0 | 0 / 0 | 25.9 / 89 / 93 | 8.0 % | 23 | 607 | 9.5 %, 0, 0, 366 |
| heading 4, L3 | 48 | 4.0 % / 4.0 % | 0 / 0 | 575 / 11160 | 80.3 / 319 / 321 | 59.7 % | 48 | 538 | 3.8 %, 0, 540, 215 |
| scale 2x, L1 | 48 | 34.9 % / 34.9 % | 0 / 0 | 0 / 0 | 5.0 / 45 / 45 | 0.0 % | 0 | 1863 | 34.7 %, 0, 0, 419 |
| scale 2x, L2 | 48 | 36.6 % / 36.6 % | 0 / 0 | 0 / 0 | 5.0 / 45 / 45 | 0.0 % | 0 | 2031 | 36.2 %, 0, 0, 525 |
| scale 2x, L3 | 48 | 29.8 % / 29.8 % | 0 / 0 | 0 / 0 | 5.8 / 47 / 51 | 0.0 % | 0 | 2911 | 29.7 %, 0, 0, 421 |
| scale 5x, L1 | 48 | 17.9 % / 17.9 % | 0 / 0 | 0 / 0 | 8.5 / 61 / 61 | 0.3 % | 1 | 2930 | 17.4 %, 0, 0, 385 |
| scale 5x, L2 | 48 | 22.5 % / 22.5 % | 0 / 0 | 0 / 0 | 7.2 / 61 / 61 | 0.2 % | 1 | 2863 | 21.6 %, 0, 0, 370 |
| scale 5x, L3 | 48 | 24.7 % / 24.7 % | 0 / 0 | 0 / 0 | 6.5 / 62 / 66 | 0.3 % | 1 | 3156 | 24.0 %, 0, 0, 752 |

## Dropouts

Three starts per flight, one dropout per run, all levels together. Safe = the level was under 15 m just before. O3 = dropouts whose level one second in is NOT above the level before.

| Dropout | Matches while it lasts | Runs (safe before) | Hazardous 12 / 17 | of these during it | Misleading 12 / 17 | O3 missed 12 / 17 | Safe before: level before -> after 1 s -> at the end, median (m), 12 | Error added in it, median / max (m) |
|---|---|---|---|---|---|---|---|---|
| dropout 5 s, frozen | kept | 432 (182) | 494 / 428 | 206 / 191 | 1914 / 1513 | 137 / 134 | 12.0 -> 12.0 -> 34.5 | 27 / 83 |
| dropout 5 s, frozen | blind | 432 (182) | 1375 / 1311 | 925 / 900 | 3057 / 2695 | 0 / 5 | 12.0 -> 12.0 -> 12.3 | 28 / 83 |
| dropout 5 s, carried on | kept | 432 (182) | 24 / 8 | 2 / 1 | 158 / 110 | 126 / 125 | 12.0 -> 12.0 -> 12.3 | 1 / 16 |
| dropout 5 s, carried on | blind | 432 (182) | 24 / 12 | 6 / 5 | 158 / 138 | 28 / 33 | 12.0 -> 12.2 -> 13.3 | 2 / 18 |
| dropout 10 s, frozen | kept | 432 (182) | 772 / 648 | 479 / 426 | 3667 / 2834 | 137 / 134 | 12.0 -> 12.0 -> 59.5 | 61 / 172 |
| dropout 10 s, frozen | blind | 432 (182) | 3070 / 2982 | 2549 / 2482 | 6723 / 5876 | 0 / 5 | 12.0 -> 12.0 -> 12.6 | 61 / 172 |
| dropout 10 s, carried on | kept | 432 (182) | 229 / 202 | 119 / 102 | 1022 / 769 | 126 / 125 | 12.0 -> 12.0 -> 19.4 | 11 / 71 |
| dropout 10 s, carried on | blind | 432 (182) | 456 / 434 | 350 / 336 | 1742 / 1466 | 28 / 33 | 12.0 -> 12.2 -> 15.2 | 12 / 71 |
| dropout 30 s, frozen | kept | 432 (182) | 1052 / 935 | 960 / 843 | 14432 / 9833 | 137 / 134 | 12.0 -> 12.0 -> 204.3 | 200 / 438 |
| dropout 30 s, frozen | blind | 432 (182) | 9147 / 8873 | 8675 / 8440 | 26018 / 21463 | 0 / 5 | 12.0 -> 12.0 -> 13.8 | 200 / 438 |
| dropout 30 s, carried on | kept | 432 (182) | 285 / 232 | 284 / 232 | 7621 / 5040 | 126 / 125 | 12.0 -> 12.0 -> 99.3 | 106 / 466 |
| dropout 30 s, carried on | blind | 432 (182) | 868 / 838 | 868 / 838 | 14089 / 11700 | 28 / 33 | 12.0 -> 12.2 -> 25.0 | 107 / 466 |

## Marks

- round12, main bound: O1 MISSED (drift and scale 0, dropouts 17796), O2 MISSED (11735, 80601), O3 MISSED (873 of 5184 dropouts, 84 of them without matches)
- round12, map check bound: O1 MISSED (drift and scale 0, dropouts 12158), O2 MISSED (11437, 78573), O3 MISSED (846 of 5184 dropouts, 84 of them without matches)
- round17, main bound: O1 MISSED (drift and scale 0, dropouts 16903), O2 MISSED (11700, 63437), O3 MISSED (891 of 5184 dropouts, 114 of them without matches)
- round17, map check bound: O1 MISSED (drift and scale 0, dropouts 11293), O2 MISSED (11402, 61640), O3 MISSED (864 of 5184 dropouts, 114 of them without matches)

Every 'near' run settled: True.

Five worst runs, round 12:
- VER-4_1023_1124_100a flight 203100, L1, dropout 30 s, frozen, matches blind: 88 hazardous, 133 misleading of 298 frames, largest error while called safe 440 m
- VER-3_1023_1101_100d flight 202030, L1, dropout 30 s, frozen, matches blind: 83 hazardous, 87 misleading of 351 frames, largest error while called safe 347 m
- VER-1_1023_1101_100d flight 200030, L2, dropout 30 s, frozen, matches blind: 81 hazardous, 85 misleading of 340 frames, largest error while called safe 302 m
- VER-1_1023_1101_100d flight 200030, L1, dropout 30 s, frozen, matches blind: 81 hazardous, 82 misleading of 307 frames, largest error while called safe 339 m
- VER-2_1023_1101_100c flight 201020, L2, dropout 30 s, frozen, matches blind: 80 hazardous, 88 misleading of 361 frames, largest error while called safe 223 m
