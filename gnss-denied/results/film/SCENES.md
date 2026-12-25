# Logs for the film

Written 2026-12-24, 13:04 UTC. The five scenes of the owner's plan of 2026-12-24. Every number below was read again from the logs (`python results/film/scenes.py`) and agrees with the plan. **All five are simulation: label them so.** Paths are under `gnss-denied/results/`.

| Scene | Logs | What they show |
|---|---|---|
| Same flight, with and without us | `closed_loop/drift_s1/garden_city_4`, `closed_loop/s1_confirm_control/garden_city_4` | At most 4.3 m from the route with our fixes, 48.2 m without. Same place, wind (1.9 m/s) and camera-odometry error (0.05 m/s) |
| The slow lie | `closed_loop/creep/kelso_mixed_survey_36m_120s`, same name in `closed_loop/creep_v14` | A false match creeps 36 m away in 120 s. The older filter follows it to 44.2 m off the route (105 hazardous outputs), today's stays within 9.3 m (none) |
| Standing still in drift | `closed_loop/drift_bias20/kelso_mixed_1`, same name in `closed_loop/lock_bias20_off` | Odometry error 0.2 m/s. At most 3.5 m off with the ground lock; without it the run was stopped at 100 m after 202 s |
| 24 places, one version apart | `closed_loop/random_sites_lock` beside `closed_loop/random_sites` (24 flights are in both) | Worst 32.7 m (r120) -> 8.8 m (r010), median 21.7 -> 4.8 m, none worse. **Say that these 24 were picked because they had false alarms** |
| The bad map | `india/porbandar_100.md`, photo of Dec 27; flights in `india/flights/porbandar_100/`, map check in `india/porbandar_map_check_1227.md` | A photo about 11 m out of place: 158 hazardous outputs with the filter alone; the map check refuses the photo before take-off. Credit: "Contains Satellogic EarthView data, CC BY 4.0" |

Each flight is a `.json` (what was flown) and a `.npz` (time series: `t`, `true_x/y`, `est_x/y`, `pl` = protection level, `used`, `cmd_x/y` = the commanded point, metres on the map). Do not show pictures of Visakhapatnam (port area).

Still to come from the swarm: fog, position given up and found again; a one-hour flight; one route in four kinds of weather. New candidate: a drone that starts 229 m off and finds itself again (`recovery/`, amboy).
