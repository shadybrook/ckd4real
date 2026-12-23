# Public benchmarks for GNSS-denied drone navigation (downward camera vs satellite maps)

Prepared Dec 22, 2026 for Chintan’s GNSS-denied navigation software. Research only: nothing was downloaded, registered for or posted. Thermal datasets are left out, as asked.

## The short answer

AerialVL and UAV-VisLoc are the two public sets worth running first. AerialVL is the only one with real, continuous downward flights plus IMU and a satellite map, with an open (MIT) licence on the repository (the Google Earth tiles keep their own terms), so it can test the whole matcher-plus-filter chain on real footage. UAV-VisLoc is the most-used high-altitude downward set and already has an open-source baseline (GeoAnchor, MIT code) with published per-flight numbers to beat.

On the numbers: your simulated per-fix errors (median about 1.1 m, 95th percentile about 2.9 m, worst about 7 m, on the 30 to 40 percent of frames where you give a fix, with no natural misleading fixes in the dev runs) are better than almost every published real-flight figure. That comparison is not fair to the published work. Your views are rendered from archive imagery, so the camera, lens, lighting, blur and altitude are perfect, and you only score frames you chose to answer. The honest reading is that your integrity-first design is unusual and promising, and that real footage is the missing test.

## Datasets

| Dataset | Real or rendered | Camera | Altitude | Reference map | IMU / sequence | Licence | Fit for you |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AerialVL | Real, 11 sequences, about 70 km, 3.7 to 11 km each, Qingdao | Gimbal RGB, downward imagery | Several, numbers not stated | Google Earth tiles plus two geo-referenced maps; DEM added Jun 2026 | Rosbags with IMU, attitude, altimeter (some missing) | MIT (repo); map imagery keeps Google’s terms | Best |
| UAV-VisLoc | Real, 6,742 images, 11 flights, China | Downward (“ground-down”) | 400 to 2,000 m stated; table shows 405 to 840 m | Google Earth, 0.3 m; 1 month to 6 years older or newer than flight | Lat, lon, height, heading per image; no IMU; survey stills, not video | GitHub copy: none stated. Zenodo v1.0 (May 2026, 197 GB): academic research only, no redistribution | Good for single-fix tests |
| ALTO | Real helicopter, two flights of 150 km and 260 km, Ohio and Pennsylvania | Nadir, fixed, 20 Hz | Not stated (altimeter to 700 m) | NAIP (US public-domain aerial imagery) | GPS-INS at 200 Hz, 1.5 m RMS | Not stated | Very close fit, but only a few km public |
| MUN-FRL | Real, DJI M600 and Bell 412, 9 sequences, 0.4 to 4.9 km | One nadir camera, 20 Hz | Not stated | None supplied: you would need your own map | IMU 400 Hz, RTK and PPK at 5 Hz | CC BY 4.0 | Good sensors, no map; bags 27 to 90 GB each |
| MARS-LVIG | Real, DJI M300, 21 sequences, up to 7.1 km, Hong Kong and Armenia | Downward | 80 to 130 m | None supplied | LiDAR, IMU, RTK at 5 Hz | Not stated | Low altitude, no map |
| VPAIR | Real light aircraft, 2,706 pairs, over 100 km, Bonn to Eifel | Downward | Over 300 m | Renders from public geodata with depth | 6-DoF poses | Academic only, request form | Place-recognition scoring, not metres |
| OrthoLoC | Real, 16,425 images, 47 regions, Germany and US | Nadir and oblique | Low and high (to and above 150 m) | Own 5 cm ortho + DSM, plus government geodata | Per image 6-DoF | Not stated | Stress test for the matcher; maps are unusually sharp |
| AnyVisLoc | Real, about 18,000 images, 15 Chinese cities | Pitch 20 to 90 degrees | 30 to 300 m | Own aerial ortho (7 cm) and Google Earth (0.2 m) | Per image pose | Non-commercial academic only | Mostly oblique and low; partial fit |
| University-1652 / University-Metric (SatFix) | Rendered from Google Earth | Oblique | Not stated | Satellite | No | Release promised | Not a fit (oblique) |

Not covered: Boson-nighttime and other thermal sets (left out for now), and SUES-200 and DenseUAV, which are low-altitude campus sets built for retrieval.

## Published results to compare against

Read the metric column first: these numbers are measured in different ways and are not on one scale.

