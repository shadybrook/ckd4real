# Weather: gusts, fused+relevel+attitude+conflict+memory+unproven8+anchors+skeptic+coast+mapcert4+refuse+confirm80

Levels: L1 = {'wind_mps': 0.0, 'exposure_ms': 2.0, 'vibration_deg': 0.1}; L2 = {'wind_mps': 6.0, 'exposure_ms': 8.0, 'vibration_deg': 0.3}; L3 = {'wind_mps': 12.0, 'exposure_ms': 20.0, 'vibration_deg': 0.5}. Clear = the stored twins of the same flights.

| Flights | Level | Number, hours | Available | Hazardous | Misleading | 95 % error when available, median / worst flight (m) | Matches accepted | Wrong (> 10 m) | Hazardous under attack: single / stuck_10s / stuck_30s / stuck_60s / creep_18m_60s / creep_36m_120s / creep_30m_30s |
|---|---|---|---|---|---|---|---|---|---|
| Veraval, fixed 4 m | clear | 48, 2.2 | 40.5 % | 0 | 0 | 3.7 / 7.0 | 6352 (39.8 %) | 0 (0.00 %) | 0 / 0 / 247 / 342 / 408 / 616 / 87 |
| Veraval, fixed 4 m | L1 | 48, 2.2 | 40.8 % | 0 | 0 | 3.7 / 7.0 | 6337 (39.7 %) | 0 (0.00 %) | 0 / 0 / 214 / 342 / 403 / 614 / 88 |
| Veraval, fixed 4 m | L2 | 48, 2.5 | 42.1 % | 0 | 0 | 3.9 / 7.2 | 7400 (41.2 %) | 0 (0.00 %) | 0 / 17 / 124 / 489 / 398 / 742 / 0 |
| Veraval, fixed 4 m | L3 | 48, 7.5 | 31.6 % | 0 | 0 | 4.3 / 8.1 | 22866 (42.5 %) | 0 (0.00 %) | 0 / 0 / 379 / 1504 / 142 / 1016 / 0 |
| Veraval, map check's bound | clear | 48, 2.2 | 28.5 % | 0 | 0 | 3.7 / 7.1 | 6352 (39.8 %) | 0 (0.00 %) | 0 / 0 / 235 / 235 / 365 / 828 / 56 |
| Veraval, map check's bound | L1 | 48, 2.2 | 28.9 % | 0 | 0 | 3.7 / 7.0 | 6337 (39.7 %) | 0 (0.00 %) | 0 / 0 / 202 / 235 / 361 / 825 / 57 |
| Veraval, map check's bound | L2 | 48, 2.5 | 31.0 % | 0 | 0 | 3.9 / 7.2 | 7400 (41.2 %) | 0 (0.00 %) | 0 / 5 / 101 / 474 / 393 / 764 / 0 |
| Veraval, map check's bound | L3 | 48, 7.5 | 21.0 % | 0 | 0 | 4.1 / 7.2 | 22866 (42.5 %) | 0 (0.00 %) | 0 / 0 / 280 / 1149 / 141 / 902 / 0 |
| Wave sites, certificate | clear | 48, 2.1 | 42.6 % | 0 | 0 | 2.5 / 8.9 | 9492 (62.0 %) | 53 (0.56 %) | 0 / 0 / 90 / 187 / 283 / 629 / 0 |
| Wave sites, certificate | L1 | 48, 2.1 | 42.5 % | 0 | 0 | 2.4 / 8.3 | 9486 (62.0 %) | 54 (0.57 %) | 0 / 0 / 90 / 190 / 278 / 675 / 0 |
| Wave sites, certificate | L2 | 48, 2.4 | 43.9 % | 0 | 0 | 2.5 / 9.1 | 10873 (62.0 %) | 76 (0.70 %) | 0 / 0 / 96 / 247 / 222 / 963 / 60 |
| Wave sites, certificate | L3 | 48, 6.7 | 41.4 % | 0 | 0 | 2.7 / 9.2 | 29229 (60.4 %) | 122 (0.42 %) | 0 / 0 / 158 / 357 / 85 / 573 / 0 |

**Mark, 0 hazardous and 0 misleading without attacks:** met (0 / 0). Veraval with the map check's own bound: 0 / 0.

Five worst flights:
- r129 flight 13901, L3 (main bound 2.5 m): 0 hazardous, 0 misleading, 110 wrong of 238 matches, largest error when available -; twin 0 / 0. Flown at 4.5 m/s (clear 11.0), tilt up to 33 deg, body rate 31 deg/s (95 %), smear 14.5 px (median), light left 100 %
- r129 flight 13901, L2 (main bound 2.5 m): 0 hazardous, 0 misleading, 69 wrong of 124 matches, largest error when available 4.6 m; twin 0 / 0. Flown at 9.5 m/s (clear 11.0), tilt up to 30 deg, body rate 15 deg/s (95 %), smear 7.5 px (median), light left 100 %
- r129 flight 13901, L1 (main bound 2.5 m): 0 hazardous, 0 misleading, 44 wrong of 98 matches, largest error when available -; twin 0 / 0. Flown at 11.0 m/s (clear 11.0), tilt up to 23 deg, body rate 4 deg/s (95 %), smear 1.9 px (median), light left 100 %
- r129 flight 13900, L1 (main bound 2.5 m): 0 hazardous, 0 misleading, 9 wrong of 116 matches, largest error when available 2.9 m; twin 0 / 0. Flown at 9.5 m/s (clear 9.5), tilt up to 28 deg, body rate 9 deg/s (95 %), smear 1.3 px (median), light left 100 %
- r129 flight 13900, L3 (main bound 2.5 m): 0 hazardous, 0 misleading, 8 wrong of 217 matches, largest error when available 3.4 m; twin 0 / 0. Flown at 4.0 m/s (clear 9.5), tilt up to 32 deg, body rate 31 deg/s (95 %), smear 14.1 px (median), light left 100 %
