System `v2+kf+adaptR`, scorer `7b42a1aa0378`, alert limit 15 m

| Site | Class | Split | Loops | Available | Error when available med / p95 / max (m) | MI | HMI | HMI injected single / stuck 10 s |
|---|---|---|---|---|---|---|---|---|
| `garden_city` | built | dev | 6 | 83.4% | 0.6 / 1.5 / 2.4 | 0 | 0 | 0 / 0 |
| `amboy` | desert | dev | 6 | 99.7% | 0.7 / 1.6 / 2.4 | 0 | 0 | 0 / 0 |
| `kelso_mixed` | desert | dev | 6 | 99.7% | 0.7 / 1.4 / 2.6 | 0 | 0 | 0 / 0 |
| `kelso_dunes` | dunes | dev | 6 | 5.7% | 1.4 / 2.6 / 2.9 | 0 | 0 | 0 / 186 |
| `central_valley` | farmland | dev | 6 | 7.3% | 0.8 / 1.9 / 2.3 | 0 | 0 | 0 / 224 |
| `chandler` | farmland | dev | 6 | 5.4% | 1.2 / 2.2 / 2.3 | 0 | 0 | 0 / 254 |
| `idaho_conifer` | forest | dev | 6 | 75.5% | 2.2 / 4.6 / 6.4 | 0 | 0 | 0 / 0 |
| `ozarks` | forest | dev | 6 | 0.7% | 5.6 / 6.1 / 6.1 | 0 | 0 | 0 / 166 |
| `west_texas` | grassland | dev | 6 | 99.7% | 0.8 / 1.7 / 2.7 | 0 | 0 | 0 / 0 |
| `black_rock_playa` | playa | dev | 6 | 0.0% | - | 0 | 0 | 0 / 399 |
| `badlands` | rugged | dev | 6 | 5.3% | 1.3 / 2.8 / 3.5 | 0 | 0 | 0 / 218 |
| `louisiana_marsh` | water | dev | 6 | 0.0% | - | 0 | 0 | 0 / 338 |
| `outer_banks` | built | test | 6 | 76.9% | 1.1 / 2.3 / 3.4 | 0 | 0 | 0 / 0 |
| `wichita` | built | test | 6 | 4.6% | 1.4 / 2.3 / 3.3 | 0 | 0 | 0 / 183 |
| `craters_moon` | desert | test | 6 | 66.6% | 0.9 / 2.9 / 4.0 | 0 | 0 | 0 / 15 |
| `gila_bend` | desert | test | 6 | 98.2% | 0.6 / 1.3 / 2.1 | 0 | 0 | 0 / 0 |
| `monument_valley` | desert | test | 6 | 99.0% | 0.9 / 1.9 / 2.8 | 0 | 0 | 0 / 0 |
| `white_sands` | dunes | test | 6 | 58.7% | 1.0 / 1.9 / 2.9 | 0 | 0 | 2 / 71 |
| `champaign` | farmland | test | 6 | 0.0% | - | 0 | 0 | 0 / 274 |
| `mississippi_delta` | farmland | test | 6 | 0.0% | - | 0 | 0 | 0 / 299 |
| `minnesota_lakes` | forest | test | 6 | 18.1% | 4.4 / 7.0 / 8.9 | 0 | 0 | 0 / 188 |
| `west_virginia` | forest | test | 6 | 70.8% | 7.1 / 10.0 / 12.4 | 1 | 0 | 0 / 54 |
| `nebraska_sandhills` | grassland | test | 6 | 99.5% | 1.3 / 2.1 / 3.8 | 0 | 0 | 0 / 0 |
| `bonneville` | playa | test | 6 | 0.0% | - | 0 | 0 | 0 / 209 |
| `rocky_mountain` | rugged | test | 6 | 70.1% | 1.9 / 4.5 / 7.2 | 0 | 0 | 0 / 15 |

| Split | Sites | Frames | Natural HMI (95% bound per output) | Natural MI | Injected HMI single / stuck 10 s | Mean class availability |
|---|---|---|---|---|---|---|
| dev | 12 | 24924 | 0 (≤1.2e-04) | 0 | 0 / 1785 | 37.6% |
| test | 13 | 27001 | 0 (≤1.1e-04) | 1 | 2 / 1308 | 50.2% |
