# The film

Everything is drawn from stored flight logs by a small WebGL renderer (`engine.js`, no library). Nothing in it is a real flight, except the recorded German photos in the scene "real". Trees, houses, leaves, forest floor and fine ground detail are added for looks; positions, attitudes, limits, errors and camera pictures are the logged ones. The film itself and the Indian pictures are **not** in this public repository.

| Scene | Log | Numbers in the captions |
|---|---|---|
| title, india, loss, limits | flight `VER-5_1023_1101_H100a`, k 314510, `results/india_real/day` (version in use, second way shut; with the repaired rule the flight is the same); the camera pictures are made again and compared with the log (`pictures.py`) | trusted 84.7 % of the flight, true error at most 3.64 m while trusted; motion sensing off 100.5 to 105.0 s, not trusted from 101.0 to 113.0 s, true error then at most 4.2 m; average on unseen Indian ground at day 59.5 % (`README.md` of the project) |
| city | `results/closed_loop/drift_s1/garden_city_4`, `results/closed_loop/s1_confirm_control/garden_city_4`, survey part | furthest off the route 4.3 m with, 48.2 m without; computed when the scene is loaded |
| wood | `avoid/px4_both_judged/z1_0`, world 34020 | distances are computed again from the track (0.68 m, the judge's finer steps say 0.70 m); 1 hit in 200 worlds: `avoid/PX4_BOTH_MARKS.md`, Z1 |
| real | `results/second_door/real_flights.json`, German flight, way open, photos 25 to 140 of 718 | trusted 26.6 % of 718, error then at most 9.9 m. Motion sensing is simulated there |

Make it: `export.py DATA`, `pictures.py`, `plants.py DATA/india`, `prepare.py DATA`, then `node shoot.js DATA film OUT.mp4 0 2853` (or parts of it, joined with ffmpeg). A single frame: `node shoot.js DATA still OUT_%.jpg 330`.

Credits: Contains Satellogic EarthView data, CC BY 4.0. Copernicus GLO-30. USDA NAIP, USGS 3DEP. Photos "Leaving the City", Schleiss et al., CC BY 4.0. Map GeoBasis-DE / LVermGeoRP 2021, dl-de/by-2-0.

Not shown on purpose: ports, dams, bridges, substations, Visakhapatnam, the 13 wide areas.
