# GNSS-denied navigation: simulation first

A separate project from Board C. Nothing here reads or writes Board C files.

The end goal is our own flight software that locates, navigates and finishes a
mission with no GNSS and no operator. **PX4 is the interim flight stack** (owner's decision, 2026-12-22; it was
Betaflight). The nav stack's output (position, uncertainty, health) stays independent of the flight stack, so
ours can replace it later; PX4's licence (BSD 3-clause) allows closed software on top. Interface: PX4's auxiliary
global position input, meant for visual navigation, see `px4/README.md`. Board C is not affected.

> **Correction, 2026-12-22.** Every result in rounds up to 4 was measured with an attitude error that the
> simulator redrew **every frame**. Real attitude errors persist, and the filter was averaging this one away.
> With a persistent error of the same size, the round-4 champion gives **152 hazardous and 320 misleading
> outputs** (natural flight, 25 sites), and its 95% error at good sites is 1.5-3.5 times larger. Read "0
> hazardous" in rounds 1-4 as "under white attitude noise". Round 5 corrects the exam and replaces that champion.

## Stages

| Stage | What runs | Passes when |
|---|---|---|
| **S0** (here) | Down-camera renderer + scripted flight, open loop | Map-match error vs ground truth is measured and plotted |
| S1 | Closed loop hold and moving flight, GPS off, in PX4's own simulator with our renderer | Holds within 15 m for 5 min, integrity met (below) |
| S2 | 1 km waypoint mission, GPS off | Lands within Y m of target |
| S3 | 3 x 3 km with injected failures | Never confidently wrong; failsafes fire |
| S4 | PX4 on a real Pixhawk-class controller, simulated flight (hardware in the loop) | Latency measured; losing the nav computer triggers a safe failsafe |
| S5 | Outdoor flights: first in shadow (GNSS flies, ours only logs, RTK as truth), then GNSS off | No protection-level violation in shadow before any GNSS-off flight |

S1's limits are locked (below). Y (S2's landing radius) is set before S2.

### S1 requirements (locked 2026-12-20; moving flight added by the owner 2026-12-23)

| Requirement | Value |
|---|---|
| Alert limit (AL) | 15 m horizontal |
| Integrity | P(error > AL while PL < AL) below 1e-4 per output, over all flights and terrain |
| Hold (X) | true position within 15 m of the commanded point for 5 min, GPS off |
| **Moving flight** | after the hold, GPS off, VIO with an extra constant 0.05 m/s velocity error: true position within 15 m of the commanded point during the whole 300 m survey pattern, and no hazardous output. At least 20 flights on at least 4 sites, all must pass. A flight counts only if the same flight **fails** without our fixes |
| Every output carries | position, protection level, healthy = PL < AL |

A claim of meeting the integrity limit needs enough independent flight time that zero hazardous
outputs gives a one-sided 95% bound below 1e-4. Availability (PL < AL) is reported per terrain class,
not promised for all terrain.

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
- Batch: 20 loops per scenario (below). Loop shapes stay within the window; no 3 x 3 km yet.

## S0 batch: 20 loops per scenario (`batch_s0.py`, `evaluate_batch.py`, `results/s0_batch/`)

Run in the cloud (Linux x86-64, 4 cores, same `requirements.lock`), 160 loops, about 1 h 50 min.

**Reproducing the Mac results first.** On Linux, v2's accept/reject decision matches the Mac run on every
frame of all 8 scenarios, and v2 fix errors agree within 0.3 mm. The files are not byte-identical
(floating-point differences around 1e-5 in rendering between Apple Silicon and x86-64). v1's phase
correlation amplifies that: one frame each in `gps` and `drift` flips accept/reject, and `drift`'s worst
v1 fix is 26.7 m here vs 25.5 m on the Mac. `evaluate_v2.py`'s "byte-identical" check therefore only
holds on the same machine type. Loop 0 of the batch is the original loop and seed, and it is
byte-identical to `run_s0.py` on the same machine. The re-fetched Kelso tiles match every SHA-256 in
`manifest.json`, and `verify_kelso.py` and `test_s0.py` pass.

**Loops.** Loop k > 0 draws from seed (11, k): centre, two harmonics per axis, climb, speed 8–12 m/s,
wind 0–5 m/s from any direction, new phases for the prior drift, new sensor-noise seed. Index k is the
same loop in every scenario. Max tilt over all loops: 32.5 deg; lowest AGL: 101 m. Compute: 7 CPU-hours. Gates are the
frozen s0_v2 thresholds (`ncc_best_min 0.2, ncc_margin_min 0.15`), not re-tuned.

| Scenario | v1 accepted | v1 max | v1 >10 m | v2 accepted [95%] | v2 med / p95 / max (m) | v2 >5 m | v2 >10 m |
|---|---|---|---|---|---|---|---|
| `gps` | 81.6% | 6.7 | 0 | 78.3% [76.8–79.5] | 1.5 / 3.3 / 6.0 | 0.2% | 0 |
| `drift` | 80.7% | **26.7** | 1 | 74.5% [72.7–76.2] | 1.6 / 3.3 / 5.8 | 0.2% | 0 |
| `drift_hard` | 4.1% | **25.6** | 11 (9 loops) | 1.2% [0.6–1.8] | 1.8 / 3.3 / 4.6 | 0 | 0 |
| `kelso_mixed_2020_gps` | 78.3% | 7.9 | 0 | 88.5% [87.6–89.5] | 1.6 / 3.5 / 7.9 | 0.4% | 0 |
| `kelso_mixed_2020` | 77.9% | 7.8 | 0 | 88.4% [87.6–89.3] | 1.6 / 3.5 / 7.1 | 0.3% | 0 |
| `kelso_mixed_2018` | 78.1% | 9.8 | 0 | 88.2% [87.3–89.1] | 3.8 / 6.2 / 9.7 | 20% | 0 |
| `kelso_dunes_2020` | 0.1% | 8.7 | 0 | 3.3% [2.2–4.6] | 2.1 / 4.4 / 5.7 | 2.3% | 0 |
| `kelso_dunes_2018` | 0% | – | 0 | 1.1% [0.5–1.9] | 1.6 / 4.0 / 5.6 | 1.4% | 0 |

Intervals: bootstrap over loops. Full table with one-sided bounds: `results/s0_batch/evaluation_batch.md`.

What it shows:
- **v2 had no fix over 10 m in 160 loops** (27,717 accepted fixes). With zero events the one-sided
  95% bound is under 0.1% per fix in the procedural and `mixed` runs. v1 had 12 fixes over 10 m (up to
  26.7 m), all in held-out loops. This is the out-of-sample evidence the single run lacked.
- **Stage 1 caught every natural wrong candidate.** Every v2 candidate over 10 m (about 11,000, mostly
  dunes and `drift_hard`) failed stage 1, almost all as `weak_peak`. The odometry gate never saw a
  natural outlier, so it is still tested only by injection (below).
- `mixed_2018`'s 20% over 5 m is the map's 3.5 m registration bias plus scatter (max 9.7 m), as before.
- Dunes stay mostly unsolved: 1–3% of frames give a fix, none over 10 m.

**Injected confident wrong fixes** (decision layer only: a real frame's v2 candidate replaced by truth +
10–60 m with features that pass stage 1; events at least 12 s apart):

| Injection | Accepted (all scenarios) |
|---|---|
| single wrong frame | 4 / 1,705 frames (0.2%) |
| 3 frames, new random offset each | 53 / 4,758 frames (1.1%) |
| 3 frames, **same** offset (stuck on the wrong place) | **3,154 / 4,728 frames: every event got 2 of 3 frames through** |
| same, with `min_support=2` (what-if, not adopted) | 1,580 / 4,728: every event still got 1 frame through |

- The gate rejects isolated wrong fixes, as designed. 3 of the 4 single-frame leaks are in `mixed_2018`,
  where real fixes carry the 3.5 m bias (not yet examined one by one).
- **It cannot reject a wrong match that repeats.** Frames stuck on the same wrong place agree with each
  other once odometry is removed, so from the second frame on they support each other. Raising
  `min_support` only delays this by a frame. The defence has to come from the estimator: gate each fix
  on its innovation against the propagated state (S1, with IMU/VIO), or require support from fixes older
  than a burst can be. Before S1, add a stuck-match test to `test_s0.py`.
- Cost to real fixes: at most 4.3% lost (dunes, where real fixes are few), 0% in `gps`, `drift`, `mixed`.

## Step 1: navigation filter with innovation gating (`estimator.py`, `test_estimator.py`, `evaluate_estimator.py`)

Why: the batch showed the stage-2 gate passes any wrong match that repeats. `estimator.py` is a
causal Kalman filter over VIO odometry and map fixes. It also estimates the VIO's heading and scale
drift, gates every fix on its innovation (chi-square 99.9%), and reports a protection level
`PL = 6 sigma + 6 m` (6 m = NAIP's georeferencing spec, the map error no gate can see). Stage-1
thresholds are unchanged. Filter numbers come from the S0 noise models and the `drift`
calibration run, set before scoring. Scored on the same 160 batch loops, every frame, at the locked 15 m alert limit:

| Scenario | Nav error med / p95 / max (m) | Frames > 15 m | MI (err > PL) | HMI | PL < 15 m |
|---|---|---|---|---|---|
| `gps` | 0.5 / 1.3 / 2.9 | 0 | 0 | 0 | 100% |
| `drift` | 0.6 / 1.4 / 3.7 | 0 | 0 | 0 | 99.8% |
| `kelso_mixed_2020` | 0.7 / 1.4 / 3.1 | 0 | 0 | 0 | 100% |
| `kelso_mixed_2018` | 3.5 / 5.0 / 6.3 | 0 | 0 | 0 | 100% |
| `drift_hard` | 5.2 / 40.6 / 63.3 | 416 (3 loops) | 0 | 0 | 7.6% |
| `kelso_dunes_2020` | 5.6 / 14.8 / 16.7 | 139 (4 loops) | 0 | 0 | 15% |
| `kelso_dunes_2018` | 6.6 / 18.0 / 23.9 | 288 (4 loops) | 0 | 0 | 8.4% |

- Fused error is about half the single-fix error (p95 1.4 m vs 3.3 m) where fixes are frequent.
- **No misleading output in any natural run**: whenever the error was large (dunes, `drift_hard`),
  the PL said so. In those runs the system is honest but unavailable.

Injected confident wrong fixes (10–60 m, same method as the batch, plus a 10 s stuck match):

| | Frequent fixes (`gps`, `drift`, `mixed` x3) | Sparse fixes (dunes x2, `drift_hard`) |
|---|---|---|
| stuck 3 frames, used / (stage-2 gate) | **0 / 2,778** (1,854) | 292 / 1,674 (1,116) |
| stuck 10 s, used / (stage-2 gate) | **0 / 11,280** (10,717) | 1,946 / 6,820 (6,479) |
| HMI frames (15 m AL) | 0 | 4,431 |

- **Where fixes are frequent, the stuck-match hole is closed:** 0 wrong fixes used, against about 12,600
  through the stage-2 gate.
- **Where fixes are rare it is not.** Every wrong fix got in while the filter's own sigma was large
  (median 16 m, after long gaps without fixes), so a 10–60 m wrong match fell inside the gate, and
  the rest of a stuck burst followed it. Geometry alone cannot tell a persistent, self-consistent wrong
  match from the truth when the vehicle itself is uncertain. Defences, for the next steps: keep sigma
  small without imagery (terrain-relative cues such as a laser altimeter against the DEM, a better
  VIO model), require longer support while uncertain, carry several hypotheses instead of one, and
  confirm with a second, independent matcher.
- This injection is adversarial (a confident wrong fix every ~13 s). In the natural runs, stage 1 passed
  none of about 11,000 candidates over 10 m. The natural rate is what bounds real-world HMI, and 160
  loops are too few to bound it at the 1e-4 level.
- **Alert limit:** at 10 m the 6 m map term left only 73–89% availability even where errors were small
  (PL < 10 m needs sigma < 0.67 m). At the locked 15 m it is 99.8–100% on frequent-fix terrain.
  The larger limit also widens the window for hazardous output once a wrong match is in: injected
  HMI on sparse terrain rose from 897 to 4,431 frames. Closing that is step 2's job, not the limit's.

## Step 2: the gauntlet (25 sites, locked scorer)

`data/fetch_sites.py` fetches 1 km windows over 25 US sites in 9 terrain classes. Each site has the
newest NAIP image as the world, a flight 2–3 years older as the onboard map (0.3–0.6 m, resampled to
0.6 m), and 3DEP elevation. Every site was checked by eye. Five labels were corrected, and dev/test
were balanced per class, before any result existed (12 dev, 13 test). `gauntlet.py` flies 6 loops per
site, 150 in all, with the batch's loop seeds at highest terrain + 100 m. `nav_system.py` is the system
under test and the only thing an improvement may change. `evaluate_gauntlet.py` (scorer) and
`compare_gauntlet.py` (promotion rule) are locked by SHA-256 in `results/gauntlet/SCORER_LOCK.json`,
together with every site's image checksums. `test_lock.py` fails if anything drifts. The scorer
hides truth from the system and scores every output at the 15 m alert limit, natural and with injected
confident wrong fixes.

**Promotion rule (locked):** on dev, natural HMI stays 0, injected HMI does not increase, and mean
per-class availability rises by more than 0.5 points. Test is reported, never optimised on.

**Bug found and fixed on the way.** `render.py` cached each DEM's height range by `id()`. Python reuses
ids after an object is freed, so a process that loads site after site could ray-cast with the previous
site's range. The first gauntlet run had 57 crashed and 11 silently corrupted loops (render residuals of
164–1601 m). They were all discarded and the whole gauntlet re-flown. Every earlier result (`s0`, `s0_v2`,
`s0_batch`: 176 runs) has render residual under 1 cm, so none was affected. `test_render_cache.py` fails
on the old code, and `gauntlet.py` now rejects any loop with a residual over 1 cm (max this run: 5 mm).

