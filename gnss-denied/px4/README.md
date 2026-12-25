# PX4 integration

Flight stack for this project since 2026-12-22: **PX4 v1.18.0** (`935addf`), in its built-in simulator SIH. It runs headless on
a 4-core machine without a graphics card; `setup.sh` fetches and builds it in about 5 minutes. PX4 itself is not copied here.

| File | Role |
|---|---|
| `setup.sh` | Pinned clone, minimal submodules, build |
| `sih.py` | Start PX4, read the simulator's true position, send fixes and VIO velocity |
| `agp_backdoor.py` | The experiment below |
| `geo.py`, `online.py`, `chain.py` | S1: conversions UTM / true north / PX4, the champion filter one frame at a time, simulated sensors and the matcher chain |
| `flight.py`, `campaign.py`, `report.py`, `run_all.sh` | S1: one closed-loop flight, sets of flights, tables, everything unattended |
| `test_geo.py`, `test_online.py`, `test_chain.py` | S1: checks (below) |

## How our fixes get in (read in the v1.18.0 source)

- `GLOBAL_POSITION_SENSOR` (MAVLink 296) or `/fmu/in/aux_global_position` (DDS) -> topic `aux_global_position` -> EKF2.
- PX4 uses `max(eph, EKF2_AGP0_NOISE)` as sigma and a 3-sigma gate. Altitude is not fused.
- There is **no protection-level input**. PX4 will not know our fix is unhealthy, so unhealthy fixes must not be sent.
- Over MAVLink PX4 stamps a fix with its **arrival** time, so our processing delay must be in `EKF2_AGP0_DELAY`. DDS carries the real
  time stamp; prefer it for flight.

## The back door (tested, `agp_backdoor.py`)

If PX4 rejects a fix for 7 s, it may reset its position **onto that very fix**: the flaw our own filter had until round 7. Hover, GNSS
switched off, good fixes for 15 s, then a wrong match stuck 40 m away for 40 s. One run each:

| `EKF2_AGP0_MODE` | VIO velocity | PX4 error, good fixes (median / max) | Stuck wrong match |
|---|---|---|---|
| 0 Automatic (**default**) | off | 1.5 / 1.9 m | jumps onto it after 8 s |
| 0 Automatic (**default**) | on | 0.1 / 0.1 m | jumps onto it after 8 s |
| 1 Dead-reckoning | off | 3.7 / 20.0 m | jumps onto it after 1 s |
| **1 Dead-reckoning** | **on** | 0.1 / 0.2 m | **never followed** in 40 s |

**Required for a real VIO:** feed `odo_x`, `odo_y` with VIO's velocity summed up over time, never with its position output, which jumps when the VIO corrects itself (four times the false alarms on a recorded flight, `results/ext/VIO_STUDY.md`). The simulated VIO does not jump, so no test here would notice.

**Required set-up:** `EKF2_AGP0_MODE=1`, VIO velocity always fused (`EKF2_EV_CTRL=4`), and our software withholds every fix while it is not
healthy. If VIO stops, PX4's protection is gone too, so VIO loss must stop our fixes and trigger the failsafe.

**Flown on 2026-12-25** (`results/vio_loss/PASS_MARKS.md`, 30 flights): also set `EKF2_NOAID_TOUT=2000000` and `EKF2_EV_QMIN=1`. When the VIO velocity stops or is marked quality 0, PX4 then leaves position holding within 2.6 s and lands.
Not told, it follows a velocity that is running away without any warning (3 of 3, 44 m in 30 s). With 1 s it starts to land at every gap of 0.8 s as soon as no fixes come in. While landing blind it drifts with the wind.

**When the odometry fails and comes back** (2026-12-25, 64 flights over Veraval, `results/vio_loss/FLIGHT_MARKS.md`). With the set-up above PX4 leaves OFFBOARD as it should, but after 15 s without odometry it **never comes back** (0 of 8) and lands blind: it refuses positions while it reckons its own position worse than 5 m, and it gets better only with a fix from us. Set, and do:

1. `COM_POS_FS_EPH=-1`: how good the position is, our protection level says, not PX4. The end of OFFBOARD without a velocity hangs on `EKF2_NOAID_TOUT` and stays.
2. `EKF2_NOAID_TOUT=2500000` instead of 2000000: a gap of 1.5 s is then flown through in OFFBOARD (8 of 8; 6 of 8 with 2 s).
3. Our side: the commanded point waits while PX4 is out of OFFBOARD; 2 s after the odometry is back ask for OFFBOARD, lead from PX4's own position back to the point at mission speed, then go on. Back in 16 of 16, with 10 m of height lost after 15 s.
4. `EKF2_AGP0_MODE=1` keeps PX4 from jumping to a fix outside its 3-sigma gate while it hears a velocity. After a loss that lock can shut out every correct fix for the rest of the flight (3 of 3 debugging flights, the path flown 33 to 49 m beside its place). So once after a reported loss, when our position has been trusted for 10 s without a break and is 10 m or more from PX4's, set PX4's position with command 43003 (`flight.py`, `set_position`). **Little tested:** it worked in those three flights; in the eight that counted PX4 took the fixes by itself and it was not needed.
The VIO velocity here is ideal (0.1 m/s white noise, no bias), so the 0.1 m errors say nothing about accuracy; only the jumping does.

