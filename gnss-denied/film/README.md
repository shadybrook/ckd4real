# The film

Everything is drawn from stored flight logs by a small WebGL renderer (`engine.js`, no library). Nothing in it is a real flight, except the recorded German photos in the scene "real". Trees, houses, leaves, forest floor and fine ground detail are added for looks; positions, attitudes, limits, errors and camera pictures are the logged ones. The film itself and the Indian pictures are **not** in this public repository.

| Scene | Log | Numbers in the captions |
|---|---|---|
| title, india, loss, limits | flight `VER-8_1023_1101_H100a`, k 385540, `results/india_real/day_second2_mirror_fault`; the 303 camera pictures were made again and gave the same results as the log, difference 0 (`pictures.py`) | trusted 73.6 % of the flight, true error at most 5.9 m while trusted; not trusted from 93.0 to 114.0 s, true error then 2.1 to 6.1 m; average on unseen Indian ground at day 63.9 % (`README.md` of the project) |
| city | `results/closed_loop/drift_s1/garden_city_4`, `results/closed_loop/s1_confirm_control/garden_city_4`, survey part | furthest off the route 4.3 m with, 48.2 m without; computed when the scene is loaded |
| wood | `avoid/px4_both_judged/z1_0`, world 34020 | distances are computed again from the track (0.68 m, the judge's finer steps say 0.70 m); 1 hit in 200 worlds: `avoid/PX4_BOTH_MARKS.md`, Z1 |
| real | `results/second_door/real_flights_wide_map.json`, German flight, way open, photos 25 to 140 of 718 | trusted 26.6 % of 718, error then at most 9.9 m. Motion sensing is simulated there |

Make it: `export.py DATA`, `pictures.py`, `plants.py DATA/india`, `prepare.py DATA`, then `node shoot.js DATA film OUT.mp4 0 2853` (or parts of it, joined with ffmpeg). A single frame: `node shoot.js DATA still OUT_%.jpg 330`.

Credits: Contains Satellogic EarthView data, CC BY 4.0. Copernicus GLO-30. USDA NAIP, USGS 3DEP. Photos "Leaving the City", Schleiss et al., CC BY 4.0. Map GeoBasis-DE / LVermGeoRP 2021, dl-de/by-2-0.

Not shown on purpose: ports, dams, bridges, substations, Visakhapatnam, the 13 wide areas.