| Work | Data | Metric | Result |
| --- | --- | --- | --- |
| GeoAnchor, “Knowing When You Do Not Know” (arXiv Dec 2026) | UAV-VisLoc, 10 real flights, 406 to 2,572 m | Median error per flight, sequential filter | 8.4 to 24.8 m on 7 flights with good matching, coverage at least 99.7%; 53 to 648 m on 3 hard flights. Paper has two internal inconsistencies (flight 03 median, coverage of flight 02) |
| Hierarchical matching (arXiv 2506.09748) | AerialVL, 11 sequences | Mean error on non-drift segments; success = under 25 m | 18.7 m, success 81%; SIFT 28.1 m, 41% |
| Same paper | CS-UAV, 9 trajectories (their own) | Same | 17.7 m, success 93% |
| NGPS (arXiv 2607.18936, IROS 2026) | 5 real flights, 60 to 150 m, not public | RMSE vs RTK | 2.94 m overall; 1.8 to 2.7 m at 60 to 100 m; 6.0 m at 150 m |
| AnyVisLoc benchmark (arXiv 2503.10692) | AnyVisLoc, best pipeline | Share of images within 5 / 10 / 20 m | Satellite map: 18.5 / 38.7 / 58.5%. Own aerial map: 74.1 / 87.7 / 94.2% |
| OrthoLoC (NeurIPS 2025) | OrthoLoC | Median translation; recall at 1 m and 1 degree | 0.32 m; 75.4% |
| PiLoT (arXiv 2603.20778) | UAVD4L-2yr, real, 2-year map gap, 3D map | Median translation | 0.92 m; 1.27 m on UAVScenes |
| Season-invariant localization, Kinnari et al. (2021) | 3 real flights in Sweden, oblique, autumn vs summer map | Filter mean error after about 2 km | 26.5 to 30.6 m |
| LSVL, Kinnari et al. (2022) | Real flights, winter vs summer | Lateral error after convergence | 12.6 to 18.7 m |
| TRACE-Loc (Drones 2026) | UAV-VisLoc flights 02 and 10 | Median, tile retrieval | 93.8 m (floor of the tile grid is 48 m) |
| SatFix (arXiv 2610.11049) | University-Metric, oblique | Median per frame | 45.7 m single view, 22.0 m with nine views |

Commercial claims (vendor statements, no published test method):

- Maxar Raptor Guide: “demonstrated absolute accuracy of <10 m RMSE” using Maxar’s 3D terrain data, down to 50 m altitude.
- UAV Navigation VNS01 (Grupo Oesía), Sep 2026: error held to “approximately 30 meters, regardless of the distance travelled” under favourable conditions.

## How your current results compare

Your figures come from the Dec 22 dev runs in your Claude Code session, not from the locked exam: per-fix median about 1.1 m, 95th percentile about 2.9 m, worst about 7 m while a fix is given; fixes on about 31% of frames with the current champion and about 41% with the multi-hypothesis filter in progress; zero natural misleading fixes on dev sites. Deliberately injected wrong-match runs still get some misleading fixes through, and that work stopped mid-run at the usage limit. The closed-loop PX4 pass mark (within 15 m for 5 minutes with GPS off) has not been passed yet.

Where it is not like for like:

1. Rendered versus real views. Your camera images are made from archive imagery, so there is no lens distortion, rolling shutter, motion blur, exposure change, haze, shadows from a different hour, or 3D parallax from buildings and trees. Every published real-flight number includes all of these.
2. You score only frames you answer. Most papers report error on every frame or along the whole trajectory (GeoAnchor near 100% coverage). A fair comparison needs both your fix error and your error when coasting between fixes.
3. Map quality. Your test sites are US places with archive imagery from two different years; I couldn’t confirm the imagery source or resolution. Google Earth in China at 0.3 m with up to six years’ gap, as in UAV-VisLoc, is a different problem.
4. Altitude and terrain. UAV-VisLoc flies 400 to 2,500 m; NGPS flies 60 to 150 m. I couldn’t confirm your simulated altitude, and error scales with it.
5. Metric. AerialVL papers count anything under 25 m as success. Your 15 m closed-loop bar is stricter than that.
6. Integrity. You count misleading fixes; almost no paper does. GeoAnchor says it rejects wrong candidates but reports no rate. This is the area where your work could stand out.

## How to run your pipeline on these without touching the exam seeds

These are suggestions; I haven’t seen your exact folder layout.

1. Keep public data in its own tree (for example ext/dataset-name/) with its own results folder, and never write to the exam seed or exam flight files.
2. Freeze the current champion config and record its git commit before the first external run.
3. Before running, write down which flights are external-dev (allowed for tuning) and which are external-test (run once). For UAV-VisLoc, TRACE-Loc already holds out flights 02 and 10, which makes a reasonable test pair.
4. Run open-loop replay: feed recorded images, height and heading (and IMU where the set has it) into the matcher and filter, use GPS only as ground truth, and score offline. Closed loop can’t be done from logs; keep that in PX4 sim.
5. Write a small adapter per dataset that converts to your frame format: image, camera intrinsics, height above ground (GPS height minus DEM), attitude, timestamp, and a geo-referenced map tile.
6. Report your own metrics (availability, fix error, misleading fixes) and the papers’ metrics on the same run: mean error and under-25 m success for AerialVL, medians for UAV-VisLoc, share within 5, 10, 20 m.
7. Keep the external results out of any decision on the locked pass mark.