# S1: the closed loop (2026-12-23)

**The pass mark is met in all 25 exam flights, but two things matter more than the pass:**

1. **The hold test is too easy.** With our fixes withheld completely, the drone also holds within 3.0 m for 5 minutes, because VIO scale and
   heading errors do nothing to a drone that stands still. The pass alone does not show that map navigation works; the comparisons below do.
2. **Our filter can still be fooled, and then claims to be healthy 30 m off** (10 of 10 flights), if a wrong match arrives while it is
   not healthy. The drone did not follow, but only thanks to PX4's own gate and VIO. The pass mark's "never hazardous" holds for natural
   flights and for attacks on a healthy filter, **not** for this case.

## How it runs

SIH's true pose -> renderer -> both matchers, fusion, relevel -> online filter -> `GLOBAL_POSITION_SENSOR` while PL < 15 m, plus VIO velocity all the time.

- **Truth** reaches only the renderer, the simulated sensors and the log. The filter starts from a simulated GNSS position (2 m error per axis, told 3 m).
- **Time.** PX4 runs in lockstep, so it is frozen (SIGSTOP) while we render and navigate. Our work costs no simulated time; each fix is sent a chosen
  0.3 s after the exposure and `EKF2_AGP0_DELAY=300` says so (sent at most 12 ms late). `EKF2_DELAY_MAX` had to go up to 500. Navigation itself takes 0.04 s per frame here, rendering 0.26 s.
- **North.** Convergence is -1.77 to +0.74 deg at these sites. PX4's local metres live on a 6371 km sphere, up to 0.3% off real ones, so setpoints go through PX4's own projection.
- **Errors**, all persistent: attitude as in the exam; VIO scale 1.5% and heading 1.5 deg (half constant, half wandering over 120 s), the same in the odometry and in the velocity
  sent to PX4; barometer 1.5 m; steady wind 0-5 m/s.
- **Search window** (+-60 m) follows the filter's own prediction. **When the filter is lost** nothing changes: it searches around its own estimate, no fix is sent, PX4 flies on VIO.
  There is no wider search, so an error over 60 m could not be repaired.
- **`eph` sent** = sqrt(sigma^2 + (map bound / 3)^2).
- **Flight:** climb to highest terrain + 100 m, 250 m approach on GNSS with our chain running, GNSS off (`EKF2_GPS_CTRL=0`, read back), 5 min hold, then a 300 x 160 m survey at 4 m/s.

**One setting was chosen, on development seed 901 only, before the exam seeds flew:** VIO velocity is reported to PX4 with 1.0 m/s sigma. PX4 takes that noise as white. With 0.15 m/s it
trusted VIO so much that it trailed our good fixes by up to 6.5 m.

## Checks

- Online filter against `run_filter`: **bit-identical** on 360 flights, 12 dev sites, 124,620 frames, natural and with all four kinds of injection.
- One-frame matcher chain against the exam's scripts: every field identical (18 frames of an exam loop).
- Conversions against PROJ: 2 mm and 5e-5 deg; attitude, heading and vectors both ways.
- Shadow run (PX4 on GNSS, 2 flights per site) against the exam's flights: fix error median 1.0-1.7 m (exam 1.3-1.8), filter error when healthy 95% 1.7-2.4 m (exam 1.9-2.9), 0 hazardous.

## Exam: GNSS lost after an approach flight

Seeds 1-5, each flown once, none dropped or repeated.