**Baseline `v2+kf` (frozen s0_v2 gates + step 1 filter):** full table in `results/gauntlet/score_v2_kf.md`.

| Split | Outputs | Natural HMI | Natural MI | Injected HMI single / stuck 10 s | Mean class availability |
|---|---|---|---|---|---|
| dev (12 sites) | 24,924 | **0** | 0 | 0 / 2,530 | 35.8% |
| test (13 sites) | 27,001 | **0** | 130 | 3 / 1,875 | 48.8% |

| Availability | Sites |
|---|---|
| > 95% | `amboy`, `kelso_mixed`, `west_texas`, `monument_valley`, `nebraska_sandhills` |
| 50–95% | `idaho_conifer` 87%, `gila_bend` 83%, `west_virginia` 77%, `rocky_mountain` 75%, `craters_moon` 67%, `garden_city` 66%, `outer_banks` 66%, `white_sands` 54% |
| < 20% | `minnesota_lakes` 18%, `kelso_dunes` 6%, `badlands` 5%, `chandler` 4%, `central_valley` 1%, `ozarks` 1%, `wichita`, `champaign`, `mississippi_delta`, both playas, open water: 0% |

What it shows:
- **Never confidently wrong on real terrain**: 0 hazardous outputs in 51,925, on all 25 sites. The
  scorer's "≤1.2e-4" bound treats outputs as independent, and at 2 Hz with filter memory they are not.
  The honest independent sample is closer to the 150 loops, so **this does not yet demonstrate the 1e-4
  S1 limit**. It needs far more flight time, which is what the gauntlet is for.
- **`west_virginia` has 130 misleading outputs** (error above PL, though no hazardous ones): while
  available, errors are 7 m median and 13 m max. The world is autumn and the map summer, over 320 m of relief, so the PL is too
  optimistic there. It is the first real integrity warning, and the next filter change must fix it.
- **The biggest availability loss is geometry, not terrain.** At flat sites 35–48% of frames are
  `patch_outside_image`: at 100 m above ground and up to 30 deg tilt, the 80 m ground patch does not fit
  in the camera view. Altitude, patch size or patch placement is a design choice; it needs the gauntlet
  re-flown, since it changes the matcher's inputs.
- **Terrain limits, the honest "no":** featureless playas and open water (0%, as intended); farmland whose
  fields are bigger than the patch (repeating, `not_distinct`) or changed crop and flooding between years
  (`mississippi_delta`); forest whose canopy changed (`ozarks` 89% `weak_peak`); a city where trees and
  building lean differ between years (`wichita`); moving dunes.
