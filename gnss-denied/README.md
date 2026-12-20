# GNSS-denied navigation: simulation first

A separate project from Board C. Nothing here reads or writes Board C files.

The end goal is our own flight software that locates, navigates and finishes a
mission with no GNSS and no operator. Betaflight (and ArduPilot as a
reference) are interim flight stacks. The nav stack's output (position,
uncertainty, health) stays independent of the flight stack, so either one, and
later ours, plugs into the same interface. For Betaflight that is
`MSP2_SENSOR_GPS`, whose `hAcc` field feeds `position_estimator.c`
(checked in the pinned checkout `e1187fd`).

## Stages

| Stage | What runs | Passes when |
|---|---|---|
| **S0** (here) | Down-camera renderer + scripted flight, open loop | Map-match error vs ground truth is measured and plotted |
| S1 | Closed loop hover/position hold, GPS off | Holds within X m for 5 min |
| S2 | 1 km waypoint mission, GPS off | Lands within Y m of target |
| S3 | 3 x 3 km with injected failures | Never confidently wrong; failsafes fire |
| S4 | Same physics through Board C's Betaflight SITL | Hover/step responses match |
| S5 | Hardware in the loop | Later, on the new board |

X, Y and the false-fix limit are locked before S1.

## S0 layout (`sim/s0/`)

| File | Role |
|---|---|
| `frames.py` | ENU world, FLU body, OpenCV camera, pinhole projection, attitude from thrust |
| `world.py` | Procedural desert: camera "world" vs older onboard map and DEM (deliberately different) |
| `render.py` | Ray-cast every pixel onto the terrain (march + bisect), then sensor effects |
| `trajectory.py` | ~1.9 km closed loop at 10 m/s, attitude from gravity + acceleration + drag in wind |
| `navfix.py` | One absolute fix: orthorectify with the ESTIMATED pose, then match to the map |
| `match_ported.py` | Your matcher, `visual-slam-gnss-denied/corridor_benchmark/localize.py` @ `b792c23`, copied byte-for-byte |
| `test_s0.py` | Convention checks (below) |
| `run_s0.py` | Scenarios, metrics, plots into `results/s0/` |

Run (project venv `.venv`, pinned in `requirements.lock`):

```sh
cd sim/s0
../../.venv/bin/python test_s0.py
../../.venv/bin/python run_s0.py --out ../../results/s0_v2
../../.venv/bin/python evaluate_v2.py
```

## What the checks guard

- Phase-correlation shift sign (your own `assert_shift_convention`).
- Camera geometry against hand-computed points (nose east/north, tilt direction).
- Ray cast: every pixel lands on the terrain (residual < 1 cm) and re-projects to its own pixel (< 0.01 px).
- Render, then orthorectify with the same pose, reproduces the world texture (correlation > 0.95).
- End to end: an 18 m prior error is corrected to < 0.5 m when the map is the same imagery.
  A flipped sign or a half-pixel slip fails this.
- Anti-cheating: the onboard map correlates with the world below 0.95 but above 0.2.

Ground truth enters only the renderer and the scorer. `navfix.py` sees the
prior position, baro altitude (1.5 m bias, 0.3 m noise), attitude with
0.5 deg tilt and 2 deg heading error, the onboard map and the onboard DEM
(smoothed, noisy, 0.7 m bias).

## Real desert data (`data/kelso/`)

Kelso Dunes, Mojave National Preserve, CA. UTM 11N (EPSG:26911), 1666 x 1666 px at 0.6 m (999.6 m square),
corners on NAIP 2024's native pixel grid. Fetched from Microsoft Planetary Computer's data API by
`data/fetch_kelso.py` (server-side crop, about 99 MB in all); `data/verify_kelso.py` checks it. URLs and
SHA-256 for every file are in `data/kelso/manifest.json`. NAIP and 3DEP are US-government public domain.

| Window | Top-left (E, N) | Contents | 2024 vs 2020 | 2024 vs 2018 |
|---|---|---|---|---|
| `mixed` | 616999.8, 3861991.8 | dune edge, dirt road and junction, vegetated dry wash | corr 0.89, shift 0.4 m | corr 0.34, shift 3.6 m |
| `dunes` | 615000.0, 3865000.2 | dune field only | corr 0.65 (response 0.05) | corr 0.11 (response 0.03) |

- World (what the camera sees): NAIP 2024-05-02. Maps: NAIP 2020-04-16 (same season), NAIP 2018-08-31 (late summer, higher sun, flatter shading).
- Elevation: USGS 3DEP seamless 1/3 arc-second (~10 m), resampled bilinearly to the 0.6 m grid. No 1–2 m lidar covers this site.
  `mixed` spans 767–795 m, `dunes` 737–854 m. Use as the onboard DEM and, for now, the world DEM too.
- The 2024 PNG is pixel-identical to a GeoTIFF of the same request whose tags give 0.6 m pixels and the
  requested corner (PixelIsArea: the corner is the outer edge of pixel (0, 0); its centre is +0.3 m E, -0.3 m N).
- The shift column is the year-to-year registration error of the imagery itself. With 2018 as the map, a
  ~3.6 m fix error floor comes from the data, not the matcher. In `dunes` the response is too low for the
  shift to mean anything: the dunes moved.
- PNG rows run north to south (row 0 = north edge); the S0 sim stores rows south to north. Flip on load.

## S0 results on real imagery (Kelso, `results/s0/kelso_*`)

World = NAIP 2024 draped on 3DEP; onboard DEM = 3DEP smoothed + 0.4 m noise + 0.7 m bias.
Altitude = highest terrain in the window + 100 m. One 1.9 km loop, 2 Hz, 360 frames each.