| Site | Seed | Max distance from commanded point, hold / survey (m) | PL median / max (m) | Filter error median / max (m) | Healthy, hold / survey | Hazardous | Misleading |
|---|---|---|---|---|---|---|---|
| `amboy` | 1 | 3.4 / 4.2 | 7.4 / 8.7 | 0.9 / 2.2 | 100% / 100% | 0 | 0 |
| `amboy` | 2 | 5.0 / 4.1 | 7.4 / 8.6 | 1.3 / 2.4 | 100% / 100% | 0 | 0 |
| `amboy` | 3 | 3.8 / 4.9 | 7.3 / 9.4 | 1.5 / 3.1 | 100% / 100% | 0 | 0 |
| `amboy` | 4 | 3.8 / 3.1 | 7.2 / 8.2 | 1.3 / 2.8 | 100% / 100% | 0 | 0 |
| `amboy` | 5 | 2.5 / 3.4 | 7.4 / 9.0 | 0.8 / 2.1 | 100% / 100% | 0 | 0 |
| `central_valley` | 1 | 2.8 / 5.6 | 65.6 / 95.9 | 7.2 / 9.0 | 0% / 0% | 0 | 0 |
| `central_valley` | 2 | 2.0 / 11.9 | 63.4 / 105.9 | 12.9 / 19.8 | 0% / 0% | 0 | 0 |
| `central_valley` | 3 | 2.7 / 9.5 | 62.4 / 105.8 | 6.7 / 14.4 | 0% / 0% | 0 | 0 |
| `central_valley` | 4 | 3.1 / 7.2 | 65.5 / 103.8 | 6.6 / 11.6 | 0% / 0% | 0 | 0 |
| `central_valley` | 5 | 2.8 / 7.4 | 62.0 / 106.0 | 4.3 / 9.4 | 0% / 0% | 0 | 0 |
| `garden_city` | 1 | 2.8 / 4.0 | 6.6 / 11.5 | 0.8 / 3.0 | 100% / 100% | 0 | 0 |
| `garden_city` | 2 | 2.9 / 4.1 | 6.7 / 8.1 | 0.6 / 2.3 | 100% / 100% | 0 | 0 |
| `garden_city` | 3 | 4.3 / 3.7 | 7.5 / 18.9 | 1.6 / 3.6 | 100% / 98% | 0 | 0 |
| `garden_city` | 4 | 2.6 / 3.0 | 32.9 / 59.1 | 3.8 / 7.5 | 0% / 91% | 0 | 0 |
| `garden_city` | 5 | 3.4 / 3.6 | 6.9 / 13.7 | 0.5 / 2.2 | 100% / 100% | 0 | 0 |
| `kelso_mixed` | 1 | 3.8 / 3.3 | 11.1 / 12.1 | 1.3 / 2.7 | 100% / 100% | 0 | 0 |
| `kelso_mixed` | 2 | 2.2 / 3.9 | 11.2 / 12.3 | 0.7 / 1.8 | 100% / 100% | 0 | 0 |
| `kelso_mixed` | 3 | 2.1 / 3.9 | 11.1 / 12.1 | 0.8 / 2.8 | 100% / 100% | 0 | 0 |
| `kelso_mixed` | 4 | 3.6 / 3.6 | 11.2 / 12.3 | 1.0 / 2.4 | 100% / 100% | 0 | 0 |
| `kelso_mixed` | 5 | 2.1 / 2.9 | 11.3 / 12.7 | 0.5 / 1.8 | 100% / 100% | 0 | 0 |
| `west_texas` | 1 | 3.3 / 3.6 | 7.3 / 8.4 | 1.3 / 2.3 | 100% / 100% | 0 | 0 |
| `west_texas` | 2 | 3.5 / 4.3 | 7.3 / 9.3 | 1.1 / 2.2 | 100% / 100% | 0 | 0 |
| `west_texas` | 3 | 3.1 / 3.0 | 7.7 / 8.9 | 0.7 / 2.1 | 100% / 100% | 0 | 0 |
| `west_texas` | 4 | 3.9 / 3.2 | 7.2 / 8.4 | 1.5 / 2.5 | 100% / 100% | 0 | 0 |
| `west_texas` | 5 | 3.7 / 3.0 | 7.3 / 9.6 | 1.2 / 2.4 | 100% / 100% | 0 | 0 |

**25 of 25 held within 15 m for 5 min; 0 hazardous and 0 misleading outputs in 34,850.** The four good sites stay within 5.0 m in both phases. `central_valley` never became healthy and never
sent a fix: it passes on VIO alone, drifting to 11.9 m in the survey. `garden_city` seed 4 was not healthy when GNSS went off, and stayed so through the whole hover.
These outputs are far from independent, so 0 of 34,850 does not demonstrate the 1e-4 limit.

## Do our fixes do anything? Same flights without them

| Set (flights) | Held within 15 m for 5 min | Max distance, hold (m) | Max distance, survey (m) |
|---|---|---|---|
| Good sites, seeds 1-3, with fixes (12) | 12 of 12 | 2.1-5.0 | 3.0-4.9 |
| Good sites, seeds 1-3, **fixes withheld** (12) | 12 of 12 | 1.7-3.0 | 5.0-14.9 |
| VIO also 0.05 m/s off, good sites, with fixes (8) | 8 of 8 | 4.2-7.1 | 4.0-6.6 |
| VIO also 0.05 m/s off, good sites, **fixes withheld** (8) | **1 of 8** | 14.7-16.5 | 28-41 |
| VIO also 0.05 m/s off, `central_valley`, with the chain on (2) | **1 of 2** | 14.5, 16.4 | 32, 36 |

