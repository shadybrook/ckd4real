# Everything at once over Indian ground: pass marks

Written 2026-12-25, 06:07 UTC, before the first full flight. Seen before: a smoke test of the first 20 s of the calm level on VER-1 (12 flights) and of 45 s of two flights each at day and hard level, to see that the program runs. No threshold was chosen from it.

**Why.** The owner wants the software tested in as realistic a world as we can build before anything is made or flown (2026-12-25, after reading https://claude.ai/artifact/Cb5vcYYbTfm2kXnwGfHnZd). So far every disturbance was tested by itself, and the matcher looked near the truth. Here all act in the same flight, and the matcher looks where the filter believes to be, with the software that flies (`sim/s0/india_real.py`; `px4/chain.FrontEnd`, `px4/online.OnlineFilter` with the lost-odometry input).

**Ground.** Development blocks VER-1 to VER-8, all pairs of photo dates that differ by at most 4 m from each other (the limit the filter is told; `results/india_sets/sentinel.md`). VER-3 with the map of Oct 23 is 4.8 and 5.0 m off and stays out: the map check has to refuse it. VER-6 has no usable pair. 100 m above ground, four windows a pair, at most 300 s a flight.

| | calm | day | hard |
|---|---|---|---|
| Wind with gusts | none | 2 to 8 m/s | 8 to 12 m/s |
| Exposure; vibration; rolling shutter | none | 0.5 to 2 ms; 0.01 to 0.05 deg; none | 2 to 8 ms; 0.05 to 0.1 deg; 10 to 30 us a line |
| Visibility | clear | 5 to 20 km | 1 to 5 km, and once a fog bank of 0.3 to 1 km for 20 to 60 s |
| Sun; cloud shadows | as the photo | 35 to 65 deg; 0 to 30 % | 10 to 35 deg; 20 to 50 % |
| Noise, exposure error, gamma, JPEG, lens | none | mild | strong |
| Ground under water; lens under drops | none | 0 to 5 %; 0 to 3 % | 5 to 20 %; 5 to 20 % |
| Picture older than its attitude, not known to the software | 0 | 5 to 20 ms | 20 to 50 ms |
| Odometry: heading drift; scale; constant error | 0.5 deg/min; 1 %; 0 | 0.5 deg/min; 1 %; 0 to 0.05 m/s | 2 to 4 deg/min; 2 to 5 %; 0.05 m/s |
| Odometry lost and reported, half of the times one picture late | never | once, 5 s | twice, 5 to 30 s; the second time the camera fails too |
| Barometer | +1.5 m | and up to 2 m of drift | and 2 to 4 m of drift and a step of 3 to 6 m |
| Compass | 2 deg | 2 deg | and 30 deg coming and going, or 60 deg at once |

The filter was built for the odometry of calm and day. **The hard level is outside of it on purpose.**

| # | Mark | Limit |
|---|---|---|
| E1 | Hazardous outputs (error over 15 m, level under 15 m), every level | 0 |
| E2 | Misleading outputs (error over the level), every level | 0 |
| E3 | Outputs under 15 m while the loss is reported | 0 |
| E4 | Accepted matches over 10 m off | at most 0.1 % at calm and day, 0.5 % at hard |
| E5 | Trusted time at day | at least 0.7 of that at calm |
| E6 | Error while trusted at day, 95 % | at most 10 m |
| E7 | After a loss at day: trusted again | at least half of the losses within 60 s, of those that began in trust |

Told beside them: 10 m as the limit; hard level's trusted time; how often the search centre was over 60 m off; the worst flights with their cause.
**What decides what.** A miss of E1 or E2 at day comes before all other work. At hard it shows which disturbance the level does not cover: then the same flights are flown with one disturbance left out at a time, only for the flights that failed. At most two tries per cause. After that one version is frozen and flown once over the locked photos (POR-7, POR-8, VIS-7 to VIS-9).
**Not in it:** moving cars, people and crops; shadows of buildings and trees; a season gap over the monsoon (all photos are from October to December); night; heat; a wrong match made by an attacker. Ranges come from the document above, not from our drone.

## Judged, level day, 2026-12-25, 09:00 UTC

68 flights, 3.3 hours, seven blocks; first scoring, nothing changed. 41.6 % of the pictures matched, 30.0 % of the time trusted, 5.8 % under 10 m. Trusted per block: VER-1 20 %, VER-2 16 %, VER-3 23 %, VER-4 26 %, VER-5 71 %, VER-7 24 %, VER-8 22 %. 20 of the 68 flights were never trusted.

| # | Result at day | |
|---|---|---|
| E1 | 0 hazardous (also 0 with 10 m as the limit) | met |
| E2 | 0 misleading | met |
| E3 | 0 trusted while the loss is reported | met |
| E4 | 0 of 9,916 accepted matches over 10 m off | met |
| E5 | needs the calm level | open |
| E6 | 95 % of the errors while trusted under 4.7 m; largest 7.3 m | met |
| E7 | 20 of 29 losses begun in trust are trusted again within 60 s; 2 later (62 and 74 s); 7 not before the flight ended, 31 to 95 s after the loss | met |
