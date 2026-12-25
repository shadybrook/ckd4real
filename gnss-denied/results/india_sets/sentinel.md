# Sentinel-2 as a map check, Veraval

12 scenes, October and November 2022. Offsets in metres: where the photo says a thing is, minus where Sentinel-2 says it is, east / north (length).

| # | Measure | Mark | Result |
|---|---|---|---|
| S1 | 320 shifts put in, difference | 95 % within 2 m | 100.0 % within 2 m; median 0.64 m, 95 % 1.30 m, largest 1.53 m |
| S2 | 24 pairs of dates, two Sentinel answers against the direct comparison | 95 % within 3 m | 95.8 % within 3 m; median 1.13 m, largest 3.54 m |
| S3 | 320 maps moved by 12 to 20 m on top of their own error, refused over 8 m | at least 95 % | 99.1 % |
| S4 | The 24 photos as they are | reported | 0 refused, 5 more warned (over 5 m) |

| Block | 20221023 | 20221101 | 20221124 | Scenes used |
|---|---|---|---|---|
| VER-1 | -1.7 / -1.7 (2.4) | -1.0 / -1.4 (1.7) | -4.1 / -1.0 (4.2) | 10, 10, 9 |
| VER-2 | -4.5 / -2.0 (4.9) | -2.3 / -0.6 (2.3) | -5.9 / -0.6 (5.9) | 10, 10, 10 |
| VER-3 | -5.9 / -4.4 (7.4) | -3.3 / +0.2 (3.3) | -4.3 / +1.1 (4.4) | 10, 10, 10 |
| VER-4 | -3.2 / -1.6 (3.6) | -2.3 / -0.8 (2.4) | -4.8 / -0.1 (4.8) | 9, 9, 9 |
| VER-5 | -3.1 / +0.2 (3.1) | -4.1 / -1.5 (4.4) | -2.6 / -1.0 (2.8) | 12, 12, 12 |
| VER-6 | -1.3 / -0.3 (1.3) | -2.6 / -1.4 (2.9) | -3.0 / -0.6 (3.1) | 11, 11, 11 |
| VER-7 | -4.8 / -4.1 (6.3) | -2.9 / +0.5 (2.9) | -4.5 / +0.9 (4.6) | 10, 10, 10 |
| VER-8 | -5.6 / -3.1 (6.4) | -3.9 / -1.0 (4.0) | -4.9 / +1.0 (5.0) | 9, 9, 5 |

| Block | Dates | Direct comparison | Two Sentinel answers differ from it by |
|---|---|---|---|
| VER-1 | 1023 - 1101 | -0.2 / -0.1 (53 tiles) | 0.5 m |
| VER-1 | 1023 - 1124 | +0.1 / -0.4 (60 tiles) | 2.4 m |
| VER-1 | 1101 - 1124 | -0.4 / -0.0 (12 tiles) | 3.5 m |
| VER-2 | 1023 - 1101 | -1.8 / -1.2 (47 tiles) | 0.5 m |
| VER-2 | 1023 - 1124 | +0.3 / -1.4 (47 tiles) | 1.1 m |
| VER-2 | 1101 - 1124 | +0.8 / -0.1 (12 tiles) | 2.8 m |
| VER-3 | 1023 - 1101 | -2.0 / -4.6 (53 tiles) | 0.7 m |
| VER-3 | 1023 - 1124 | -1.2 / -4.7 (54 tiles) | 0.8 m |
| VER-3 | 1101 - 1124 | +1.2 / -0.0 (37 tiles) | 0.9 m |
| VER-4 | 1023 - 1101 | -1.2 / -1.2 (55 tiles) | 0.4 m |
| VER-4 | 1023 - 1124 | +0.1 / -1.4 (50 tiles) | 1.5 m |
| VER-4 | 1101 - 1124 | +0.1 / +0.1 (16 tiles) | 2.5 m |
| VER-5 | 1023 - 1101 | +1.0 / +2.8 (64 tiles) | 1.1 m |
| VER-5 | 1023 - 1124 | +0.9 / +1.5 (64 tiles) | 1.4 m |
| VER-5 | 1101 - 1124 | -0.1 / -1.1 (62 tiles) | 1.5 m |
| VER-6 | 1023 - 1101 | +1.1 / +1.1 (63 tiles) | 0.1 m |
| VER-6 | 1023 - 1124 | +1.1 / +0.4 (55 tiles) | 0.6 m |
| VER-6 | 1101 - 1124 | -0.5 / -0.2 (26 tiles) | 1.1 m |
| VER-7 | 1023 - 1101 | -1.8 / -3.2 (50 tiles) | 1.5 m |
| VER-7 | 1023 - 1124 | -0.8 / -3.9 (43 tiles) | 1.2 m |
| VER-7 | 1101 - 1124 | +1.1 / -0.1 (31 tiles) | 0.5 m |
| VER-8 | 1023 - 1101 | -1.9 / -2.9 (47 tiles) | 0.9 m |
| VER-8 | 1023 - 1124 | -1.1 / -3.0 (45 tiles) | 1.1 m |
| VER-8 | 1101 - 1124 | +0.9 / +0.0 (14 tiles) | 2.0 m |

Not refused in S3: 3, at blocks ['VER-7', 'VER-8']. Fetched from Sentinel-2 in this run: 55 MB.
