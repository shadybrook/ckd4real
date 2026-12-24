# Replay of real recorded flights: pass marks

Written 2026-12-23, 16:30 UTC, before any code, any replay and any real frame. The numbers in section A are those of section 5 of the plan for real footage. Section B is for the adapter itself (phase 0, no real data).
Every result carries the label **"real images, simulated odometry"** as long as the odometry is made from the truth. Results of simulated flights are labelled "simulated images".

## A. Real flights

| # | Measure | Mark | Why |
|---|---|---|---|
| A1 | Hazardous outputs (error over 15 m while the protection level is under 15 m) | 0 on every external test flight | as the exam and S1 |
| A2 | Misleading outputs (error over the protection level) | 0, or each one explained (truth error, map shift, matcher) | as the realism plan |
| A3 | Accepted fixes more than 10 m wrong | at most 0.19 %, 95 % upper limit under 0.5 % | `research/frontier-2026-12-23.md` |
| A4 | Proved wrong if | the rate of A3 is over three times the simulated one | then every simulated integrity number needs restating |
| A5 | Availability (protection level under 15 m) | reported per flight beside the simulator's for similar ground; no mark on the first run | the real rate is not known |
| A6 | Accuracy | reported: accepted fix error median / 95 % / worst; output error over all frames, coasting included; the papers' metrics | comparable with published work |
| A7 | Truth limit | an error figure smaller than three times the truth's stated accuracy is marked "below truth"; where no accuracy is stated, every figure is marked "truth accuracy not stated" | a truth of 1.5 m cannot confirm claims under 5 m |
| A8 | Counting | per flight and per km; independent ground patches, not frames | neighbouring frames share most of their ground |
| A9 | Stop rule | the first hazardous output stops the run: freeze it, explain it, then go on | failures are reported as failures |

**Split.** UAV-VisLoc: flight 03 is dev (scale, map bound, mounting angle); flights 02 and 10 are test, scored once. Leaving the City: one summer flight is dev; the two flights of February 2022 and the one of January 2024 are test.

**How the words in A1 to A8 are counted.** Fixed here, because the plan leaves them open:

- *Accepted* = passes the front end's gates (`gates.stage1` with `frontend.V2`), as `swarm.py` counts it. The fixes the filter really used are reported beside it.
- *More than 10 m wrong* (A3, A4) = the match lies more than 10 m from where a perfect match would land, i.e. without the effect of attitude and height error, as `swarm.py` counts it. Only so can it be compared with the simulated rate.
  The distance from the truth is reported beside it, never instead of it.
- *Two simulated rates exist.* 0.19 % (229 of 122,306) are truly wrong places; 0.99 % (1,208) are all fixes more than 10 m off, map shifts included. A3 keeps the plan's 0.19 % and 0.5 %. For A4 a real rate is compared with 0.19 % after fixes explained by one common shift of the map are taken out, and with 0.99 % before.
- *95 % upper limit* = one-sided exact binomial (Clopper-Pearson) over independent ground patches, not over fixes. Patches count as independent when their centres are at least one patch width apart, over the whole flight, so ground flown over twice counts once. A patch is wrong if any accepted fix on it is wrong.
- A3 has three possible verdicts: met, failed, **not shown** (rate within the mark, but too few patches: with no wrong patch, 598 are needed for an upper limit under 0.5 %).
- Zero hazardous outputs count for nothing where nothing was available. A1 is therefore always given together with the number of available outputs, and is "not shown" if there were none.

## B. The adapter (phase 0)

Reference flight: `amboy`, loop 0, all 360 frames (dev site; both branches of the fused front end occur in it). Its logs are in `results/gauntlet_flights/f3_fused` (matcher's fixes) and `results/gauntlet` (exam flight). Frames are rendered again with the code of `run_s0.py`, written to disk in the replay format, read back, and replayed.

| # | Mark | Limit |
|---|---|---|
| B1 | The exported flight is the logged one | truth, prior, odometry: at most 1 mm from the log on every frame |
| B2 | Fixes, search window centred on the logged prior (the simulator's behaviour) | every frame: same accept / reject and same source; position at most 1 mm from the log (`f3_fused`) and, after terrain levelling, from the exam's own chain (`attitude.rederive`) |
| B3 | Outputs | position and protection level at most 1 mm from the champion's (`nav_system.navigate`) on the exam chain's rows; same used fixes; same counts from `score_loop` |
| B4 | The committed exam flight | the replay's fixes put through the exam's persistent attitude error give `results/gauntlet/amboy/loop000` to 1 mm, and its outputs to 1 mm |
| B5 | What differs on purpose, reported apart, no mark | window centred on the filter's prediction; persistent attitude error in the picture's own geometry instead of moved afterwards |
| B6 | Camera with explicit intrinsics | with `frames.Camera`'s values: identical results. Projection of points against OpenCV's own `projectPoints`, off-centre principal point, fx not equal to fy, any attitude: at most 0.001 px |
| B7 | Mounting | a camera on a gimbal, attitude given as camera-to-world and passed on as an equivalent body attitude, picture rendered by a separate ray calculation: fixes at most 0.6 m (one map pixel) from those of the standard camera at the same place, and a wrong convention (transposed, or mirrored) must fail the same test |
| B8 | Undistortion | picture made through a distorted lens, then undistorted: fixes at most 0.6 m from those of the ideal camera, every frame |
| B9 | Height scaling | at twice the height with map resolution, patch and radius doubled: no accepted fix more than 10 m wrong, median matching error at most twice that at the normal height |
| B10 | Loaders, on small files made here | position back to 1 cm, attitude to 0.01 deg, a marked map pixel to half a pixel. Fields the public documentation does not confirm are listed, and the loader refuses to run until they are confirmed by the caller |
| B11 | Nothing else changed | `test_lock.py` passes before and after; the branch only adds files under `sim/s0/ext/` and `results/ext/` |

A mark that is missed is reported with its size and place. It is not loosened.

## Leaving the City: what the data are (2026-12-24, network access allowed by the owner)

Read so far: file list and licence (CC BY 4.0, citation needed: Schleiss et al., ECCV 2026), and the sensor files of ONE flight, `2022-06-10-10-42-22`, which is hereby the development flight. Of the test flights (both of 2022-02-23, 2024-01-29) only file names and sizes were seen.
The same site hosts VPAIR, academic use only: not used.

- Size: six flights, 180 zips of about 11 GB, 1.9 TB. Pictures lie uncompressed in the zips, single ones can be fetched.
- Development flight: 44 min in the air, 117 km, 45 m/s, 50 pictures/s without a gap. Height above ground 290 to 730 m, median 488 m. Nothing at 100 m.
- Best slice: pictures 167000 to 179000 (minutes 14 to 18), 290 to 360 m, all over North Rhine-Westphalia. The rest is mostly over Rhineland-Palatinate or above 400 m.
- The ground passes at 0.09 to 0.15 rad/s, as for our drone at 100 m and 9 to 15 m/s.

What this means. (1) The flight can test the matcher on real pictures against a real map of another year, and real VIO. (2) It cannot show availability at our height: with S1's 0.5 deg attitude error the filter is healthy 4 % of the time at 300 m (`results/ext`, height ceiling). With the flight's own attitude (0.08 deg) it can.
(3) The data hold no VIO output. To learn how much heading and scale wander over 60 s, a VIO has to be run on pictures and IMU. Its IMU is better than a small drone's, so the result is a lower bound for ours.
