System `v2+kf`, scorer `7b42a1aa0378`, alert limit 15 m

| Site | Class | Split | Loops | Available | Error when available med / p95 / max (m) | MI | HMI | HMI injected single / stuck 10 s |
|---|---|---|---|---|---|---|---|---|
| `garden_city` | built | dev | 6 | 65.7% | 0.7 / 1.5 / 2.8 | 0 | 0 | 0 / 35 |
| `amboy` | desert | dev | 6 | 99.7% | 0.7 / 1.6 / 2.5 | 0 | 0 | 0 / 0 |
| `kelso_mixed` | desert | dev | 6 | 99.7% | 0.7 / 1.4 / 2.6 | 0 | 0 | 0 / 0 |
| `kelso_dunes` | dunes | dev | 6 | 5.7% | 1.4 / 2.6 / 2.9 | 0 | 0 | 0 / 301 |
| `central_valley` | farmland | dev | 6 | 0.9% | 1.4 / 2.0 / 2.0 | 0 | 0 | 0 / 290 |
| `chandler` | farmland | dev | 6 | 4.2% | 1.5 / 2.6 / 2.8 | 0 | 0 | 0 / 397 |
| `idaho_conifer` | forest | dev | 6 | 87.4% | 3.0 / 6.3 / 7.4 | 0 | 0 | 0 / 0 |
| `ozarks` | forest | dev | 6 | 0.7% | 5.6 / 6.1 / 6.1 | 0 | 0 | 0 / 327 |
| `west_texas` | grassland | dev | 6 | 99.5% | 0.8 / 1.7 / 2.8 | 0 | 0 | 0 / 0 |
| `black_rock_playa` | playa | dev | 6 | 0.0% | - | 0 | 0 | 0 / 484 |
| `badlands` | rugged | dev | 6 | 5.3% | 1.3 / 2.8 / 3.5 | 0 | 0 | 0 / 324 |
| `louisiana_marsh` | water | dev | 6 | 0.0% | - | 0 | 0 | 0 / 372 |
| `outer_banks` | built | test | 6 | 65.8% | 1.1 / 2.5 / 3.3 | 0 | 0 | 0 / 67 |
| `wichita` | built | test | 6 | 0.0% | 1.7 / 1.7 / 1.7 | 0 | 0 | 0 / 276 |
| `craters_moon` | desert | test | 6 | 66.6% | 0.9 / 2.9 / 4.0 | 0 | 0 | 0 / 32 |
| `gila_bend` | desert | test | 6 | 83.2% | 0.7 / 1.6 / 2.5 | 0 | 0 | 0 / 0 |
| `monument_valley` | desert | test | 6 | 99.0% | 0.9 / 1.9 / 2.8 | 0 | 0 | 0 / 0 |
| `white_sands` | dunes | test | 6 | 54.4% | 1.1 / 2.0 / 2.9 | 0 | 0 | 3 / 78 |
| `champaign` | farmland | test | 6 | 0.0% | - | 0 | 0 | 0 / 370 |
| `mississippi_delta` | farmland | test | 6 | 0.0% | - | 0 | 0 | 0 / 383 |
| `minnesota_lakes` | forest | test | 6 | 18.3% | 4.4 / 7.0 / 8.9 | 0 | 0 | 0 / 233 |
| `west_virginia` | forest | test | 6 | 76.9% | 7.1 / 10.2 / 13.0 | 130 | 0 | 0 / 54 |
| `nebraska_sandhills` | grassland | test | 6 | 98.4% | 1.3 / 2.2 / 3.8 | 0 | 0 | 0 / 0 |
| `bonneville` | playa | test | 6 | 0.0% | - | 0 | 0 | 0 / 316 |
| `rocky_mountain` | rugged | test | 6 | 74.5% | 2.0 / 4.6 / 7.2 | 0 | 0 | 0 / 66 |

| Split | Sites | Frames | Natural HMI (95% bound per output) | Natural MI | Injected HMI single / stuck 10 s | Mean class availability |
|---|---|---|---|---|---|---|
| dev | 12 | 24924 | 0 (≤1.2e-04) | 0 | 0 / 2530 | 35.8% |
| test | 13 | 27001 | 0 (≤1.1e-04) | 130 | 3 / 1875 | 48.8% |