| Scenario | Map | Prior (median) | Accepted | Error median / 95% / max | > 5 m | > 10 m |
|---|---|---|---|---|---|---|
| `kelso_mixed_2020_gps` | 2020 | 2.3 m | 82% | 1.6 / 3.4 / 5.5 m | 1.0% | 0 |
| `kelso_mixed_2020` | 2020 | 21 m | 80% | 1.6 / 3.4 / 5.3 m | 1.0% | 0 |
| `kelso_mixed_2018` | 2018 | 21 m | 80% | 3.6 / 6.1 / 7.6 m | 16% | 0 |
| `kelso_dunes_2020` | 2020 | 21 m | **0%** | none | none | none |
| `kelso_dunes_2018` | 2018 | 21 m | **0%** | none | none | none |

- 2018's error is a constant +3.46 m east bias plus the same ~1.6 m scatter as 2020. The bias matches the
  3.55 m registration offset between the 2018 and 2024 photos, so it is the map's error, not the matcher's.
  A map's own georeferencing accuracy is a floor on the fix.
- Dunes: 358 of 360 frames stop at the texture gate (`textured()`, std > 10 grey levels); only 19% of
  80 m dune patches pass it (median std 8.6). No accepted fix, so no wrong fix. A refusal is the right answer
  until a contrast-normalised or learned matcher is tested here.
- The `mixed_2020` and `mixed_2018` rejection counts are equal by coincidence: 16 frames flip between
  accepted and rejected, in opposite directions.
- The world texture is 0.6 m but the camera's GSD is ~0.25–0.3 m, so rendered frames are softer than a real camera's.

## Matcher v2 (`matcher_v2.py`, `gates.py`, `evaluate_v2.py`, `results/s0_v2/`)

v2 = local contrast normalisation (4 m), location from the NCC peak refined by your ECC step,
plus gates: noise floor, NCC peak strength, NCC margin over the runner-up 6 m away, and odometry
consistency (a fix must agree with an earlier one from the last 10 s once simulated VIO motion is
removed). v1's phase correlation fails on smooth texture (168 m off in `test_s0.py`), so it is only a
logged second opinion; calibration found that gating on it adds nothing.

Environment: `gnss-denied/.venv` (Python 3.13, `requirements.lock`). It replaces the SLAM repo's
venv, which was deleted outside this project on 16 Dec. v1 re-run there is **byte-identical** to the
original S0 run in all 8 scenarios.

Thresholds were chosen on the procedural `drift` run only (most fixes with zero over 5 m) and
frozen: `ncc_best_min 0.2, ncc_margin_min 0.15`, phase gate off. Every other run is held out.

| Run | | v1 accepted | v1 med / p95 / max (m) | v1 >5 m | v2 accepted | v2 med / p95 / max (m) | v2 >5 m | v2 >10 m |
|---|---|---|---|---|---|---|---|---|
| `gps` | held out | 72% | 1.5 / 3.3 / 5.3 | 1 | 69% | 1.5 / 3.2 / 4.4 | 0 | 0 |
| `drift` | calibration | 71% | 1.7 / 4.0 / **25.5** | 3 | 65% | 1.4 / 3.4 / 4.5 | 0 | 0 |
| `drift_hard` | held out | 4% | 3.0 / 6.7 / 7.8 | 3 | 0% (1 fix) | 2.7 | 0 | 0 |
| `kelso_mixed_2020_gps` | held out | 82% | 1.6 / 3.4 / 5.5 | 3 | 87% | 1.6 / 3.4 / 5.5 | 3 | 0 |
| `kelso_mixed_2020` | held out | 80% | 1.6 / 3.4 / 5.3 | 3 | 87% | 1.6 / 3.5 / 5.9 | 3 | 0 |
| `kelso_mixed_2018` | held out | 80% | 3.6 / 6.1 / 7.6 | 46 | 87% | 3.7 / 6.2 / 7.6 | 55 | 0 |
| `kelso_dunes_2020` | held out | 0% | none | 0 | 4% (13) | 1.3 / 3.8 / 4.2 | 0 | 0 |
| `kelso_dunes_2018` | held out | 0% | none | 0 | 1% (4) | 2.4 / 3.5 / 3.6 | 0 | 0 |

What it shows, and what it does not:
- Stage 1 (distinctiveness) does the work. The odometry gate rejected only each run's first frame
  (nothing earlier to agree with). It is proven by the synthetic test in `test_s0.py`, not yet by a
  real outlier: no held-out run produced a v2 candidate over 10 m for it to catch.
- The 25 m v1 outlier is gone, but that was the calibration run (in-sample). Out-of-sample evidence
  that v2 removes such outliers needs more seeds and loops.
- Kelso `mixed`: more fixes than v1 (87% vs 80%), same accuracy. The >5 m fixes are the scatter tail
  (max 5.9 m). With 2018 they are the map's 3.5 m registration bias, which no gate can see.
- Dunes: v2 gives them a fair test, and the answer is mostly "weak peak" (343–349 of 360 frames: the
  2024 view looks like nothing in the 2020/2018 map). The dunes moved. That is a limit of
  map-matching against year-old imagery over active sand, not a contrast problem.

## S0 limits (not modelled yet)
- No cast shadows, lens distortion, rolling shutter or motion blur (blur is about 0.08 px at 10 m/s with a 2 ms exposure).
- Open loop: fixes are scored, not fed back. No IMU or VIO yet (S1).
- 1 x 1 km world. 3 x 3 km needs tiling to fit 8 GB at 0.25 m texture.
- One loop, one seed per scenario. Confidence intervals need many seeds (cloud batch later).
