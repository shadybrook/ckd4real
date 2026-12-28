# Phayeng against Sentinel-2

4 refined scenes: S2A_T46REN_20180104T042930_L2A, S2B_T46REN_20180119T042848_L2A, S2B_T46REN_20180310T042415_L2A, S2B_T46REN_20181115T042326_L2A. Four instead of six: the ground lies on the corner of four file tiles, and the limit of 25 MB set before was reached (23.6 MB). The two scenes of 2017 were not loaded, so their comparison is missing.
Offsets in metres, east / north (length): where the photo says a thing is, minus where Sentinel-2 says it is.

| Photo | Covered km2 | Offset, whole | Stands out (limit 7) | Second peak (limit 0.6) | Each scene from the median, m | North half | South half | Halves apart | Second way | Ways apart |
|---|---|---|---|---|---|---|---|---|---|---|
| feb07 | 2.20 | -1.05 / -2.63 (2.83) | 20.6 | 0.09 | 0.2, 0.2, 0.1, 0.7 | -1.14 / -2.83 (3.05) | -0.67 / -1.88 (2.00) | 1.1 | -1.03 / -3.04 (3.21) | 0.4 |
| mar05 | 1.59 | -2.24 / -0.50 (2.29) | 27.2 | 0.07 | 0.5, 0.2, 0.2, 0.8 | -2.74 / -1.06 (2.93) | -1.46 / +0.37 (1.51) | 1.9 | -2.34 / -0.69 (2.44) | 0.2 |
| mar26 | 2.38 | -0.99 / +0.04 (0.99) | 31.9 | 0.07 | 0.6, 0.0, 0.0, 0.6 | -1.35 / -1.79 (2.24) | -0.49 / +2.26 (2.31) | 4.1 | -1.24 / -0.06 (1.24) | 0.3 |

| Pair | Before | After moving both | Bound after |
|---|---|---|---|
| feb07 - mar05 | -4.25 / +4.06 (5.87), 6 of 6 tiles | -3.04 / +2.09 (3.69), 6 of 6 tiles | 6.54 m |
| feb07 - mar26 | -2.86 / +5.87 (6.53), 6 of 6 tiles | -2.94 / +3.08 (4.26), 6 of 6 tiles | 7.39 m |
| mar05 - mar26 | +1.12 / +1.60 (1.96), 7 of 7 tiles | -0.10 / +1.06 (1.06), 7 of 7 tiles | 2.59 m |

| # | Mark | Result | |
|---|---|---|---|
| B1 | at least 4 scenes, median at most 2.5 m, none over 6 m | table above | met |
| B2 | both at most 2 m | 3.69 and 4.26 m | **MISSED** |
| B3 | 95 % within 3 m | 100.0 % of 108; median 0.64, largest 1.57 m | met |
| B4 | at most 0.5 % | 0 of 400; stands out by 4.4 at most | met |
| B5 | within 5 m for each photo | table above | met |

## Looked at after judging: where do the photos differ?

Tiles of 250 m, photo against photo directly (east / north, m), and beside it the difference of the two Sentinel-2 answers on the same ground (sim/s0/phayeng_sentinel_where.py).

```
grid from 581929 2748704 size 1856

feb07 minus mar05: 17 tiles; median +4.2/-4.1, east 10-90 % +3.7..+4.8, north -4.3..-3.8; Sentinel, common ground +1.5/-3.6
      0-400 m from north:   4 tiles, direct +3.8/-3.8 (spread 0.3) | Sentinel +2.7/-3.2
    400-800 m from north:   6 tiles, direct +4.1/-4.1 (spread 0.1) | Sentinel +1.9/-3.5
    800-1200 m from north:   3 tiles, direct +4.2/-4.2 (spread 0.1) | Sentinel +0.7/-3.8
   1200-1600 m from north:   3 tiles, direct +4.6/-4.3 (spread 0.1) | Sentinel +0.0/-3.9

feb07 minus mar26: 11 tiles; median +2.7/-5.5, east 10-90 % +2.3..+2.9, north -6.0..-4.9; Sentinel, common ground -0.1/-4.9
   1200-1600 m from north:   7 tiles, direct +2.4/-5.2 (spread 0.4) | Sentinel -0.3/-5.0
   1600-2000 m from north:   4 tiles, direct +2.9/-5.8 (spread 0.2) | Sentinel -0.9/-4.7

mar05 minus mar26: 8 tiles; median -1.4/-1.4, east 10-90 % -2.0..-0.9, north -1.6..-0.8; Sentinel, common ground +0.2/-1.2
   1200-1600 m from north:   6 tiles, direct -1.4/-1.4 (spread 0.3) | Sentinel +0.1/-1.5
```