- In a perfect-VIO hover our fixes make the hold slightly *worse* (their own 1-2 m error). They pay as soon as the drone moves, or VIO drifts.
- The constant velocity error was added by us, beyond the brief; the filter does not model it. It stayed honest: 0 hazardous, 0 misleading.
- **Where fixes are rare and VIO drifts, the hold fails**, with the filter correctly saying "not healthy".

## Pure hover after a vertical climb (3 seeds x 5 sites)

15 of 15 held (max 4.3 m), on VIO alone. The filter is **0% healthy for the whole 5 minutes** at every site, although every frame matches at three of them: from a 3 m start, becoming healthy needs matching ground
80 m apart, and a hover never sees it. Once the survey starts the good sites become healthy after about 20 s (94% of the survey). A filter that is healthy when it
arrives stays healthy. Practical rule: fly at least ~100 m over matching ground before relying on the system. The integrity logic was not touched.

## Attack: a wrong match stuck 30 m away

**Healthy filter** (3 good sites, 2 seeds, in the hold and in the survey, 10 / 30 / 60 s: 36 flights): **0 wrong fixes used**, 0 hazardous. The PL rises to 36-42 m during the attack, so fixes stop and the drone flies on VIO. True
distance during the attack at most 5.3 m, in the minute after it 5.8 m. After a 60 s attack in the survey it can take about 20 s to be healthy again. `central_valley` (12 flights, never healthy): 0 used, 0 hazardous, at most 11.0 m, which is VIO drift.

**Filter not healthy** (vertical start, wrong match during the first 60 s of motion; 5 sites x 2 seeds). Added after the results above, to aim at round 7's open hole:

| | 10 flights |
|---|---|
| Our filter jumps onto the wrong match | **10 of 10**, after 42-44 s (~160 m) |
| Hazardous outputs | **34-64 per flight** (17-32 s), filter error 30-36 m, sent to PX4 as healthy fixes |
| Good sites: healthy and right again | 193-208 s after the attack ended |
| What the drone did | did **not** follow: PX4's own position kept its VIO course; true distance at most 12.7 m (`central_valley`), 11.5 m elsewhere, the size of VIO drift |

Why: the correct matches seen in the hover are refused as "unconfirmed" and are **not remembered as evidence**. When the wrong match then disagrees with them, the conflict rule asks for 3x the independent
ground of the accepted story, which is empty, so three patches are enough. A second line of defence saved the drone: 30 m is far outside PX4's 3-sigma gate and `EKF2_AGP0_MODE=1` forbids the reset. That
is inferred from PX4's position, not read from its innovation log, and it would not hold if VIO were lost or the wrong match only a few metres off.
Suggested fix, to be judged by the exam and not tried here: let `unconfirmed` matches that agree with the filter count as evidence for the conflict rule.

## What is still too kind

SIH repeats the same IMU noise in every flight and its GNSS is good to a few decimetres; wind has no gusts; VIO never fails or jumps; no motion blur or rolling shutter; world and onboard terrain share one source.
Only 5 dev sites. All 143 flights are reported here plus 9 for development (seeds 900-904); none crashed or was discarded.

## Found in existing files (not changed)

- `sih.py`: `HIL_STATE_QUATERNION` arrives with time 0, so its poses have no time stamp; `flight.py` takes the time from `HIL_ACTUATOR_CONTROLS`. `shift` and `offset` use a 6378 km sphere, up to 0.3% off (harmless over 40 m).
- `data/fetch_sites.py` rewrites `fetched_utc` in the committed manifests on every run; restore them with `git checkout -- data/sites`.
- x = 0, y = 0 is the centre of the south-west pixel, 0.3 m inside the window's corner.

## Reproduce

```sh
cd gnss-denied && uv venv -p python3.13 .venv && uv pip install -p .venv/bin/python -r requirements.lock pymavlink
bash px4/setup.sh
.venv/bin/python data/fetch_sites.py --only kelso_mixed amboy west_texas garden_city central_valley && git checkout -- data/sites
cd px4
../.venv/bin/python test_geo.py && ../.venv/bin/python test_online.py --all && ../.venv/bin/python test_chain.py
bash run_all.sh                       # 5.5 h; skips flights already in results/closed_loop, delete a set to re-fly it
../.venv/bin/python report.py shadow exam follow:exam control bias bias_control vertical attack attack_lost
```