Practical notes: AerialVL’s IMU rosbags are on Baidu Netdisk, and 3 of the 11 flights’ raw bags are reported missing (GitHub issues 19 and 24, open, no maintainer reply). Start with the UAV-VisLoc 2 GB sample (flight 03) to build the adapter, since GeoAnchor’s scripts already read it.

## Next experiments

1. UAV-VisLoc flight 03 replay. Run your matcher on the 2 GB sample with GeoAnchor’s numbers beside it. Confirms promise if your fixes on that flight stay under about 10 m with no misleading fixes at any useful availability; rules it out for high altitude if availability falls near zero or wrong fixes pass your integrity checks.
2. Real-image degradation in sim. Add lens distortion, blur, exposure shifts and sun-angle shadows to your rendered views and rerun the dev set. If availability and integrity hold, the sim-to-real gap is likely small; a large drop tells you which effect to fix before buying flight time.
3. AerialVL sequence with IMU. Replay one long sequence through the full filter. Success means a mean error well under 18.7 m (the published best) on the AerialVL protocol and zero misleading fixes; failure means the filter or the coasting model needs work on real IMU noise.
4. Integrity score on public data. Count fixes whose true error exceeds your protection level on every external run. One misleading fix per few thousand fixes or fewer would be a publishable result; more than that means the gates are tuned to the renderer.
5. Your own map on MUN-FRL or MARS-LVIG. Both have nadir cameras, IMU and RTK under real conditions but no map. Check whether open orthophotos exist for those areas and what their licences allow; if they do, this is the closest public match to a real PX4 flight log.

## Review rounds

- Round 1 (check against sources and look for missed work): confirmed NGPS figures from the paper itself instead of a summary site; added PiLoT (two-year map gap, real flights) and TRACE-Loc (UAV-VisLoc held-out flights); noted GeoAnchor’s two internal inconsistencies.
- Round 2 (weak spots): found that AerialVL’s IMU bags are partly missing and only on Baidu, which changes the run order to UAV-VisLoc first; confirmed NAIP is US public domain at 0.6 m standard (0.3 m optional from 2018); found UAV-VisLoc’s licence differs between its GitHub copy (none stated) and Zenodo (academic only).
- Round 3 (reread the comparison for overclaims): softened every claim about your altitude, imagery source and folder layout to say I couldn’t confirm it; corrected the AerialVL licence line (MIT covers the repository, not the Google Earth tiles); added that injected-fault tests still let misleading fixes through. Nothing new found, so I stopped here.

## Sources

- [AerialVL repo](https://github.com/hmf21/AerialVL), [paper record](https://udspace.udel.edu/items/338c0b7c-993b-476c-a095-6820c6f1c031), [missing-bag issue](https://github.com/hmf21/AerialVL/issues/24)
- [UAV-VisLoc paper](https://arxiv.org/html/2405.11936v1), [repo](https://github.com/IntelliSensing/UAV-VisLoc), [Zenodo record](https://zenodo.org/records/19603534)
- [GeoAnchor paper](https://arxiv.org/html/2612.00042), [code](https://github.com/YusufGUNEL/GeoAnchor)
- [Hierarchical matching](https://arxiv.org/pdf/2506.09748)
- [NGPS](https://arxiv.org/pdf/2607.18936)
- [AnyVisLoc benchmark](https://arxiv.org/html/2503.10692v1), [repo](https://github.com/UAV-AVL/Benchmark)
- [OrthoLoC](https://arxiv.org/html/2509.18350v2)
- [PiLoT](https://arxiv.org/html/2603.20778v3)
- [TRACE-Loc](https://mdpi-res.com/d_attachment/drones/drones-10-00794/article_deploy/drones-10-00794.pdf)
- [SatFix](https://arxiv.org/pdf/2610.11049)
- [Season-invariant localization](https://arxiv.org/pdf/2110.01967), [LSVL](https://ar5iv.labs.arxiv.org/html/2212.03581)
- [ALTO](https://arxiv.org/pdf/2207.12317)
- [VPAIR](https://github.com/AerVisLoc/vpair)
- [MUN-FRL](https://mun-frl-vil-dataset.readthedocs.io/en/latest/)
- [MARS-LVIG](https://chennan.site/files/IJRR-LVIG.pdf)
- [Dataset index](https://github.com/michaelschleiss/awesome-aerial-localization-datasets)
- [NAIP licence](https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery)
- [Maxar Raptor release](https://www.businesswire.com/news/home/20250325579897/en/Maxar-Launches-Raptor-a-First-of-its-Kind-Software-that-Unlocks-Next-Gen-GPS-Resilience-for-Autonomous-Systems)
- [UAV Navigation VNS01](https://www.suasnews.com/2026/09/uav-navigation-grupo-oesia-enhances-its-vns01-visual-navigation-system-with-terrain-referenced-navigation-trn-and-satellite-map-matching-for-precision-gnss-denied-operations/)