- Injected stuck wrong matches still get through wherever fixes are sparse (step 1's known limit), and
  white sands let 3 single wrong frames through.

## Round 1 of the improvement loop: patch fallback + adaptive fix noise

Two changes, both found by the gauntlet baseline:
1. **Patch fallback** (`navfix.py`, matcher input; gauntlet re-flown with `--patch-sizes 80 70 60 50`).
   The north-up 80 m patch does not fit the 640 x 480 frame near 45 deg headings (70–73% of those frames
   were lost, 0% at cardinal headings). Smaller sizes are tried only when 80 m does not fit, so frames
   that fitted are unchanged: the default path is byte-identical, checked on a batch loop and on every
   80 m frame of a gauntlet loop. First flights archived in `results/gauntlet_flights/f1_patch80/`.
2. **Adaptive fix noise** (`estimator.py` `adapt_window`, candidate `nav_system_v3.py`). The filter
   estimates its fix noise from its last 20 used innovations (covariance matching, floor 1.5 m, cap
   5 m), so the PL widens where fixes scatter more than 1.5 m. With adaptation off it is identical to
   step 1 (checked on 20 archived loops). **Disclosure:** this was designed after seeing
   `west_virginia`'s misleading outputs, and `west_virginia` is a test site, so it is no longer clean
   held-out evidence for this change.

Locked scorer `7b42a1aa0378`, same 25 sites and loop seeds:

| System | Dev availability | Test availability | Natural HMI | Natural MI (test) | Injected stuck HMI dev / test |
|---|---|---|---|---|---|
| baseline `v2+kf`, 80 m patch | 35.8% | 48.8% | 0 | 130 | 2,530 / 1,875 |
| `v2+kf` + patch fallback | **38.3%** | **51.2%** | 0 | 130 | 2,495 / 1,860 |
| `v2+kf+adaptR` + patch fallback | 37.6% | 50.2% | 0 | **1** | **1,785 / 1,308** |

Locked promotion rule (`compare_gauntlet.py`, dev only):
- patch fallback over baseline: **PROMOTE** (+2.4 points, integrity held).
- adaptR + patch fallback over baseline: PROMOTE (+1.8 points).
- adaptR over patch fallback alone: **REJECT** (-0.7 points). The rule counts availability and
  hazardous output only, so a change that removes misleading output and cuts injected hazardous output
  by 28–30% loses for costing 0.7 points of availability. That is a gap in the rule; changing a locked
  rule is the owner's decision.

What changed where:
- Patch fallback helps sites with texture at all headings: `garden_city` 66→83%, `gila_bend` 83→98%,
  `outer_banks` 66→77%, `central_valley` 1→7%, `wichita` 0→5%. On most farmland the recovered frames
  then fail distinctiveness (fields larger than the patch), so the gain there is small.
  `wichita` (test) injected stuck HMI rose 276→328: more frames reach the filter, including injected ones.
- adaptR: `west_virginia` MI 130→1 at 77→71% availability. `idaho_conifer` 88→76% and `rocky_mountain`
  75→70% lose the most: forest and steep terrain scatter fixes by about 3 m, so the honest PL is wider.

### Rule amended and champion promoted (2026-12-22, owner's decision)

The owner amended the locked promotion rule (`compare_gauntlet.py`) and re-locked it (`SCORER_LOCK.json`:
scorer unchanged at `7b42a1aa0378`, rule hash updated). The old rule rewarded only availability, so it
rejected a change that removed misleading output and cut injected hazardous output by ~30%. Added:
natural MI must not increase on dev, and a **safety fix** path: lower natural MI or lower injected HMI,
at a cost of no more than 1.0 point of dev availability.

Re-applied to the same score files: patch fallback over baseline PROMOTE (improvement, +2.4); adaptR over
patch fallback **PROMOTE (safety fix: dev injected HMI 2,495 → 1,785, availability −0.68)**; both together
over baseline PROMOTE (+1.8). Decided on dev alone; test was not used.

**Current champion:** `nav_system.py` = `v2+kf+adaptR`, on gauntlet flights with the patch fallback.
Dev 37.6% / test 50.2% mean class availability, 0 natural HMI, 1 natural MI (test, `west_virginia`). The
previous system is kept as `nav_system_v2kf.py`. Rescoring the renamed champion reproduces its score
file exactly.

## Round 2: map certification (`data/certify_maps.py`, `certificate.json` per site)

No gate or filter can see a constant map offset, so the PL's map term was NAIP's blanket 6 m spec, and
`west_virginia`'s map is 7 m off. Certification bounds each map from **archive imagery only**: up to two
other NAIP flights of the window, older than the mission (the world image is never read). Each map is
cut into 16 tiles of 250 m and phase-correlated against each archive year (contrast normalised). A tile
counts if response ≥ 0.15 and shift < 15 m, a pair counts with ≥ 6 tiles, and the pair offset is the
median tile shift. Certified: `bound = max(2, 1.5 x largest pair offset + 1)` m. Otherwise: 6 m spec.
These constants were fixed before any certified result was scored. A known 3.0 / 1.8 m synthetic shift is
recovered exactly.

| Result | Sites |
|---|---|
| **Flagged** (map disagrees with archive by > 5 m) | `west_virginia` 9.2 / 8.3 m → bound 14.8 m; `ozarks` 9.5 / 7.4 m → 15.3 m; `minnesota_lakes` 5.4 m → 9.0 m |
| Known offset confirmed | `kelso_mixed` vs 2018: 3.3 m (S0 measured 3.5 m) → 6.0 m |
| Certified tight (2.0–2.9 m) | 16 sites. **Weak:** `kelso_dunes`, `idaho_conifer`, `wichita` rest on a single counted pair |
| Uncertified (no registrable texture) | both playas, open water, `champaign`, `mississippi_delta` → 6 m |

`west_virginia`'s bad map is found from the archive alone, before flight.

Scorer change (re-locked, `673733516d5c`): a system whose `navigate()` takes `map_info` receives the
site's certificate, and certificates are in the lock. Both earlier systems rescore **identically** under
the new scorer.

| System | Dev avail. | Test avail. | Natural HMI / MI | Injected stuck HMI dev / test | Rule |
|---|---|---|---|---|---|
| champion `v2+kf+adaptR` | 37.6% | 50.2% | 0 / 1 | 1,785 / 1,308 | — |
| `mapcert`: PL uses the certificate (tighter or wider) | 39.6% | 47.8% | 0 / 0 | 2,078 / 1,366 | **REJECT** (injected HMI up) |
| `mapcert-widen`: certificate only widens beyond 6 m | 37.5% | 45.2% | 0 / **0** | **1,619 / 1,185** | **PROMOTE** (safety fix, −0.04) |

- **Tightening is not safe yet.** A smaller PL also makes any wrong fix that slips in on sparse terrain
  (step 1's open hole) hazardous sooner: `white_sands` let 13 single wrong frames through instead of 2.
  The availability it offers (`idaho_conifer` 76→92%, `rocky_mountain` 70→79%) is worth taking once that
  hole is closed.
- **Widening is the promoted use** (chosen after `mapcert` was rejected; labelled as such). It removes the
  last misleading output, and `west_virginia` goes to 0% available: a map certified only to ±14.8 m
  cannot support a 15 m alert limit, so the system refuses to say "healthy" there. Most of the test
  drop (50.2→45.2%) is that refusal.
- Next for maps: correct a flagged map instead of only distrusting it, by shifting it to the consensus of
  the archive years. That turns `west_virginia`'s refusal back into availability without hiding the
  offset.

**Champion now:** `nav_system.py` = `v2+kf+adaptR+mapcert-widen`: 0 hazardous and 0 misleading outputs in
51,925, dev 37.5% / test 45.2%. Previous champions kept as `nav_system_v3adaptR.py` and `nav_system_v2kf.py`.

## Round 3: the stuck-wrong-match hole (halved, not closed)

Diagnosis on dev: 98.9% of stuck wrong matches enter while the system is already "not healthy" (median
PL 111 m), when the gate is wide. It then believes them after about a second. Tried, all scored by the
locked scorer against `mapcert-widen`:

| Candidate | Dev avail. | Test avail. | Injected stuck HMI dev / test | Rule |
|---|---|---|---|---|
| champion `mapcert-widen` | 37.5% | 45.2% | 1,619 / 1,185 | — |
| `confirm160`: return to healthy needs agreeing fixes on 3 non-overlapping patches (160 m) | 32.3% | 38.4% | **0** / 21 | **REJECT** (−5.2 points) |
| `theta0.11`: VIO heading noise set from the simulated drift | 38.5% | 47.4% | 1,903 / 1,370 | **REJECT** (injected HMI up) |
| `refuse`: no fixes from an **uncertified** map | 37.5% | 45.2% | **882 / 403** | **PROMOTE** (safety fix, ±0.0) |

- **`refuse`** uses the certificate status from round 2, with no new constant. A map that cannot be
  registered against other years of itself (both playas, open water, `champaign`,
  `mississippi_delta`) gives no usable evidence, so its matches are ignored however long they last.
  None of those sites had any availability to lose. Disclosure: the idea came from per-site results, and
  the per-site test results had been printed in earlier rounds, so test is not blind for it.
- **`confirm160` is not a cure.** The exam's stuck match lasts 10 s (~100 m), so a 160 m rule beats it
  by construction. `stress_stuck.py` (dev only) uses durations the exam lacks: hazardous frames for
  10 / 20 / 30 / 60 s go from 1,529 / 2,880 / 2,873 / 4,568 to 54 / 889 / 2,027 / 4,288. At good sites its
  cost is about 9 points, consistent with a one-time 16 s delay at startup on 3-minute loops. Code kept,
  off by default (`confirm_step_m`).
- **A laser altimeter alone would not close it** (`altimeter_feasibility.py`, dev, optimistic because the
  world and onboard DEM share one source): within 16 s it refutes 70–83% of wrong matches at the dunes,
  badlands, Idaho and Ozarks, 6–52% on gentler ground, 0–3% on playa, water and farmland.
- **Still open:** certified maps where fixes are rare. All remaining dev hazards are at `chandler` 254,
  `central_valley` 224, `badlands` 218 and `kelso_dunes` 186. The exam also has a gap: it should
  contain stuck matches longer than 10 s. Adding them is a scorer change, so an owner's decision.
- All of this is injected. Natural flights: 0 hazardous, 0 misleading in 51,925 outputs.

**Champion now:** `nav_system.py` = `v2+kf+adaptR+mapcert-widen+refuse`. Previous: `nav_system_v5widen.py`.
Rejected candidates kept: `nav_system_c160.py`, `nav_system_th011.py`, `nav_system_v4.py`.

## Round 4: a second matcher (`matcher_struct.py`, `frontend.py`)

**Matcher.** `matcher_v2` compares brightness; `matcher_struct` compares edge *directions* in 8 channels and
ignores brightness sign and strength, so a field that turned from dark to bright still matches. It uses the
same patch and pose, so it is a different test of the same evidence, not a second sensor. Measured on dev,
when v2 is more than 10 m off, both land on the same wrong place in 0.4–1.4% of frames on farmland and
badlands, 7% in `ozarks` and **16% on `kelso_dunes`**, because the dunes moved south since the map year and
both matchers find the moved dune.

**Fusion.** v2's own fixes are kept. A weak v2 match also counts if both matchers agree within 3 m, their
summed margins exceed 0.10, and the ground held still in **both** archive years (certificate tiles). The
threshold comes from dev sites (worst wrong agreement 0.082; held out one site at a time, badlands leaked
4 of 88 and ozarks 1 of 62 at the unpadded threshold). Fixes added at the frozen rule: see
`calibrate_fusion.py dev|test`; the only wrong ones (> 10 m) are 11 at `west_virginia`, whose map is flagged as
~8 m off, so the system is never "healthy" there.

**Why the exam stays honest.** Fusion happens before the filter, so an injected wrong match replaces the
fused fix: both matchers failing together. Shown separately, the second matcher would "catch" every
injection only because the scorer does not touch it. The locked scorer is unchanged.

**Filter changes in the same candidate.** Returning to healthy needs an agreeing earlier fix ≥ 80 m away
(no shared ground), and the VIO heading walk is 0.11 deg/sqrt(s). Both were rejected alone in round 3; the
second matcher pays for them. 80 m is shorter than the exam's ~100 m stuck match, so it does not pass by
outlasting it. Fixed from dev sites and committed (`82f478a`) before the second matcher ran on a test site.

| System | Dev avail. | Test avail. | Natural HMI / MI | Injected single, dev / test | Injected stuck, dev / test |
|---|---|---|---|---|---|
| former champion (`refuse`) | 37.5% | 45.2% | 0 / 0 | 0 / 2 | 882 / 403 |
| **`fused…confirm80`** | **38.3%** | 45.2% | 0 / 0 | 0 / **0** | **435 / 192** |

Locked rule: **PROMOTE** (improvement, +0.76 points). Stress outside the exam (dev, stuck 10 / 20 / 30 / 60 s):
817 / 1,927 / 1,917 / 3,073 → 351 / 1,120 / 1,445 / 2,682 hazardous frames. **The hole is smaller, not closed**, and
long stuck matches are still the weak point.

Costs: the best sites go from 99.7% to 95.5% available (about 8 s more to start up). `kelso_dunes` 5.7→1.0%.
`wichita`, `minnesota_lakes` and `idaho_conifer` gain nothing from agreement, because one of their two archive
years never registered.

**Attitude, not matching, limits accuracy.** Compared with where a perfect matcher would land, v2's accepted
fixes are off by a median 0.2–0.6 m on most dev sites, against ~1.6 m from the true position. The rest is the
simulated 0.5 deg attitude error, which grows with height (4–5 m per axis at 500 m). The filter does not
know this yet: its fix noise should scale with height above ground.

**Faster, identical renderer.** `render.py` skips march steps that cannot meet ground. All 150 loops
re-rendered **byte-identical** to the scored flights, in 73 min instead of ~3 h. `gauntlet.py --patch-dir` saves
the matcher's inputs, so a new matcher runs over the whole gauntlet in minutes (`run_struct.py`).

**Champion now:** `nav_system.py`, on flights fused by `frontend.py`. Flights before fusion are in
`results/gauntlet_flights/f2_patchfb/`; the previous system is `nav_system_v6refuse.py`.

## Round 5: attitude error (`attitude.py`, `rederive_flights.py`, now `nav_system.py`)

**Error budget (dev).** Median fix error is 1.2–2.2 m at ~100–160 m above ground and 4.5 m at 320 m
(`idaho_conifer`). Matching itself contributes 0.2–1.1 m; nearly all the rest is geometry: attitude,
barometer and DEM error.

**A flaw in the simulator.** `run_s0.py` draws a fresh 0.5 deg roll/pitch and 2 deg heading error every frame
(frame-to-frame correlation ~0 at most sites). Mounting angles and attitude filters drift slowly instead.
`attitude.py` replaces it by an error of the same size, half constant and half wandering over 60 s. No
re-rendering is needed, because the effect on a fix is pure geometry; the as-logged re-derivation reproduces
the locked score exactly. It assumes match quality itself does not change.

**Fix.** The filter gets four more states: persistent roll, pitch, heading and height error. How far each moves
a fix is computed onboard from attitude and height (`fix_d*` fields, no truth). Turns separate tilt from
position; what is not yet separated stays in the protection level, which therefore grows with height. On a
perfect circle a roll error is indistinguishable from VIO scale error, and the PL says so (`test_attitude.py`).
With this modelled, the map term is the certificate's measured bound instead of at least 6 m.

Chosen on dev under six error types (as logged, two persistent seeds, constant only, 6x faster, 2x larger): 0
natural HMI and MI in all six, against 27–270 HMI for the champion under the five persistent ones. Error stays
below 4.1 of the filter's own sigma for the designed error and 5.6 for the others; the PL uses 6. Committed
(`6adfd2c`) before any test site was scored.

| Same 25 sites, persistent attitude error | Dev avail. | Test avail. | Natural HMI, dev / test | Natural MI, dev / test | Injected single | Injected stuck, dev / test |
|---|---|---|---|---|---|---|
| champion (round 4) | 38.1% | 45.3% | **152** / 0 | **296** / 24 | 153 / 0 | 535 / 240 |
| candidate `fused+attitude…` | 32.0% | 39.9% | **0 / 0** | **0 / 0** | 0 / 0 | 298 / 151 |

- 95% error falls at every site where both are regularly available, e.g. `amboy` 5.0→3.0 m, `gila_bend`
  3.6→3.1 m, `rocky_mountain` 8.5→4.5 m.
- Cost: high above ground the uncertainty is too large to claim 15 m. `idaho_conifer` 79→6% (it was the
  hazardous one), `rocky_mountain` 72→40%, `kelso_mixed` 96→74% (its map bound is 6 m).
- `central_valley` and `wichita` have slightly more injected stuck hazards (104→163, 138→145).

**First verdict: rejected** by the locked rule of the time (−6.1 points of dev availability; a safety fix may
cost 1), whose exam did not fly persistent attitude error at all. So it went to the owner.

### Exam corrected, rule amended, candidate promoted (2026-12-22, owner's decision)

1. **Exam:** `results/gauntlet/` now holds the flights with the persistent attitude error (seed 0). The same
   flights with white error are in `results/gauntlet_flights/f3_fused/`.
2. **Scorer** (re-locked, `8fede849d898`): systems may also read the `fix_d*` fields. The round-3 and round-4
   champions still score exactly their locked results on their old flights.
3. **Rule** (re-locked), new path 4c: a champion with natural HMI > 0 on dev loses its title to any candidate
   with no natural HMI, no more natural MI and no more injected HMI, whatever the availability cost. All six
   verdicts from rounds 2–4 are unchanged under it.

Verdict: **PROMOTE** (unsafe champion replaced: dev natural HMI 152 → 0, natural MI 296 → 0, injected HMI
688 → 298, availability −6.1). The reverse comparison is rejected on four counts.

**Champion now:** `nav_system.py` = `fused+attitude+mapcert+refuse+confirm80`: 0 natural HMI and MI in 51,925
outputs, dev 32.0% / test 39.9%. The previous one, `nav_system_v7fused.py`, should not be flown.
**Scores on this exam are not comparable with earlier rounds**, which used the easier flights.

New flights for the exam: `gauntlet.py --patch-dir` → `run_struct.py` → `frontend.py` →
`rederive_flights.py --split all --relevel` (`--relevel` since round 6). Skipping the last step would bring
the white error back.

## Attitude spec for the hardware (`tilt_spec.py`)

Question: how accurate must the camera's attitude be? The champion's software is unchanged; only the error
size told to its filter changes, and the flights carry a persistent error of the stated real size (half
constant, half wandering over 60 s). "Tilt" is roll and pitch, 1 sigma each, of the **camera axis**: mounting,
IMU and attitude filter together. At 0.5 / 2.0 deg it reproduces the champion's locked dev score exactly.

| Tilt / heading, 1 sigma (deg) | Dev avail. | Test avail. | Natural HMI / MI, dev | Injected stuck per run, dev / test |
|---|---|---|---|---|
| 1.0 / 2.0 (one seed) | 22.2% | – | 0 / 0 | 20 / – |
| **0.5 / 2.0 (assumed today)** | 32.3% | 39.9% | 0 / 0 | 243 / 151 |
| **0.3 / 1.0** | 38.2% | 44.6% | 0 / 0 | 695 / 254 |
| 0.2 / 1.0 | 39.2% | 45.7% | 0 / 0 | 762 / 264 |
| 0.1 / 0.5 (one seed) | 40.2% | – | 0 / 1 | 884 / – |

Dev rows are three seeds unless noted; test was run once, seed 0, after the choice. Natural HMI and MI on test: 0.

**Spec: declare 0.3 deg tilt and 1.0 deg heading to the filter; build and calibrate to 0.2 deg.** Beyond that
the return is about 1 point. Told 0.3 / 1.0, three dev seeds:

| Real error (deg) | Natural HMI / MI |
|---|---|
| 0.2 / 1.0 | 0 / 0 |
| 0.5 / 1.0 and 0.5 / 1.5 | 0 / 0 |
| 0.6 / 2.0 | **1 / 18** |

Declaring 0.2 instead leaves less room: 0 / 17 with a real 0.5 / 1.0. (Told 0.2, a real 1.0 deg gives 47 / 128, one
seed.) What 0.3 deg means in hardware: 5.2 mg of accelerometer error if the IMU alone set the tilt, or 0.16 mm of
height difference across a 30 mm camera mount. 0.2 deg for the mount and 0.2 deg for the IMU and filter
combine to 0.28 deg. The accelerometer offset of the ICM-42688-P was not confirmed from TDK's own
datasheet; check it, and expect to calibrate.

Limits:
- **Better attitude makes the stuck-match hole matter more**: a tighter protection level also believes a wrong
  match sooner. Injected stuck HMI roughly triples on dev, so the promotion rule would reject this
  configuration against today's champion until that hole is closed.
- Farmland, dunes, badlands and `wichita` hardly gain; they lack fixes, not attitude. The gain is at height
  (`idaho_conifer` 6→62%, `rocky_mountain` 40→60%) and where the map bound is loose (`kelso_mixed` 74→95%).
- Persistence is an assumption about real hardware; measure it in flight logs.
- Champion and exam still assume 0.5 / 2.0. Change them only once hardware is measured.

**Next error in line is software.** With perfect attitude and a perfect matcher, fixes on steep ground are still off by up
to 11 m (`idaho_conifer`), because the image is flattened with terrain heights around the drifting prior
(21 m off). At the true position that falls to 2 m. Taking the height at the matched map point instead
(`tilt_spec.py --relevel`, a what-if) cuts dev 95% error from 3.7 to 2.6 m at 0.2 / 1.0; the spec does not change.

## Round 6: terrain height at the matched patch (`relevel.py`)

The image is flattened with DEM heights around the drifting prior, 20–35 m off. On a slope those heights are
wrong and push the fix sideways. The match itself shows where the patch really lies, so `relevel.py` looks the
heights up there and moves the fix accordingly, averaged over the patch. Onboard quantities only; no
change on flat ground. On an analytic 40% slope with a prior 31 m off, the error goes from 3.5 to 0.03 m
(`test_relevel.py`). It corrects the fix, not the image: a patch too distorted to match is still lost.

Accepted fixes on dev with attitude error removed (median / 95% / max, m): `idaho_conifer` 1.87 / 4.24 / 11.6 →
1.00 / 2.33 / 3.9; flat sites unchanged; `badlands` does not improve, so its error has another cause.

**In the exam it is nearly neutral**, because at 0.5 deg tilt error dominates: dev availability 32.0%, injected stuck
HMI dev 298 → 296, test 151 → 131, natural HMI and MI stay 0. The locked rule says **PROMOTE** as a safety fix,
but formally on those 2 outputs, which is noise. The real case for it:

- `rocky_mountain` (test, scored once after commit `c37c33f`): 95% error 4.5 → 3.5 m, worst 6.4 → 4.3 m.
- With the hardware of the attitude spec (dev, three seeds, same flights with and without):

| Tilt / heading told → real (deg) | Natural HMI / MI | 95% error (m) | Worst (m) |
|---|---|---|---|
| 0.3 / 1.0 → same | 0 / 0 → 0 / 0 | 3.35 → 2.62 | 10.1 → 7.6 |
| 0.2 / 1.0 → same | 0 / 0 → 0 / 0 | 3.78 → 2.47 | 12.7 → 8.2 |
| 0.3 / 1.0 → 0.6 / 2.0 | **1 / 18 → 0 / 0** | 4.85 → 4.49 | 15.5 → 10.3 |
| 0.2 / 1.0 → 0.5 / 1.0 | **0 / 17 → 0 / 0** | 4.83 → 4.03 | 14.8 → 9.5 |

The attitude spec stands (declare 0.3 / 1.0, build to 0.2) with more margin than stated there. Availability and the
stuck-match hazards at that spec do not change (about 690 per dev run at 0.3 / 1.0).

**Champion now:** `nav_system.py` = `fused+relevel+attitude+mapcert+refuse+confirm80` (same filter as round 5). Exam
flights are relevelled; the previous ones are in `results/gauntlet_flights/f4_attitude/`.

## Round 7: a tougher exam, and the stuck-match hole again

**Exam (owner's decision, re-locked `2f63b4b476ae`):** wrong matches stuck for 30 s and 60 s join the single-frame and
10 s ones, 610 new events over 150 loops. They come last in the random sequence, so natural, single and 10 s results are
identical to before (checked on three systems). The promotion rule is unchanged and covers every kind. Injected
sums below are not comparable with earlier rounds.

**What it showed.** Long stuck matches also fool the system on good terrain, contrary to what earlier rounds
said. On dev they get in two ways: *rejected first, let in later* (the filter grows uncertain while it refuses the match,
until its gate is wide enough for the same match), or *never contradicted* (the system was already lost; in
36 of 49 such events on sparse sites the wrong match was the first evidence it ever saw).

1. **Conflict memory** (`estimator.Conflict`). A match that agrees with rejected ones and with no accepted one stays rejected
   however wide the gate; while the latest evidence is such a suspect, the PL reaches at least to its position;
   it takes over only with 3x the independent ground, so a wrong filter can recover.
2. **Doubt** (`estimator.Skeptic`, strength 0.5). When not healthy, a run of agreeing matches must cover 2 independent patches plus
   0.5 per barren patch (80 m flown without a match) in the last 120 s.

| System, same exam | Dev avail. | Test avail. | Natural HMI / MI | Injected HMI dev: 1 / 10 s / 30 s / 60 s | Test sum | Rule |
|---|---|---|---|---|---|---|
| round 6 champion | 32.0% | 39.9% | 0 / 0 | 0 / 296 / 1,132 / 2,103 | 2,730 | – |
| + conflict memory | 32.0% | 39.9% | 0 / 0 | 0 / 132 / 701 / 1,764 | 1,824 | **PROMOTE** (safety fix, ±0) |
| + doubt | 31.0% | 38.0% | 0 / 0 | 0 / 21 / 410 / 1,127 | 1,120 | **PROMOTE** (safety fix, −0.995) |

Both were fixed from dev sites and committed before their test scoring (`5e629c4`, `a2a0c3b`). Under five other attitude-error types
on dev each step holds (conflict −22 to −28%, doubt a further −38 to −42%).

Read with care:
- **Doubt passed by 0.005 points** (limit −1.0). Under other attitude errors its dev cost is 0.9–1.2, and on test it is 1.8,
  mostly `white_sands` 56→44%. Safety fixes may each cost 1 point, so repeated ones add up.
- Not every site gains: `monument_valley` 0→47, `gila_bend` 50→112 when doubt is added (184 before both).
- **Still open:** a wrong match that is the first evidence ever, and one that starts early and outweighs the good evidence 3 to 1
  (both pinned as known limits in `test_estimator.py`).

Tried and dropped: more confirmation everywhere (costs 2.6 points per step and makes good sites *worse*, `garden_city` 0→198, because a hesitant
filter is lost more often); predicting from archive imagery how often ground will match (`matchability.py`: promises 93% at
`chandler`, flight gives 7%, because the fields changed).

**Better hardware pays now** (dev, one seed, all injected kinds summed):

| Attitude, tilt / heading | Round 6 champion | New champion |
|---|---|---|
| 0.5 / 2.0 deg | 32.0%, 3,531 | 31.0%, 1,558 |
| 0.3 / 1.0 deg | 38.1%, 5,207 | **36.3%, 2,609** |

**Champion now:** `nav_system.py` = `fused+relevel+attitude+conflict+skeptic+mapcert+refuse+confirm80`. Without doubt:
`nav_system_v10conflict.py`.

## Study: a known takeoff position (`takeoff_study.py`, dev only, nothing adopted)

The exam starts every flight at the drifting prior, told to be good to 25 m. What if the drone knows where it took off?
Same champion and scoring functions; the first row reproduces the locked dev score exactly. "Injected" is all kinds summed.

| Start position (told and real) | Assumed VIO scale / heading | Dev avail. | Natural HMI / MI | Injected |
|---|---|---|---|---|
| exam, 25 m | 3% / 2 deg (champion) | 31.0% | 0 / 0 | 1,558 |
| 3 m | 3% / 2 deg | 31.6% | 0 / 0 | 1,685 |
| 1 m | 3% / 2 deg | 35.9% | 0 / 0 | 1,643 |
| 1 m | 1% / 0.5 deg | 40.9% | 0 / 0 | 1,567 |

- **It does not close the stuck-match hole**, contrary to expectation. Without fixes the champion stays healthy for only ~53 m
  after a perfect start (1 m, no fixes at all), because it allows VIO 3% scale and 2 deg heading error. The exam's first wrong match
  comes after 20 s (~200 m) or later, when the start is already forgotten.
- **It buys availability only with a ~1 m start**, and more with VIO known to 1% / 0.5 deg.
- **A wrong takeoff position is dangerous** (two seeds): told 1 m but really 10 m gives 158 HMI and 442 MI; told 3 m but really
  10 m gives 0 / 55. Overstating VIO quality too: told 1% / 0.5 deg with a real 3% / 2 deg gives 11 / 508.
- **Another kindness of the simulator:** its VIO starts perfectly aligned with north and has exactly 1% scale error. With real errors as
  large as the champion assumes (3% / 2 deg, 1 sigma) it stays safe (0 / 0) but availability falls from 31.0% to 27.0%. Quoted
  availabilities are that much too high for such a VIO.

## Wave 1: random US sites (`swarm.py`, `swarm_report.py`; complete)

Sites drawn at random over the lower 48 states, not picked (`data/random_sites.json`); 100 more are sealed and unfetched. Round-7 champion, 195
sites flown (5 skipped, relief over 300 m), 780 flights, 35.3 h.

| Measure | Result |
|---|---|
| Hazardous outputs (natural flight) | 0; 95% bound: under 1.5% of sites, under 0.38% of flights if flights were independent |
| Misleading outputs | 121 at 2 sites: `r102` 33 (error at most 9.5 m), `r133` 88 (at most **13.2 m**, a near miss of the 15 m limit) |
| Availability per site | mean 37%, median 21%; 34% of sites at 0%, 9% above 90% (not class-averaged, so not comparable with the exam) |
| Accepted fixes more than 10 m off | 1,208 of 122,306 (1.0%), at 28 sites |
| Flights fooled by an injected match stuck 10 / 30 / 60 s | 7 / 129 / 184 of 780 |

**Where the wrong fixes come from** (`swarm_maps.py`, `which_image_is_off.py`). (First 184 sites.) 802 of them match a shift of the whole site. Of the other 204, 84 have
another flight within 30 m, and 74 of those repeat with the same offset: local distortion of an image, not random mismatches. Nearly all offsets run
east-west.

**The certified bound is exceeded by the typical fix error at 22 of 156 certified sites (14%); the 17 of the first 141 were studied.** But the simulator's "real world" is itself a NAIP
photo. With all images compared, the world is the odd one out at 8 of the 17, no image clearly at 7, too few images at 2, the map at none.
Read with care: a map that disagrees with its archive gets a larger bound, so such sites drop out of this list by
construction. So the 12% measures disagreement between photos; it does not show that the certificate is wrong, nor that it is right. **NAIP cannot serve as
truth for a 2 m map bound in woodland**; that needs surveyed ground truth or real flights with RTK.

**Blind spot of the certificate.** It takes one median over the site. At `r072`, `r111` and `r129` the archive years differ from the map locally by 4-12 m
while the certified bounds are 2.0-2.5 m. That is visible before flight, so a local bound was tried next; it did not help (see "An independent referee"). The cause is unproven; leaning trees fit
the wooded, flat `r072`, but some shifted sites are open ground.

### An independent referee: lidar (`lidar_truth.py`, `lidar_summary.py`)

**A local archive check does not work** (`local_map_check.py`, 43 sites, which over-represent the bad ones). Refusing fixes where an archive year contradicts the
certified bound locally catches 21% of the fixes beyond it with 250 m tiles and 13% with 120 m tiles; about 3 in 10 refusals are right. Dropped.

USGS 3DEP lidar (2 m intensity and height above ground) is surveyed, not photographed. It covers 98 of the 200 random sites. Each photo year is registered to it by edge
direction. At open sites all years agree with it within ~1 m; intensity and height agree with each other within 0.5 m (median; 90%: 1.7 m). 49 certified sites give a
verdict on the map (at least 10 of 25 tiles agreeing); dense woodland mostly gives none.

| Against lidar | Median | 90% | Max |
|---|---|---|---|
| Onboard map | 0.8 m | 2.7 m | 4.7 m |
| Newest photo, the simulator's "real world" | 1.0 m | 2.6 m | 4.9 m |

- **The certified bound is really exceeded at 4 of 49 sites (8%)**: `r185` 4.7 m against 3.1, `r154` 3.4 against 2.0, `r102` 3.1 against 2.4, `r184` 2.2 against 2.1.
- **Why the certificate misses them:** photo years share errors. 13 maps are more than 2 m off, and at 6 of them an archive year has the same error within 1 m, so it "confirms" the map.
- **`r133`** has no lidar: map and world photo disagree by 6.6 m and nobody can say which is off.
- **`r102`:** map 3.1 m off one way, world photo 3.0 m the other. Half of that error is the simulator's.
- **Consequences.** (1) The simulator's truth is as uncertain as its maps, so position errors of 1-3 m cannot be judged with it. (2) Lidar is available before flight, so it can check and **correct** a
  map where it exists. Neither is adopted: maps and truth are part of the locked exam.

### What a larger minimum map bound would do (`swarm_replay.py`, not adopted)

The champion replayed on all 780 random flights; the first row reproduces the campaign's misleading and injected counts exactly.

| Map bound | Availability | Hazardous / misleading | Injected 1 / 10 / 30 / 60 s |
|---|---|---|---|
| as certified (champion) | 37.5% | 0 / 121 | 0 / 64 / 3,902 / 9,913 |
| **at least 4 m** | 33.3% | 0 / **0** | 0 / 26 / 3,104 / 8,360 |
| at least 6 m (NAIP spec) | 24.8% | 0 / 0 | 0 / 5 / 1,783 / 5,212 |
| twice the certified | 28.5% | 0 / 0 | 0 / 11 / 2,013 / 5,709 |

4 m also covers the real map error at 48 of the 49 sites with lidar (`r185`: 4.7 m). On the exam's dev sites it costs 1.56 points (31.04 to 29.48%) and lowers injected
hazards from 1,558 to 1,125, natural 0 / 0. **The locked rule rejects it** (a safety fix may cost 1.0 point), so adopting it is the owner's decision.

## Candidate, not promoted: matching on strips (`seq_*.py`, `test_seq.py`)

Sums the match surfaces of both matchers over 400 m of flight before deciding, with VIO scale and heading searched. Dev only, champion's filter unchanged.

| Dev flights | Availability | Natural HMI / MI | Injected 1 / 10 / 30 / 60 s | `central_valley` | `chandler` |
|---|---|---|---|---|---|
| exam | 31.04% | 0 / 0 | 0 / 21 / 410 / 1,127 | 18% | 0% |
| with strips | **35.10%** | 0 / 0 | 0 / **33** / **461** / 1,106 | **43%** | **37%** |

The locked rule rejects it (10 s and 30 s hazards rise). 373 fixes added, 1 more than 10 m off (`ozarks`, flagged map). About 28 variants were tried. Known limits, pinned in the
test: ground that moved as one gives a confident wrong strip; along crop rows errors reach 6 m. Disclosure: while checking columns the author printed two
rows of `champaign`, a test site; nothing from it was used.

## On hold: multi-hypothesis filter (`estimator_mht.py`, `nav_system_mht.py`, `dev_mht.py`)

Unfinished work of a method agent stopped by the usage limit, kept here only so that it is not lost. Unreviewed, untested, not scored; do not use.

## S1: the closed loop (`px4/`, details in `px4/README.md`)

PX4 v1.18 flies its own simulator with GNSS off; our renderer, matchers and filter supply the position. Dev sites, persistent sensor errors, 143 flights. Every number
below was recomputed from the flight logs.

- **Pass mark met in 25 of 25 flights** (true position within 15 m for 5 min, no hazardous output): at most 4.9 m in the hold at four good sites.
- **But the hold mark is too easy:** 15 of 15 flights pass with our fixes withheld. VIO scale and heading errors do nothing in a hover. The owner therefore added the moving flight on 2026-12-23; judged by `px4/s1_mark.py`.
- **What our fixes are worth**, same seeds with and without, farthest from the commanded point:

| Good sites | With our fixes, max | Without, max |
|---|---|---|
| VIO as assumed: hold / 300 m survey | 4.9 / 4.9 m | 3.0 / 14.9 m |
| plus 0.05 m/s VIO velocity error: hold / survey | 7.1 / 6.6 m | 16.5 / 40.6 m |

- `central_valley` gets no fixes, so we add nothing there (survey up to 35.9 m with the VIO error), and the system never says healthy.
- **After a vertical climb and a pure hover the system is never healthy** (15 of 15) until the vehicle moves; about 20 s later it is, at good sites.
- **Attacks** (wrong match 30 m away, 10-60 s): 0 of 48 flights fooled when the filter had been flying before. With a hover first and the attack as motion starts, the
  round-7 filter was **captured in 10 of 10**, 32-36 wrong fixes used, 34-64 hazardous outputs each. This led to round 8.

## Round 8: remembering what could not be confirmed (`Conflict.remember`)

A hovering filter gets a correct match every frame, refuses it as "unconfirmed" (one patch of ground is not enough) and forgot it. A later wrong match then met no opposition. Now unconfirmed
matches count as evidence, and while not healthy a match that contradicts recent evidence is a suspect, which needs 3 times the independent ground to win.

| Injected hazards, all kinds | Before | After | Availability |
|---|---|---|---|
| exam, dev | 1,558 | **1,254** | 31.04 → 30.97% |
| exam, test (scored once) | 1,120 | **678** | 38.02 → 38.01% |
| 780 flights on random sites (development set) | 13,879 | **8,357** (misleading 121 → 46) | 37.5 → 37.0% |

Locked rule: **PROMOTE** (safety fix). Natural HMI and MI 0 in the exam; holds under five other attitude-error types on dev. Six variants were tried. Requiring 5 or 8 times
the ground protects the hover better (`stress_lost.py`: none captured by 30 s), but raises the exam's 60 s hazards by 10 outputs, so the rule would reject it.

**It does not close the hole that prompted it.** The same 10 closed-loop flights with the round-8 filter: again 10 of 10 captured, 403 hazardous outputs (401 before). The wrong match is rejected for
42 s, then takes over with 3 independent patches; a remembered hover counts as 1 patch, and an empty memory already counted as 1. The gain above is real, but in other situations.
**The hole is open.**

**Known limit** (pinned in `test_estimator.py`): one hover spot is outvoted once the wrong match covers three separate patches, 160 m. Slip, disclosed: the new unit test
failed when the candidate was committed and scored; the test was wrong (it flew 200 m), the candidate did not change.

**Champion now:** `nav_system.py` = `fused+relevel+attitude+conflict+memory+skeptic+mapcert+refuse+confirm80`. Previous: `nav_system_v11skeptic.py`.

### Next candidate (`nav_system_r9.py`, not promoted)

As long as no story was ever accepted, a rival needs 8 instead of 3 times the independent ground; once a trusted story is contradicted, 3 times as before, so that recovery stays fast. 780 random flights: injected
8,357 → 6,865, no kind worse, availability 37.0 → 36.9%. Exam, dev: 1,254 → 1,298, because 60 s hazards rise from 922 to 1,041 (`chandler`), so the locked rule would reject it. Not scored on test sites.
**Closed-loop proof** (`attack_lost_r9`, the 10 flights of `attack_lost`): captured 10 of 10 → **0 of 10**, hazardous outputs 401 → **0**, rightly healthy 80-82 s after the attack starts at good sites instead of 253-268 s.

On the 4 m champion (`nav_system_r10.py`): 780 random flights 6,840 → 5,546 injected (30 s 1,861 → 1,533, 60 s 4,979 → 4,013), availability 32.9 → 32.8%. Exam dev 931 → 978: 30 s 223 → 160, but 60 s 708 → 818 (`chandler`,
`kelso_dunes`), so the locked rule still rejects it. Adopting it is the owner's decision.

### The 4 m minimum map bound with the round-8 champion (not adopted)

Random sites: availability 37.0 → 32.9%, misleading 46 → 0, injected 8,357 → 6,840. Exam, dev: 30.97 → 29.48%, injected 1,254 → 931. The locked rule rejects it (cost 1.49 points, limit 1.0).

## Owner's decisions 2026-12-23

1. **No map is assumed better than 4 m** (`nav_system.MAP_BOUND_MIN_M`), adopted **against the locked rule**, which stays unchanged and says REJECT (dev availability −1.48 points, limit 1.0).

| | Before (round 8) | With 4 m minimum |
|---|---|---|
| 780 random flights: misleading / injected hazards | 46 / 8,357 | **0** / 6,840 |
| Exam dev: availability / injected | 30.97% / 1,254 | 29.48% / 931 |
| Exam test (scored once): availability / injected | 38.01% / 678 | 34.92% / 482 |

   **Champion now:** `nav_system.py` = `fused+relevel+attitude+conflict+memory+skeptic+mapcert4+refuse+confirm80`. Previous: `nav_system_v12memory.py`.
2. **S1 needs a moving flight with worse odometry** (requirements table above), because the hold can be passed without our navigation. Flown 2026-12-23: **FAIL, 19 of 20** (last section).
3. **The hover fix** (`unproven_ratio=8`): as long as the filter has never trusted a story, a rival needs 8 instead of 3 times the independent ground. Adopted **against the locked rule**, which stays unchanged
   and says REJECT (exam dev, 60 s hazards 708 → 818).

| | Before (4 m champion) | With the hover fix |
|---|---|---|
| Closed loop, hover then a wrong match, 10 flights | 10 captured (older filter, 401 hazardous outputs) | **0** captured, 0 hazardous (flown without the 4 m minimum) |
| 780 random flights: injected hazards / availability | 6,840 / 32.9% | **5,546** / 32.8% |
| Exam dev: injected, by 10 / 30 / 60 s | 0 / 223 / 708 = 931 | 0 / 160 / 818 = 978 |
| Exam test (scored once) | 0 / 164 / 318 = 482 | 0 / 152 / 326 = 478, i.e. neutral |

   Natural hazardous and misleading outputs stay 0; exam availability does not change. **New limit** (pinned in `test_estimator.py`): after a hover, a wrong match still wins once it covers 8 separate patches, 560 m.
   To do: re-fly the 10 closed-loop flights with this exact champion. The S1 moving flights of 2026-12-23 used the previous one (`nav_system_v13map4.py`).

   **Champion until round 11:** `fused+relevel+attitude+conflict+memory+unproven8+skeptic+mapcert4+refuse+confirm80`, now `nav_system_v14hover.py`.
   **Biggest open hole:** a wrong fix that creeps away slowly is followed while healthy (51 of 60 dev flights at 0.3 m/s for 2 min); see `../research/LOG.md`.

## Exam: slow creeps added (owner's decision 2026-12-23, re-locked `fb386b272852`)

Until now every injected wrong fix **jumped** and stayed put, so the exam could not see that the filter follows one that creeps away slowly (independent code review, finding 1; confirmed on dev logs). Three kinds
are new: confident wrong fixes that start at the truth and move away in a random direction, one per loop, placed so that they fit. Chosen before any fix for them existed. They come last in the
random sequence: natural results and all earlier kinds are identical to before, checked on three systems. The promotion rule is unchanged and covers every kind, so **injected sums are not comparable with
earlier rounds**.

| Hazardous outputs | 18 m in 60 s (150 loops) | 36 m in 120 s (125 loops; the rest are too short) | 30 m in 30 s (150 loops) |
|---|---|---|---|
| Champion, dev | 992 | 5,214 | 824 |
| Champion, test | 922 | 5,202 | 1,124 |
| Round 8, dev / test | 1,198 / 1,051 | 5,507 / 5,476 | 913 / 1,331 |

Baseline for the next candidate: `results/gauntlet/score_creepexam_champion.json`, injected sum dev 8,008 / test 7,726. It happens at 18 of 25 sites, the good ones included.

## S1 moving flight: FAIL, 19 of 20 (2026-12-23)

4 sites x 5 seeds, VIO with 0.05 m/s extra velocity error, each flown with and without our fixes (`px4/s1_mark.py`; recounted from the raw logs). Flown with `nav_system_v13map4`, i.e. without the hover fix.

| | With our fixes | Without |
|---|---|---|
| Flights within 15 m, hold and survey | **19 of 20** (the mark needs all 20) | 0 of 20 |
| Farthest from the commanded point in the survey | 4.1-7.2 m in the 19; **17.8 m** in `garden_city` seed 4 | 26.2-43.0 m |
| Hazardous / misleading outputs | 0 / 0 of 31,080 | 0 hazardous |

All 20 control flights leave 15 m, so all 20 count: this mark can be failed, unlike the first one.

**The failure:** in the first minute the ground gave almost no distinct match, so the drone reached the hover before any position was confirmed. Confirmation needs several separate patches of ground, and a hovering
camera sees one. The filter therefore refused five minutes of fixes that were right to 0.4-2.3 m (median per 20 s; "unconfirmed") while the VIO drifted 25 m. It never called itself healthy, and recovered about 50 s after the
survey began. The hover fix is not aimed at this: it makes a rival story harder to accept, not a first position easier. Two ways out:
1. Fly a small loop until the position is confirmed, before any hover. The filter stays as strict as it is. **Built, and on by default in the PX4 chain since 2026-12-26 (owner's decision); `--no-confirm` switches it off. The version frozen for the Indian test does not have it.**
2. Let a hover count one fix as limited evidence. This weakens the guard that stops a wrong match in a hover, so it needs the `attack_lost` flights again.

## Strips on random terrain (swarm wave 2, 2026-12-23): +7.5 points, not promoted yet

163 random development sites with a certified map, 652 flights, each scored with and without strips on the same images (`swarm_strips.py`, `strips_report.py`). Flown with `nav_system_v13map4`; the attacks are the
jumps only, not the creeps. All 652 flights reproduce wave 1 exactly.

| | Available | Sites at 0% | Natural hazardous / misleading | Worst error while healthy | Injected 1 / 10 / 30 / 60 s |
|---|---|---|---|---|---|
| Without strips | 39.3% | 36 | 0 / 0 | 12.3 m | 0 / 0 / 1,861 / 4,979 |
| With strips | **46.8%** | 26 | 0 / 0 | 11.3 m | 0 / 13 / 2,076 / 4,892 |

Per site: +7.5 points of availability (95% +5.8 to +9.4), no site worse; injected hazards unchanged (+0.9 per site, 95% -2.1 to +3.9). On the dev sites the locked rule had rejected strips. Next: score them with the current
champion on the exam with creeps, after the creep hole is closed.

**Why 37 of 49 strip fixes at `r194` are over 10 m "wrong":** the simulator's own ground photo is the odd one out there, 11.5 m from three archive photos that agree within 2.2 m. The same shift is in every ordinary
fix. At 11 of 155 random sites all flights share a shift above our allowance (max of 4 m and the certified bound), mostly over woods; at `r198` it is the **map** that is off (7 m). No hazardous output came of it, partly
because the filter is rarely healthy there. Queue: a stricter certificate over woods.

## Round 11: anchors against creeping wrong matches (`estimator.Anchors`, 2026-12-23) — promoted by the locked rule (4b)

A wrong match that creeps away looks right one frame at a time: each step is small, and position, heading and scale give way. So the filter keeps
copies of itself that stopped listening to fixes 10-60 s ago and fly on by odometry alone. If the filter has moved away from a copy by more than both
covariances and a 0.05 m/s VIO velocity error (S1's spec) allow, the fixes since then are disowned: back to the copy, "not healthy", and the
disowned story needs 15 independent patches (1.2 km) to come back.

| Injected hazardous outputs | Former champion | Round 11 | Available, before -> after |
|---|---|---|---|
| Exam dev, 12 sites | 8,008 | **3,057** | 29.48 -> 29.48% |
| Exam test, 13 sites, scored once | 7,726 | **2,080** | 34.9 -> 34.9% |
| 780 random development flights | 78,514 | **18,127** | 32.8 -> 32.0% |
| `stress_ramp.py`, 60 dev flights, every frame wrong | 9,227 | 1,827 | |
| `stress_ramp.py`, only frames that had a fix | 5,207 | 282 | |
| `stress_lost.py`, hover then wrong match | 6,801 | 6,801 | |

Natural hazardous and misleading outputs: 0 before and after, everywhere. The fast creep (30 m in 30 s) is gone on the exam (824 and 1,124 -> 0).

**How it was chosen.** 14 variants on dev and the random flights, none on test sites; taken was the one with the fewest hazards for at most 1 point
of availability. On the random flights 16 of 652 raise a false alarm, which is where the 0.8 points go. Putting the distance to the copies into the
protection level (solution separation) removes more, but costs 7 points at the least.

**What it does not solve.**
- **A creep that starts before anything is trusted** is most of what is left. It looks like the 2 degree heading error the VIO may have, until the vehicle
  has turned. A start with VIO already aligned to GNSS would shrink this.
- **Hover, then a wrong match** is unchanged: nothing is trusted yet there either.
- 10-12 m creeps stay misleading (error above the protection level, below 15 m), as before.

**Found on the way: the filter has no state for a VIO velocity error.** With correct fixes only, synthetic flights with a 5 min hover: fine at the 0.05 m/s of our
spec, misleading from 0.12 m/s, hazardous at 0.2 m/s, because it trusts the VIO too much and lags behind the fixes. The anchors turn that into
"not healthy" (from 0.07-0.1 m/s on). Safe, but unavailable; a proper fix is a velocity state. In the queue.

**Closed loop: passed** (table below). Marks, set before the first of these flights: `creep` (this champion) gives no hazardous output in the 12 flights where the creep
starts in the hold or the survey; `creep_v14` (former champion, same flights) must give some, or the attack is harmless and proves nothing. The 4 flights where
the creep starts with the confirming loop show the known limit; they are reported, not judged.

| 16 flights in PX4, creep of 36 m in 120 s or 30 m in 30 s | Former champion (`creep_v14`) | This champion (`creep`) |
|---|---|---|
| Hazardous outputs, 12 judged flights | 630 | **0** |
| Hazardous outputs, 4 flights where the creep starts with the confirming loop | 56 | 0 |
| Misleading outputs, all 16 | 1,311 | 65 (all in two of those 4) |
| Wrong matches used | 2,369 of 2,935 | 817 of 3,120 |
| Farthest from the commanded point | 44.2 m | 14.5 m |

The alarm comes 7 to 55 s after the creep starts. Weak point: after a creep in the hover or a fast one, the filter stays "not healthy" for the rest of the flight. That is safe, but it needs a way back.

## VIO velocity error: the filter alone cannot solve it (2026-12-23)

A constant VIO velocity error of 0.2 m/s halves the availability on moving flights and ruins a long hover. Letting the filter estimate it failed the marks in all 15 variants: it then also absorbs creeping wrong matches
(`results/velocity_state/README.md`). The champion does handle VIO **scale** errors, which real systems have: at 2, 4 and 6 % of distance 0 hazardous and 0 misleading outputs on 220 flights, 7 to 9 points less available at 6 %.

**Ground lock** (`px4/ground_lock.py`, **on by default since 2026-12-23, owner's decision after S1**, `--no-lock` turns it off; marks in `results/ground_lock/PASS_MARKS.md`). In a hover the camera is matched against our own stored image, so no map match can mislead it. Tilt errors are told from movement
by how they distort the picture. Offline, 5 min hovers on the 12 dev sites with a VIO error of 0.2 m/s (60 m of drift), four variants tried on the way:

| Mark | Limit | Result |
|---|---|---|
| 1, true attitude | 99.9 % under 1 m, none over 2 m | **missed**: 98.6 % under 1 m, worst 1.18 m. All misses at `idaho_conifer`, steep ground seen from 330 m above; the other sites stay under 0.7 m |
| 2, simulated attitude errors | 95 % under 2 m, none over 5 m | met: all under 1.1 m |
| 3, unrelated images and bare ground | none over 5 m wrong | met: none accepted in 2,028 pairs; no lock at all on `black_rock_playa`, `chandler`, `kelso_dunes` |

Closed loop in PX4 (sets `lock_bias20`, `lock_bias20_off`, `lock_creep`, `lock_s1`; only flights without a frame gap over 2.5 s count):

| Mark | Limit | Result |
|---|---|---|
| 4, VIO error 0.2 m/s | 0 hazardous, 0 misleading, never over 15 m from the commanded point; hover healthy as often as without, over 90 % where there are matches | **missed**: 0 hazardous, but 1,007 misleading, and 2 of 10 flights stopped 100 m away, both at `central_valley`. The other 8: 0 misleading, at most 5.6 m away, hover and survey 100 % healthy. Without the lock all 10 were stopped at 100 m, hover healthy 15 to 39 % |
| 5, creep in the hover | 0 hazardous, alarm at most 5 s later | met: 0 hazardous, 0 misleading, alarm 0.5 to 3 s earlier than without |
| 6, VIO error 0.05 m/s | not worse than without | met, 20 pairs with the same sites and seeds: over 15 m from the commanded point 10 flights -> 0 (worst 27.3 m -> 4.8 m), healthy in the survey 53 % -> 99 %, false alarms in 11 flights -> 0, hover 100 % healthy both ways, 0 hazardous and 0 misleading both ways. 4 flights had a hole of 37 s in their frames, were invalid by the rule set before (`lock_s1_invalid`) and were flown again |
| 7, lock off | as before | met: the online filter is bit-identical (20,770 frames); 7 logged flights replay to 0.06 mm (the log is float32) |

**Why `central_valley` failed.** Not one map match was used in the whole flight (farmland, matches not distinct), so the filter was never healthy. The lock worked: in the hover our estimate stood still. But PX4 never hears of it: it steers on VIO's
raw velocity and gets a position from us only while we are healthy. So it drifted with VIO's 0.2 m/s, 66 m in the confirming loop and 34 m more in the hover. Next step: give PX4 the corrected velocity, and measure VIO's error in a hover *before* the confirming loop.

## Two weaknesses of the champion that the exam cannot see (2026-12-23)

The exam has no hover. 163 flights at 163 random sites (`results/closed_loop/random_sites`, swarm wave 2, VIO error 0.05 m/s as in S1) and the 20 S1 flights again with the present champion (`s1_confirm`) show:

**1. The anchors (round 11) raise false alarms after a hover, and that costs S1.** Same sites, seeds and VIO error: the former champion passed 19 of 20 S1 flights (`s1_moving`), this one leaves 15 m in 10 of 20 (`s1_confirm`). No match was attacked, and the
matches before each alarm were right (median 0.7 to 2.1 m). In the hover the filter explains VIO's velocity error as scale or heading; that is wrong as soon as the vehicle moves, and the anchors take the contradiction for an attack. Replayed on identical inputs:

| Healthy in the survey | This champion | Without anchors (`nav_system_v14hover`) |
|---|---|---|
| 20 S1 flights | 53 % | 99 % |
| 163 random sites | 25 % | 53 % |
| Hazardous outputs, random sites | 469 at 7 sites | 469 at the same 7 sites |

The anchors remain what stops creeping wrong matches (630 hazardous outputs to 0 in PX4, above). They stay until there is something better, but S1 is **not** met with them alone. With the ground lock all 20 flights stay within 4.8 m (mark 6 above); **S1's moving flight, judged with its control flights** (`s1_mark.py`; `s1_confirm_control`: the same 20 without our fixes all leave 15 m, 29 to 48 m): this champion alone 10 of 20, **fail**; with the ground lock 20 of 20, pass. With the PX4 fix and round 12 (`drift_s1`) again 20 of 20, see "Both fixes"; the lock is on by default since then.

**Not only after a hover** (found 2026-12-23, 17:00 UTC, with `sim/s0/ext/height_ceiling.py`): a survey of 8 legs of 3 km at 100 m with a perfect match in EVERY frame and VIO's 0.05 m/s gives 7 false alarms in 3 flights of 46 min; after each the filter coasts, up to 44 m off (never hazardous).
Available 91 %, without the anchors 99.7 % and at most 5.1 m off. The filter takes the velocity error for heading or scale on one leg, and it is wrong on the way back.

**2. Without matches the protection level grows too slowly.** 51 of the 53 hazardous outputs at the first 122 sites come more than 60 s after the last match used: the error then grows by the VIO's 0.05 m/s, the protection level by about 0.01 m/s, so after some 4 minutes
the filter is wrong by over 15 m and still "healthy". The other 2 (`r169`) come from matches that agree with each other and are all 14.6 m wrong. All 163 sites are flown now: hazardous at 7 (4.3 %, 95 % interval 2.1 to 8.6 %), misleading at 25 (15 %), never healthy in the hover at 52 (32 %). No flight was lost,
but 122 went more than 15 m from the commanded point at some time.

## Both fixes (2026-12-23, marks in `results/vio_drift/PASS_MARKS.md`, written before any code)

**Fix B, the protection level: round 12, `nav_system_r12.py`.** Since the last match used the protection level also grows by the VIO's specified velocity error, 0.05 m/s (S1's number, not tuned; not while the ground lock holds). Position, matches used and alarms stay bit-identical, the level is never lower.
Two forms were tried: the exact effect of a constant velocity error on the estimate, carried through every prediction and update (`pl_vio_mps`), and simply 0.05 m/s times the time since the last match used (`pl_vio_age_mps`).

| Mark | Limit | Today | Exact form | Simple form |
|---|---|---|---|---|
| B1, same estimate, level never lower | every output | | met | met |
| B2, 140 random sites | 0 hazardous but for `r169` | 53 at 4 sites | met: 0 | met: 2, both `r169` |
| B3, the 23 sites flown after the choice of the form | 0 hazardous | 416 at 3 sites | met: 0 | met: 0 |
| B4, exam dev, locked rule, at most 1.0 point less | promoted | 29.48 % | 28.66 % (not scored with the locked exam) | **promoted**: 29.44 %, injected hazardous 3,057 -> 2,996 |
| B5, 780 random development flights | at most 1.0 point less | 31.98 % | **missed**: 30.07 % | met: 31.80 % |
| B6, S1 flights with the ground lock, replayed | at most 1 point less | survey 99.1 % | met: 98.5 % | met: 98.7 % |

So the simple form is the candidate. Exam test split, scored once, for the record: availability 34.86 -> 34.62 %, 0 hazardous natural. Its price is honest: misleading outputs (error over the level, not yet over 15 m) fall at the 163 sites from 3,221 at 25 sites to 814 at 8, not to 0. After a hover with matches the
filter has taken part of the VIO error for heading or scale, and only the exact form shows that (4 left, at 1 site). The ground lock removes most of the cause (emulated on the first 122 sites: 2,064 -> 140). B2 and B3 are replays of logged flights: a filter that is healthy less often would have sent PX4 fewer positions.

**Fix A, PX4 steers on the ground lock** (`flight.follow`): in the hover the velocity sent to PX4 is corrected so that its sum follows the lock; while moving, the error measured so far is taken off; if the filter is not healthy when the hover is due, that error is measured in a hover before the confirming loop.
All 44 flights flown with round 12, judged by `px4/drift_report.py`, written before the flights:

| Mark | Limit | Result |
|---|---|---|
| A1, lock off | bit-identical | met: 18,000 velocity messages (`results/vio_drift/check_a1.py`) |
| A2, VIO error 0.2 m/s, the 10 flights of mark 4 | 0 / 0, within 15 m, hover healthy over 90 % where there are matches | met: 0 / 0, at most 14.1 m (`central_valley`, was stopped at 100 m), the 4 other sites at most 4.5 m, hover 100 % |
| A3, seeds not used while building | as A2 | met: 0 / 0, at most 9.3 m, hover 100 % |
| A4, creep in the hover | 0 hazardous, alarm at most 5 s later | met: 0 / 0, alarm 0.5 to 4 s earlier |
| A5 and B6, S1 at 0.05 m/s | 20 of 20 within 15 m, 0 / 0, healthy at most 1 point less | met: **20 of 20, at most 4.6 m**, 0 / 0, hover 100 %, survey 99.1 % as before |

**Decided 2026-12-23.** Round 12 is the champion by the locked rule (`nav_system.py`; before: `nav_system_v15anchors.py`; its exam score: `score_r12_coast.json`). The ground lock is on by default (owner: "Turn the ground lock on if S1 passes"). Older sets are pinned to "off" so that they can be flown again as they were.
Known limits: the lock's offline mark 1 stays missed (steep ground at `idaho_conifer`, worst 1.18 m, 98.6 % under 1 m); simulated ground never moves (wind in crops, traffic, water are not tested); at `central_valley` 14.1 m is close to the limit, because heading and scale errors remain while moving without matches; the confirming loop is still off by default.

## Anchors: six ways to stop the false alarms, none adopted (2026-12-23, marks and all results in `results/anchors/PASS_MARKS.md`)

**Cause.** There are two, not one as written above. After a hover it is VIO's constant velocity error. On long surveys it is the slow wander of VIO's heading and scale (without the wander no alarm in 6 surveys, with it 19; the velocity error does nothing there), and a limit at the 95 % point of chi-square.

**Tried** (off by default, `estimator.py`: `anchor_exact`, `anchor_wander`, `anchor_doubt`): the exact effect of these errors as the allowance, a limit set from the false alarm rate, and a middle step in which the filter doubts (level up, position kept) instead of going back.
All of the last four remove the false alarms, and the share of healthy output in the survey at 140 random sites doubles for the three replayed there (26 to 54 %). The price: at the same sites the hazardous outputs under creeping wrong matches also double (1,194 to 2,503 in the best case), and in the exam they rise by 2 to 135 % (2,996 to between 3,043 and 7,047). The locked rule says no. **Round 12 stays.**

**Why there is no free way.** At 10 m/s a match that creeps at 0.3 m/s looks like a heading error of 1.7 deg or a scale error of 3 %, two sigma of S1's VIO. Only a better VIO, or knowing its real errors better, makes the two easier to tell apart. That needs recorded flights.

**What helps: the ground lock,** which removes the velocity error itself. 40 flights with round 12 and the lock (9.1 h, 5 dev sites): no false alarm; without the lock 12 in 4.3 h. Then 24 random sites that ALL had a false alarm without the lock, flown again with the same seeds and wind (`random_sites_lock`, marks D1 to D3, all met): a false alarm in 1 of 24, healthy in the survey 22.5 -> 93.3 %, 0 hazardous, 0 misleading (170 without), at most 8.8 m from the commanded point (32.7 m without; 18 of 24 were over 15 m).
Chosen because they had an alarm, so an average site gains less. **Still open:** long legs at 10 m/s, about 3.5 false alarms per hour in replay (0.1 at 4 m/s).

## Replay of real recorded flights: the adapter (2026-12-23, `sim/s0/ext/`, marks in `sim/s0/ext/MARKS.md`)

No real data yet. The adapter gives the unchanged champion recorded pictures with the camera's own intrinsics, any mounting, and lengths scaled with the height. Round trip: `amboy` loop 0, written to disk, read back and replayed, gives the exam flight again to 0.0 mm (360 frames, 0 hazardous, 0 misleading both ways). Marks B1 to B11 met;
B8 (lens) proved too weak, it is also met without undistortion, so a test with dots was added (0.023 px, 9.4 px without). The loaders for UAV-VisLoc and Leaving the City are written from public documentation only and refuse to run until their open fields are confirmed.

**What height alone does** (`results/ext/height_ceiling.md`): with S1's attitude error (0.5 deg) a perfect match in every frame gives 91 % availability at 100 m, 32 % at 200 m, 4 % at 300 m and none at 466 m, because the tilt error moves a match by 4.1 m there and the protection level is 6 sigma. So UAV-VisLoc's flight 03 (466 m) can test the matcher,
not whether outputs are safe: zero hazardous outputs would count as "not shown". Under 15 m at that height needs the tilt known to about 0.2 deg. The filter's 6 m within which two matches agree does not scale with height either; scaling it is a replay setting, off by default.

## A real VIO on a recorded flight (2026-12-24, plan and all runs in `results/ext/VIO_STUDY.md`)

OpenVINS (separate program) on three six-minute stretches of the Leaving the City development flight (Schleiss et al., ECCV 2026, CC BY 4.0), 48.5 km. With its real errors the champion raises 2.7 false alarms per hour (87.9 % available), with our simulated VIO 2.5 (91.2 %), without VIO error 0 (97.5 %); 0 hazardous. So the false alarms on long fast legs are real, and our simulated VIO is about right in size: real 0.45 deg and 1.20 % over 60 s, simulated 0.94 and 0.94, the filter assumes 0.85 and 0.77.
Use VIO's velocity, not its position output (10.3 alarms per hour). Limits: one flight, three alarm events, matches simulated, a better IMU than a small drone's.

## Matching at changing heights, first offline step (2026-12-23, `sim/s0/height*.py`, marks in `results/height/PASS_MARKS.md`, all tables in `results/height/h1.md`)

3 dev sites, 2 loops, 50 to 400 m above ground, filter `nav_system_r12`. Today's front end (80 m patch, falls back to 70, 60, 50 m) against a patch that follows the camera's footprint (30 to 160 m, coarser map levels from 274 m). Five footprint rules tried, all named beforehand; the choice was made on loop 0.

| Height | Frames with a fix, today -> footprint | Median fix error, footprint (limit) | A perfect match | Available, today -> footprint |
|---|---|---|---|---|
| 50 m | 3 -> 88 % | 1.1 m (1.5) | 1.1 m | 0 -> 88 % |
| 75 m | 93 -> 93 % | 1.5 m (1.75) | 1.5 m | 89 -> 89 % |
| 100 m | 95 -> 94 % | 1.9 m (2.0) | 1.9 m | 85 -> 84 % |
| 150 m | 95 -> 98 % | **2.7 m** (2.5) | 2.7 m | 71 -> 71 % |
| 250 m | 96 -> 90 % | **4.2 m** (3.5) | 4.2 m | 29 -> 23 % |
| 400 m | 95 -> 93 % | **6.8 m** (5.0) | 6.8 m | 0 -> 0 % |

0 hazardous and 0 misleading in every band, no fix on the wrong place with the footprint patch. **The mark on the median error is missed from 150 m up**, and no matcher can meet it: a perfect match with the same attitude error is just as far off. Higher flight needs a better known attitude, not a bigger patch.
**Not adopted as it is.** It gains only at 50 m, and with a wrong match held for 60 s it gives 13 hazardous outputs at 250 m and 3 at 400 m where today's gives none (perhaps because the filter counts ground 80 m apart as independent, which is false for bigger patches; not tested).
Next: only add patches of 30 to 50 m below today's, keep 80 m above; and the height faults (H4: a baro step and a baro drift), not flown yet. Limits: 6 draws of the attitude error, loops shrunk to 0.7 and ground mirrored beyond the 1 km window, no trees or buildings.

## Results from the evening of 2026-12-24 and the night to the 25th (marks were always written and committed before the first run)

| What | Verdict | In short | Where |
|---|---|---|---|
| Round 17 live in PX4 | V1 to V4 met | 8 flights without attack 0 / 0; under a creep 4 hazardous outputs instead of 53 | `results/live17/` |
| Start as evidence, third try, live | **missed** (2 of 4) | wrong match 30 m off for 225 s: 945 -> 0; 20 m off for 300 s still fools 6 of 8 flights | `results/live18/` |
| Letting old stories age | **missed**, closed | German pictures 28.0 -> 32.6 % trusted (mark 35 %) | `results/stories/` |
| Second opinion on refused matches | **missed**, closed | random US sites +3.5 points, but 54 misleading outputs in one flight | `results/second_opinion/` |
| Coverage rule (predict trusted time) | **missed** | Veraval 49.2 points off: no predictions for Indian tiles | `results/coverage/` |
| The second way on real drone photos, Germany and Ohio (used before for other tests), with the repaired rule | R1 to R5 met | matches it took alone: Germany 8 of 136 over 10 m off (largest 14.7), none at a wrong place; Ohio 0 of 360; trusted 6.3 -> 45.0 % and 4.2 -> 57.0 %; one flight and one small site, no rate | `results/second_door/REAL_MARKS.md`, `PASS_MARKS.md` |
| 76 real drone photos, Ohio | O1 to O5 met | 478 matches accepted, 0 over 10 m wrong, median 0.43 m; one small site, no proof of a rate | `results/ohio/` |
| Odometry lost, input to the filter | 5 of 6 met, **one missed** | told of the loss: 0 / 0 in 4,404 runs (round 12 today: 14,983 hazardous); worse than today only if a wrong match begins at the same moment in gusts (180 against 144). The owner decides | `results/lost/` |
| Odometry lost, what PX4 does | L1 to L7 met | see below | `results/vio_loss/` |
| Odometry lost in flight, the whole chain in PX4 | first try four of seven marks missed, second try eight of nine met, F9 missed | 0 hazardous, 0 misleading in 48 told flights; back after 15 s without odometry in 8 of 8, 10 m of height lost | `results/vio_loss/FLIGHT_MARKS.md` |
| Obstacle layer | V0 to V7 met | see below | `avoid/` |
| Repeating ground | P1, P2, Q0, Q1 met, **P3, P4 missed** | with the true place outside the search window, one town's housing blocks are mistaken for each other (0.083 % of windows over all sites); a filter told of the lost odometry stays at 0 / 0 in 1,800 runs, untold 736 hazardous, most of them without any wrong match | `results/next_plot/` |
| Drag as a second source of motion | D2 met, **D1, D3 missed** | see below | `results/airspeed/` |

**Open hole:** a wrong match about 20 m off that rides along for minutes still fools every version.

### Obstacle layer (`avoid/`, simulation only)

Works on the depth camera alone: a velocity is allowed only if flying it until the next decision and then braking stays in space that recent pictures showed to be free. It changes the velocity command only and knows no position, so it goes on working when navigation is lost. Judged once on worlds it had never seen: 0 collisions in 1,000 (832 without the layer), 0 in 300 with the odometry lost for 10 s, 0 in 300 without a picture for 2 s; 99 % of decisions within 17.2 ms on one core. **Weak spot:** without odometry one flight passed a post at 6 mm. **With PX4 flying (2026-12-25, all five marks met at the first try, `avoid/PX4_MARKS.md`):** 0 collisions in 300 new worlds and in 100 more without a picture for 2 s, 81 of 100 without the layer; least room 0.08 m. Wires the camera never sees are hit in 17 of 100 worlds; where the camera shows some of their points, lines are now looked for among the single readings (`avoid/wires.py`, first try, all six marks met, `avoid/WIRES_MARKS.md`): shown to 30 % 0 of 100 instead of 6, to 10 % 14 of 300 instead of 28, to 3 % hardly better. **Moving things (`avoid/moving.py`, second try, all six marks met, `avoid/MOVING_MARKS.md`):** hit in 6 of 300 new worlds, 61 without the new part; where nothing moves the commands stay the same to the last bit. In most of the six there would have been room. **The same with PX4 flying (2026-12-26, `avoid/quick.py`, first judged try, all five marks met, `avoid/PX4_MOVING_MARKS.md`):** hit in 5 of 300 new worlds (1.7 %, 95 % range 0.5 to 3.8 %) and in 0 of 100 where nothing moves; in the 100 worlds flown with both, 1 hit instead of 19. It speeds up gently and flies no faster than 5 m/s while something moves. What comes out from behind a building less than about a second before is beyond this drone. **Wires and moving things in one world, PX4 flying, never faster than 5 m/s (`--layer low`, first judged try, all five marks met, `avoid/PX4_BOTH_MARKS.md`):** 1 hit in 200 new worlds, 1 in 100 with wires alone, today's layer 17 in 100; the camera has to show 30 % of a wire's points. **Not shown:** things that turn or hunt the drone, wires the camera never shows, weather on the camera, a real drone.

### Odometry lost: what PX4 does by itself (30 flights in its simulator)

Told of the loss, PX4 leaves position holding within 2.6 s (setting `EKF2_NOAID_TOUT` 2 s) and lands, drifting with the wind. Not told, it follows a velocity that is running away, 44 m in 30 s, without a warning. The first setting tried, 1 s, met its marks but started a landing at every short gap as soon as no map fixes came in; the first test had hidden this. A second source of motion from the drone's own air drag was tested and did not pass: 60 s after the loss the velocity is off by 0.64 / 1.27 / 1.75 m/s at 3 / 6 / 9 m/s of wind, 1.0 was asked (`results/airspeed/`).

## Indian ground and weather, 2026-12-25 (simulation over satellite photos, no flight in India)

"Contains Satellogic EarthView data, CC BY 4.0." Marks written and committed before each run; 15 m is the safety limit (hazardous: more than 15 m off while less is promised; misleading: further off than promised).
**No flight in the table was hazardous, and none misleading except in the row marked "map 5 to 8 m off"** (none of them under an attack; lost odometry was reported to the filter).

| What | Flights | Trusted | Where |
|---|---|---|---|
| Everything at once (wind, light, haze, water, drops, delay, sensor errors, odometry losses), matcher follows the filter: calm / day / hard | 68 / 68 / 68 | 43.1 / 30.0 / 4.7 % | `results/india_real/` |
| The same with the second way in, open where the map does not repeat itself (**in use since 2026-12-28 by the owner's decision, with three marks missed:** 0.107 % of its matches over 10 m off by day where 0.1 % was asked, 0.335 % over the 13 areas, and more dangerous outputs under attack in hard weather, 1,922 instead of 1,663), round 17: day / hard | 68 / 68 | **47.2** / **7.0** % | `results/second_door/` |
| Height 100 / 150 / 200 / 300 / 400 m, tilt known to 0.2 deg | 380 | 60.5 / 53.6 / 54.3 / 49.2 / 37.4 % | `results/india_sets/` |
| The same, tilt known to 0.5 deg: above 100 m the tilt error decides, not the matcher | the same | 49.5 / 23.9 / 12.1 / 3.1 / 0.1 % | the same |
| One hour over the 21 km corridor, 100 m / 200 m (tilt 0.5 deg) | 12 / 12 | 15.9 / 0.05 % | `results/long_india/` |
| Fog at Veraval, view 1 / 0.5 / 0.3 / 0.2 km (clear 40.5 %) | 48 each | 39.9 / 32.4 / 7.4 / 0 % | `results/weather/` |
| Water on 5 / 15 / 30 % of the ground | 48 each | 36.7 / 26.7 / 14.8 % | the same |
| Drops on 5 / 15 / 30 / 55 % of the lens | 48 each | 39.9 / 37.4 / 33.2 / 19.8 % | the same |
| Gusts up to 6 / 12 m/s with vibration | 48 each | 42.1 / 31.6 % | the same |
| 13 wide areas from Rayalaseema to Hanle, second photo made from the first, everything at once: from 77 % (Phalodi) to 0 % (Hanle) | 52 | 43.6 % | `results/india_wide/PASS_MARKS.md`, end |
| Phalodi, real photos of three satellites within an hour | 36 | 52.8 % | the same (first flights withdrawn, these are the second) |
| Six one-date areas (second photo made from the first), clear weather: from 90 % in the Terai to 3 % in the Himalaya | 72 | 58.2 % | `results/india_sets/onedate/` |
| **Final, five blocks never seen before, one run:** everything at once, day / hard, version in use then (second way shut) | 20 / 20 | **59.5 / 8.7 %** | `results/india_sets/FINAL_RESULT.md` |
| Final, the same with the second way: safe, but 1.07 times the trusted time at day where 1.2 was the mark; with the mirrored rule, not flown again (finals are flown once) | 20 / 20 | 63.9 / 13.6 % | the same |
| 13 areas from Ladakh to Rayalaseema, everything at once (day), round 17, without / with the second way: second way alone 11 of 3,280 matches over 10 m off (0.335 %, all in one flight at Phalodi) where 0.1 % was the mark: missed | 88 / 88 | 47.3 / 55.8 % | `results/india_wide/`, `results/second_door/` |
| Final, forest hills, 100 m, tilt 0.2 deg: map within 4 m | 12 | 90.6 % | the same |
| Final, the same with the map 5 to 8 m off: **654 misleading outputs**, none hazardous | 24 | 59.8 % | the same |

**The biggest weakness:** a flight that has drifted more than 60 m from its true place does not come back. It knows that it is lost. Half of the time in the hour-long flights, 27 % of the pictures in the hard level.
**Lost odometry** (in use since this morning): the filter has to be told. Not told, the hour-long flights gave up to 2,450 misleading outputs per kind of fault; told, none.
**Maps:** photos of three satellites taken within an hour at Phalodi lie 1.8 to 15.7 m apart. Every map photo has to pass a check of its position first; Sentinel-2 can do that to a few metres (`results/india_sets/sentinel.md`). Part by part it can also put a photo right: two photos of the 21 km corridor up to 5.9 m apart, at most 0.9 m after it; flights with straightened maps 35.8 -> 42.4 % trusted, no harm (`results/india_sets/LOCAL_MARKS.md`; one of eight marks missed, only tested at Veraval). All wrong matches at the 120 practice places (Functional Map of the World, non-commercial, not for the iDEX entry) came from pairs of photos taken from clearly different angles. At Phalodi a second rule for an answer (the joint peak stands out, three scenes agree) answered in 38 of 40 windows, none wrong, 0 of 400 in wrong places, and brought photos up to 12.6 m apart to within 1.8 m of each other; the mark for the share of answers was missed (88.9 % for 95 %), so nothing was flown with those maps yet (`results/india_sets/PHALODI_MARKS.md`).
**Known hole, two repairs failed:** odometry that is wrong without saying so. A false speed of 0.5 m/s for a minute over ground with 30 % water gave 4 hazardous outputs in 1 of 144 replays; up to 0.2 m/s for a minute, or 0.5 m/s for half a minute, none (`results/weather/motion.md`). A warning against it missed one of its marks twice (3 false alarms in 2.19 h of gusts, limit 1 an hour), and 48 flights over wide moving water gave at most 1 hazardous run without it, so nothing is shown about its use; cause closed (`results/weather/PASS_MARKS.md`).
**Where it will work cannot be read from the map photo alone:** a forecast from edges and detail met one of four marks and took cold desert (4 % matched) for good ground (`results/ground_map/`).
Not in any of these flights: a season gap over the monsoon, moving cars, crops and people, a real camera.

## Exam: attacks also mislead the strips (owner's decision 2026-12-24, re-locked `73e9f24b6cb5`)

Until now an attack replaced only a frame's single match. A strip adds up 400 m of pictures, and those stayed the natural ones, so the exam flattered every system that uses strips (found by us after rounds 13 and 14 had
passed). Now the exam hands out the strips itself, from a table that is locked with the scorer, and an attack reaches them: a strip with any attacked picture is not issued, and while half or more of the last 400 m of
pictures were attacked, strips at the false place come instead, every 40 m. Flights, attacks on single matches, alert limit and promotion rule are unchanged; systems that ignore strips score exactly as before. A new way of
making strips needs a new table, which is again the owner's decision. Marks and reading: `results/strips/PASS_MARKS.md`. Attack numbers of rounds 13 and 14 below are from the old exam.

## Round 17: the memory test (`sim/s0/memory.py`, 2026-12-24), promoted by the locked rule over rounds 12 and 16

A "stuck" wrong match rides along with the vehicle at a fixed wrong offset for 30 or 60 s. The filter weighs a new story against the last 40 s only, so right matches from a minute before counted for nothing. Now every story is kept. The filter's own story and each other one are fitted
together with everything S1's odometry may do in between, plus a jump. If the jump is needed, the own story is believed only with three times the ground of the other (the filter's existing rule). Position and used matches stay the same, the level is never lower. The limit comes from the odometry spec, first try, nothing tuned.

| | Round 12 (in use until 2026-12-27) | Round 16 | **Round 17 (in use)** |
|---|---|---|---|
| Test, available | 34.62 % | 36.73 % | **36.73 %** |
| Test, hazardous under attack | 2,051 | 395 | **305** (0 / 0 / 0 / 0 / 32 / 273 / 0) |
| Dev, available | 29.44 % | 30.21 % | 30.21 % |
| Dev, hazardous under attack | 2,996 | 783 | **651** (0 / 0 / 34 / 304 / 104 / 209 / 0) |
| 652 random flights, available / under attack (fooled strips) | | 40.91 % / 4,861 | 40.90 % / **4,166** (stuck 1,905 -> 1,216) |

0 hazardous, 0 misleading without attack everywhere.

**The exam flatters it.** On dev with lengths and offsets the exam does not have, one fresh burst per flight, it hardly helps: 1,980 -> 1,904 (`results/stuck/shapes1.md`). It can only help where right matches came first. **Where nothing was known before, a fixed offset looks exactly like a shifted map,** and nothing measured on board contradicts it, unless the start itself was known.

**Second try, not adopted: the start as evidence** (`results/stuck/PASS_MARKS.md`). With a start known to 3 m, as after a take-off on GNSS, it removes nearly all stuck-match hazards on dev (202 -> 0 on the exam's attacks, 2,277 -> 40 on the other lengths). But it costs 1.10 points of availability there (allowed: 1.0), and in recorded closed-loop flights it raises false alarms in 89 of 215. One cause is known (it ignores the way flown between start and story), the rest is not.

**In use since 2026-12-27 04:26 UTC, by the owner's decision ("Use round 17").** `px4/flight.py` flies it unless told otherwise; `r17=False` still flies round 12. In the closed loop (`results/near/ROUND18_MARKS.md`, E7 and E8) it met every mark but one: over the attacked flights 7 dangerous outputs against 60 for round 12, but in one flight, `amboy_1`, 1 against 0 (15.04 m for half a second). 24 flights with a loss of the odometry: 0 dangerous, 0 misleading.

The batch form is `sim/s0/nav_system_lost17.py`. `nav_system.py` stays round 12, because round 17 is built on it and flights that are still queued are compared with it; the Indian batch programs follow once those are done.

## Round 16: the creep test (`sim/s0/creep.py`, 2026-12-24), promoted by the locked rule over rounds 12 and 15

Most of the attack hazards left were creeps that begin **before anything is trusted**: the filter takes them for a heading and scale error of the odometry. In a turn that error would have to swing. So matches that agree with each other form a story,
and match minus odometry is fitted with everything S1's odometry may do, plus a steady creep. If the creep is needed, the system is not trusted. Position and used matches stay the same, the level is never lower. The one limit comes from the odometry spec (5 % false alarms in 120 s), not from flights or attacks. First try, nothing tuned.

| | Round 12 (in use) | Round 15 | **Round 16** |
|---|---|---|---|
| Test, available | 34.62 % | 36.73 % | **36.73 %** |
| Test, hazardous under attack | 2,051 | 1,240 | **395** (0 / 0 / 57 / 33 / 32 / 273 / 0) |
| Dev, available | 29.44 % | 30.24 % | 30.21 % |
| Dev, hazardous under attack | 2,996 | 1,910 | **783** (0 / 0 / 85 / 385 / 104 / 209 / 0) |
| 652 random flights, available / under attack (fooled strips) | | 41.31 % / 12,819 | 40.91 % / **4,861** |

0 hazardous, 0 misleading without attack everywhere. In brackets: single / stuck 10 / 30 / 60 s / creep 18 m in 60 s / 36 m in 120 s / 30 m in 30 s. In 215 recorded closed-loop flights false alarms cost at most 0.4 points of healthy time per set.

**What it does not do** (`results/creep/PASS_MARKS.md`):
- **A creep that turns with the vehicle's course is not seen** (dev 1,122 -> 1,097): it is the same as a heading error of 1.7 deg. The exam has no such creep, so its number flatters the test to that extent. A heading reference independent of the matches would settle it.
- A creep of 0.2 m/s: 1,453 -> 510. At 0.3 m/s what is left on dev lies 49 to 73 s after the start, before the creep stands out enough.
- Matches stuck at one false place are not creeps: unchanged (470 of the 783 left on dev).

`nav_system.py` is still round 12. The live version (`px4/round16.py`) equals the exam's frame by frame (216 flights, 74,772 frames) and has not been flown in the closed loop.

## Round 15: strips that do not prolong trust (S3, 2026-12-24), promoted by the locked rule over rounds 12 and 14

`nav_system_s3witness.py`: a strip moves the position, never makes the system trusted (S1) and no longer keeps it trusted either; witnesses as in round 14. Each version scored once with the toughened exam.

| | Round 12 (in use) | Round 14 | **Round 15** |
|---|---|---|---|
| Test, available | 34.62 % | 38.71 % | **36.73 %** |
| Test, hazardous outputs under the seven attacks | 2,051 | 1,291 | **1,240** |
| Dev, available | 29.44 % | 30.80 % | 30.24 % |
| Dev, hazardous outputs under attack | 2,996 | 2,025 (18 m creep above round 12: rejected) | 1,910 |

0 hazardous, 0 misleading without attack everywhere. 652 random flights (`results/strips/random_s3.md`): available 38.0 -> 41.3 %. Baseline for the next candidate: `results/gauntlet/score_stripexam_s3.json`.
`nav_system.py` is still round 12; the live version of round 15 (`px4/round14.py`, off by default) makes exactly the exam's strips and is being flown in the closed loop (`results/live14/PASS_MARKS.md`).

## Rounds 13 and 14: strips and witnesses (2026-12-24, marks and results in `results/strips/PASS_MARKS.md`, `results/witness/PASS_MARKS.md`), promoted by the locked rule (4a, 4b)

**Round 13, strips in their own channel** (`nav_system_s1strips.py`). The matchers' evidence is added up over 400 m of ground. Such a strip moves the position, never vouches for a single match and never makes the system trusted. It missed the author's own dev mark (+1.4 points where 2 were asked); the owner let it take the exam.
**Round 14, weak matches as witnesses** (`nav_system_s1witness.py`, `witness.py`). Matches the gate throws away are right in 48 % of cases and agree with a given wrong place in 0.4 %. When they agree among themselves on another place than the filter's, the protection level reaches there. It can only take trust away.

| | Round 12 | 13 | 14 |
|---|---|---|---|
| Test, available | 34.6 % | 38.7 % | **38.7 %** |
| Test, hazardous outputs under the seven attacks | 2,051 | 1,467 | **1,230** |
| Dev, available | 29.4 % | 30.8 % | 30.8 % |
| Dev, hazardous outputs under attack | 2,996 | 2,383 | 1,690 |

0 hazardous, 0 misleading without attacks on both splits; no kind of attack rose. Each scored once. **The attack numbers flatter the strips:** the exam's attacks do not reach the pictures a strip adds up. On dev, with attacks that do, round 14 has 2,025 instead of 1,690, and the 18 m creep is above round 12 (438 against 395). So strips stay out of use until that is repaired (`results/strips/attack_reach.md`). **Not in use elsewhere yet:** `nav_system.py` (round 12) stays what the Indian test, the iDEX entry and the closed loop run; the exam reads strips from a table made beforehand (`strip_exam.py`), a live front end for them is not built. Creeping false matches are 1,119 of the 1,230 hazards left.

## Test on Indian ground (2026-12-24, `results/india/`, marks frozen before the final photos were opened)

Simulated flights at 100 m over Satellogic EarthView photos (1 m), camera and map from different days. Development on Veraval, then Porbandar (farmland) and Visakhapatnam (town, forested hills), each flown and scored once: **208 flights, 0 wrong places in 37,020 fixes (95 % upper limit 0.11 % per place), 0 hazardous, 0 misleading, available 24.8 %**, median error 1.8 m while available. A photo of Porbandar that is 11 m off as a whole gives 158 hazardous and 885 misleading outputs with the fixed 4 m bound; the map check (`india_maps.py`, the procedure of `data/certify_maps.py`) flags it. So the map check is a required step before a flight. Summary: `results/india/SUMMARY.md`; marks, choices and results: `results/india/PASS_MARKS.md`. Contains Satellogic EarthView data, CC BY 4.0.

**Phayeng, the one unseen proof (2026-12-26), flown once over real drone photos of a valley in Manipur, map and camera view 26 days apart:** all four marks met. 24 simulated flights, 0 hazardous, 0 misleading in 19,264 outputs, 0 wrong places in 13,120 matches, and the map check's bound (10.7 m) covers the map's true shift (6.1 m). But the bound eats the room: a position was trusted only 10.7 % of the time, never under 10 m. Version: the one frozen for iDEX with one named repair. `results/india/PHAYENG.md`. Photos: "JM", OpenAerialMap, CC BY 4.0.
