# The map check part by part, Veraval

12 Sentinel-2 scenes, October and November 2022. Windows of 1024 m every 512 m.

- Corridor, 20221023_084508_SN30: 80 of 80 windows answered; offset in the middle -3.9 / -1.9 m, change per km to the south +0.07 / +0.29 m, to the east -0.58 / -0.17 m; from the surface: median 0.66, 95 % 1.34, largest 2.65 m; over 5 m: 0
- Corridor, 20221101_100318_SN22: 80 of 80 windows answered; offset in the middle -3.1 / -0.7 m, change per km to the south -0.05 / -0.09 m, to the east -0.61 / -0.39 m; from the surface: median 0.98, 95 % 2.08, largest 2.90 m; over 5 m: 0

| # | Measure | Mark | Result |
|---|---|---|---|
| M1 | 80 corridor windows: two Sentinel answers against the direct comparison | 95 % within 3 m | 100.0 % within 3 m; median 0.67, 95 % 1.96, largest 2.55 m |
| M2 | 80 windows, photo against photo after straightening each by its own surface | 95 % within 3 m, none over 4 m | 100.0 % within 3 m, 0 over 4 m or lost; median 0.14, 95 % 0.96, largest 1.15 m. Before: 68.8 %, 13 over 4 m; median 2.00, 95 % 4.99, largest 5.83 m |
| M3 | 100 local faults put in, 12 to 20 m over a spot of 500 m radius, found | at least 95 % | 100 % |
| M4 | windows of all photos as they are, called a local fault | at most 1 % | 0 of 256 (0.0 %) |

Not found in M3 (x, y, size, windows that lost their answer): none 

Blocks, largest difference of a window from the whole block: VER-1 1023_084508_SN30 0.8, VER-1 1101_100318_SN22 0.4, VER-1 1124_054933_SN18 1.4, VER-2 1023_084508_SN30 0.7, VER-2 1101_100318_SN22 1.1, VER-2 1124_054933_SN18 0.8, VER-3 1023_084508_SN30 0.7, VER-3 1101_100318_SN22 1.0, VER-3 1124_054933_SN18 1.4, VER-4 1023_084508_SN30 0.6, VER-4 1101_100318_SN22 0.9, VER-4 1124_054933_SN18 0.8, VER-5 1023_084508_SN30 0.5, VER-5 1101_100318_SN22 0.7, VER-5 1124_054933_SN18 0.5, VER-6 1023_084508_SN30 0.7, VER-6 1101_100318_SN22 1.4, VER-6 1124_054933_SN18 2.0, VER-7 1023_084508_SN30 0.7, VER-7 1101_100318_SN22 0.5, VER-7 1124_054933_SN18 0.4, VER-8 1023_084508_SN30 0.8, VER-8 1101_100318_SN22 0.3, VER-8 1124_054933_SN18 1.3

| Middle of the window, km from the north end | side | Before, east / north | After | Two Sentinel answers off by |
|---|---|---|---|---|
| 0.5 | west | -1.8 / -5.5 | +0.0 / -0.0 | 1.3 |
| 1.5 | west | -1.7 / -4.7 | +0.3 / -0.0 | 2.3 |
| 2.6 | west | -1.2 / -4.2 | +0.8 / -0.0 | 0.6 |
| 3.6 | west | -1.2 / -3.6 | +0.6 / +0.0 | 1.3 |
| 4.6 | west | -1.2 / -3.1 | +0.8 / -0.0 | 1.2 |
| 5.6 | west | -0.5 / -3.0 | +1.0 / -0.1 | 0.7 |
| 6.7 | west | -0.7 / -2.9 | +0.6 / -0.0 | 0.4 |
| 7.7 | west | -0.5 / -2.0 | +0.2 / +0.2 | 0.4 |
| 8.7 | west | -0.6 / -1.7 | +0.0 / +0.2 | 0.5 |
| 9.7 | west | -0.1 / -1.7 | +0.5 / +0.0 | 2.0 |
| 10.8 | west | -1.1 / -1.2 | -0.1 / -0.0 | 0.6 |
| 11.8 | west | -1.2 / -0.2 | -0.1 / +0.0 | 1.1 |
| 12.8 | west | -1.1 / -0.1 | -0.1 / +0.0 | 0.2 |
| 13.8 | west | -0.2 / -0.1 | -0.1 / -0.0 | 0.9 |
| 14.8 | west | -0.9 / +0.2 | -0.0 / +0.0 | 0.7 |
| 15.9 | west | -0.1 / +0.9 | -0.0 / -0.0 | 0.8 |
| 16.9 | west | -0.3 / +1.2 | -0.7 / +0.0 | 0.2 |
| 17.9 | west | +0.1 / +1.5 | -0.1 / +0.0 | 1.1 |
| 18.9 | west | +0.1 / +2.0 | +0.1 / +0.0 | 1.1 |
| 20.0 | west | +0.1 / +2.9 | +0.0 / +0.1 | 1.0 |
