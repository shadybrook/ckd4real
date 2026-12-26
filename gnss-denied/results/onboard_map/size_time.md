# Read time and memory by tile size (3 sites, 150 windows each, one core)

## AVIF 50

| Tile, pixels | MB per km2 | Window with border, cold: median / 95 % / largest, ms | Edge channels, ms | Decoded tiles held, kB | Peak of the read, kB |
|---|---|---|---|---|---|
| 64 | 0.488 | 16.0 / 18.3 / 23.2 | 31 | 304 | 779 |
| 128 | 0.297 | 11.6 / 16.1 / 18.9 | 30 | 467 | 923 |
| 256 | 0.241 | 14.3 / 22.2 / 30.5 | 31 | 668 | 1119 |
| 512 | 0.226 | 21.9 / 35.2 / 46.5 | 31 | 1184 | 1633 |

## JPEG 45, coarser heights

| Tile, pixels | MB per km2 | Window with border, cold: median / 95 % / largest, ms | Edge channels, ms | Decoded tiles held, kB | Peak of the read, kB |
|---|---|---|---|---|---|
| 64 | 0.434 | 4.0 / 4.9 / 6.8 | 31 | 275 | 747 |
| 128 | 0.313 | 2.4 / 3.1 / 3.9 | 31 | 426 | 882 |
| 256 | 0.278 | 2.2 / 2.8 / 5.4 | 30 | 611 | 1061 |
| 512 | 0.270 | 3.0 / 3.6 / 5.0 | 31 | 1083 | 1532 |

| Flight plan at 100 m, bank 30 deg | Drift allowed, m | km2 |
|---|---|---|
| 1 km out | 60 | 1.0 |
| 1 km out | 200 | 1.8 |
| 5 km out | 60 | 3.5 |
| 5 km out | 200 | 5.5 |
| 21 km corridor | 60 | 13.3 |
| 21 km corridor | 200 | 20.2 |
| 3 x 3 km, lines 300 m apart | 60 | 13.6 |
| 3 x 3 km, lines 300 m apart | 200 | 15.9 |
