# Odometry between map fixes for GNSS-denied navigation

Dec 22, 2026 · @Chintan Dedhia

## Short answer

Range-aided visual-inertial odometry (camera, IMU and a downward laser range finder) is the best fit: its published error is under 0.6% of distance, 9 times lower than plain VIO, and it keeps scale right in the steady, constant-speed flight your loops use.

1. **xVIO range-VIO (NASA JPL, Apache-2.0):** built for a downward camera plus laser range finder, runs at 30 frames per second on a phone-class processor, and its licence allows commercial use. It has only been flown at 11 m height. Over rough ground, its flat-facet range update should be swapped for the range-feature method, which a 2024 JPL and Zurich simulation study found does not diverge where the original does.
2. **OpenVINS (GPL-3.0):** the best-documented open filter, with tools to check whether its uncertainty is honest and online calibration of camera-to-IMU timing. The GPL licence means it should run as a separate program.
3. **Your own ground-plane odometry (the Mars helicopter design):** a small homography filter inside your estimator, using your onboard DEM and the range finder. Least code to integrate and fully yours, but the least proven at your speed.

Better odometry narrows the stuck-match hole but does not close it. By my estimate it stretches the time after a good fix in which a 10 m stuck match can still be rejected from about 6 s to between 22 and 37 s at 10 m/s. Your 30 to 60 s stuck runs on sparse ground still need the multi-position filter. And camera odometry fails on the same texture-poor ground that starves the matcher, which is what ended NASA’s Ingenuity, so it must report its own health.

## What the odometry has to do in this system

The odometry’s job is to keep the filter’s own uncertainty small and honest between map fixes, because that is what lets the innovation gate refuse a wrong match.

What your code and results set (gnss-denied branch, README and `sim/s0`):

- **Flight envelope:** about 100 m above the highest terrain, 8 to 12 m/s, tilt up to 32.5 degrees, map frames at 2 Hz.
- **How the filter uses odometry:** `estimator.py` takes each step as d = (1 + k) R(theta) d\_true + noise and estimates the heading error theta and scale error k from the fixes.
- **What it assumes today:** the champion allows 3% scale and 2 degrees heading error (1 sigma). With that, it stays healthy only about 53 m without fixes after a perfect start (`takeoff_study.py`).
- **Overclaiming is dangerous:** telling the filter 1% and 0.5 degrees when the real VIO is 3% and 2 degrees gave 11 hazardous and 508 misleading outputs in the same study. The error model has to be measured, not assumed.
- **The simulator is kind:** its VIO starts aligned with north with exactly 1% scale error and 0.5 degrees per minute of heading drift (`run_s0.py`).
- **PX4 side:** the only safe setup found is dead-reckoning mode with VIO velocity always fused, so PX4 already expects a velocity stream over MAVLink ODOMETRY (`px4/sih.py`).

So the requirements are:

1. Drift of about 1% of distance and 0.5 degrees of heading or better over a 60 s gap, measured on real logs.
2. An uncertainty that matches the real error (consistent), because the filter trusts it.
3. A health signal when tracking degrades, so the filter widens instead of trusting a guess.
4. A camera and IMU at 20 to 30 Hz. The 2 Hz map rate is too slow for VIO; the map matcher can take every tenth frame of the same stream.
5. Scale that stays observable at 100 m. Monocular VIO loses scale in constant-velocity flight ([Delaune et al. 2021](https://arxiv.org/pdf/2103.15215)), and a 30 cm stereo baseline already degrades above 40 to 60 m ([George et al. 2023](https://mdpi.com/2504-446X/7/1/36)). A laser range finder rated past your flight height is the cheapest fix.

PX4’s own flow modules do not reach that height: ARK Flow carries a 30 m range sensor and ARK Flow MR a 50 m one ([PX4 v1.18 optical flow](https://docs.px4.io/v1.18/en/sensor/optical_flow)). The same range finder would also feed the terrain-profile check, which in your own feasibility study refuted 70 to 83% of stuck matches within 16 s over relief, and 0 to 3% over playa, water and farmland (`altimeter_feasibility.py`).

## Candidates compared

Few open systems use a range finder for scale inside the visual filter, and most famous VIO systems are tuned for close indoor scenes and GPL-licensed. The real-flight figures closest to your case sit between about 0.6% and 1.3% of distance.

EuRoC numbers are indoor flights a few metres from the walls, so they only rank systems against each other. They do not predict error at 100 m. Percentages marked “my calc” are my division of the paper’s numbers, not the authors’ figures.

| System | Sensors and method | Published error | Compute | Licence | Fit for you |
| --- | --- | --- | --- | --- | --- |
| [xVIO range-VIO](https://github.com/jpl-x/x) (JPL) | Mono camera, IMU, laser range; EKF with MSCKF and SLAM features | Under 0.6% of distance, under 1 m per axis over a 150 m straight at 11 m height; 9x lower than VIO ([paper](https://arxiv.org/pdf/2103.15215)) | 30 fps on Snapdragon Flight Pro ([xVIO](https://arxiv.org/pdf/2010.06677)) | Apache-2.0 | Best match, with one change: its flat-facet range update diverged in nearly all simulated high-altitude runs over rough terrain; the range-feature fix did not ([Alberico et al. 2024](https://arxiv.org/pdf/2409.04633v1)) |
| [OpenVINS](https://github.com/rpng/open_vins) | Mono or stereo, IMU; FEJ MSCKF, online time offset and intrinsics | EuRoC mono mean ATE 0.148 m, 0.079 m with SLAM features ([paper](https://udel.edu/~pgeneva/downloads/papers/c10.pdf)) | 4.3x real time, mono, one laptop core | GPL-3.0 | Strong second; NEES tools; run as its own process |
| Ground-plane odometry, MAVeN style ([JPL 2019](https://dartslab.jpl.nasa.gov/References/pdf/2019-mars-heli.pdf)) | Downward camera, IMU, laser range; EKF, homography to a base frame | Few cm drift in a 25 ft chamber test; Ingenuity’s design | Snapdragon 801 | Your own code | Simplest to own; flat-ground limit, which your DEM can lift |
| BYU thermal-inertial odometry ([Stone et al. 2026](https://arxiv.org/pdf/2603.02114)) | Thermal camera, IMU, boresighted laser range; graph optimisation | 1.00% drift, 31.5 m end error over a 3.1 km box at 30 m/s, real closed-loop flight | 42 ms loop on Jetson Xavier NX | No code stated | Proof that range-aided VIO holds about 1% at speed on real hardware |
| RVIO with map registration ([Hao et al. 2023](https://www.mdpi.com/2504-446X/7/8/540)) | Downward mono, IMU, laser range on VINS-Fusion, plus satellite-map fixes in a pose graph | Numbers in a table I could not read; RVIO beat plain VIO on height | Intel NUC with RTX 2060 | Not stated | Closest published architecture to yours |
| VINS-Fusion / VINS-Mono | Mono or stereo, IMU; optimisation | Most accurate and robust in the 2018 benchmark ([Delmerico](https://scispace.com/pdf/a-benchmark-comparison-of-monocular-visual-inertial-odometry-168jcq0ww2.pdf)); stereo-VIO 2.19 m over 800 m at 60 m height ([George](https://mdpi.com/2504-446X/7/1/36)) | Heavy; failed on Jetson TX2 for memory and CPU ([Jeon](https://arxiv.org/pdf/2103.01655)) | GPL-3.0 | Accurate but heavy; stereo baseline weak at 100 m |
| ROVIO (ETH) | Mono, IMU; direct EKF | Accurate where it ran; diverged on rotation-heavy runs ([Jeon](https://arxiv.org/pdf/2103.01655)) | Lowest CPU; did not run on the UP Board | BSD-style | Light but fragile |
| Basalt (TUM) | Stereo, IMU; optimisation | Best EuRoC stereo mean, 0.061 m ([OpenVIO table](https://arxiv.org/pdf/2610.41671)) | Not checked | BSD-3 | Needs stereo, weak at 100 m |
| SVO Pro (UZH) | Semi-direct, built for downward MAV cameras | EuRoC stereo 0.095 m, mono 1.221 m ([OpenVIO table](https://arxiv.org/pdf/2610.41671)) | SVO+MSF most efficient, least accurate ([Delmerico](https://scispace.com/pdf/a-benchmark-comparison-of-monocular-visual-inertial-odometry-168jcq0ww2.pdf)) | GPL-3.0 | Efficient; mono scale weak |
| Kimera-VIO (MIT) | Stereo, IMU | EuRoC stereo 0.146 m ([OpenVIO table](https://arxiv.org/pdf/2610.41671)) | Highest memory on every Jetson ([Jeon](https://arxiv.org/pdf/2103.01655)) | BSD-2 | Heavy |
| MSCKF-VIO (Penn) | Stereo MSCKF | EuRoC stereo 0.171 m ([OpenVIO table](https://arxiv.org/pdf/2610.41671)) | Modest | Non-profit research only, no redistribution | Ruled out by licence |
| OpenVIO (2026) | MSCKF with persistent landmarks | EuRoC mono 0.135 m vs OpenVINS 0.160 m ([paper](https://arxiv.org/pdf/2610.41671)) | Not reported | MIT | New, one author; watch it |
| PX4 optical flow + range | Flow sensor, velocity only, inside EKF2 | PX4Flow: 0.25 m gap after a 28.44 m indoor loop, about 0.9% (my calc) ([Honegger](https://scispace.com/pdf/an-open-source-and-open-hardware-embedded-metric-optical-kuvbhck417.pdf)) | Microcontroller | BSD-3 (PX4) | Range sensors stop at 30 to 50 m |
| GeoAnchor VO with map self-calibration | Frame-to-frame VO plus IMU heading | Drift 3.795% cut to 0.865% of distance over 74 km by calibrating against map fixes ([Günel 2026](https://arxiv.org/pdf/2612.00042)) | 866 ms per frame on an RTX 3050 Ti, offline | MIT ([code](https://github.com/YusufGUNEL/GeoAnchor)) | Evidence for your heading and scale states |
| FFI VaINS (defence, fixed-wing) | Error-state EKF VIO | End error 95.7 m over 7.1 km and 33.8 m over 6.0 km, about 1.3% and 0.6% (my calc); 4.3 and 8.8 m with orthophoto fixes ([Sivalingam and Hagen 2026](https://www.mdpi.com/2673-4591/126/1/3)) | Not stated | Not open | Industry reference level |

## How the top 3 plug into your filter

All three plug in the same way: the odometry runs at camera rate on the companion computer, your filter keeps its heading and scale states, and PX4 keeps getting one velocity stream.

The shared wiring:

1. Run the odometry at 20 to 30 Hz on the downward camera and IMU. Feed every tenth frame (2 Hz) to the map matcher as today.
2. At each map frame, take the odometry’s position change since the last map frame and its covariance. That is the step d that `estimator.py` already takes.
3. Keep estimating theta and k from the fixes. GeoAnchor cut its odometry drift from 3.795% to 0.865% of distance this way ([Günel 2026](https://arxiv.org/pdf/2612.00042)).
4. Send the odometry’s velocity to PX4 as MAVLink ODOMETRY with its covariance, with velocity fusion on in `EKF2_EV_CTRL` and the measured lag in `EKF2_EV_DELAY` ([PX4 VIO page](https://docs.px4.io/v1.17/en/computer_vision/visual_inertial_odometry)). That is the setup your PX4 tests already require.
5. Pass the odometry’s health (tracked features, range validity) to your filter each step.

One thing to check before flying: if the fixes sent to PX4 are your filter’s fused output rather than raw gated fixes, PX4 counts the VIO twice, once directly and once inside the fix. I could not tell from the code I read which one S1 sends.

What each one needs on top:

- **xVIO range-VIO:** a C++ library with a ROS 1 wrapper (`x_vio_ros`). Use range-feature initialisation, not the flat-facet update, over relief ([Alberico et al. 2024](https://arxiv.org/pdf/2409.04633v1)). Needs a laser range finder rated well past 100 m. Apache-2.0 lets you ship it in a product.
- **OpenVINS:** builds with ROS 2 or without ROS. Turn on online camera-to-IMU time offset calibration, since your sim plan’s 0 to 60 ms lag would otherwise bias it. It has no range input, so feed the range finder to your own filter instead, as a height and scale check. Under GPL-3.0, keep it a separate program that talks over messages.
- **Your own ground-plane odometry:** track features between a base frame and the current frame, fit a homography, and turn it into motion with the range finder’s height and your onboard DEM for the ground slope. This is MAVeN’s design with the flat-ground limit (about 10% height variation) replaced by your DEM ([JPL 2019](https://dartslab.jpl.nasa.gov/References/pdf/2019-mars-heli.pdf)). It is the cheapest in compute, but you own every bug.

## Using odometry to reject stuck wrong matches

Odometry rejects a stuck wrong match only indirectly, by keeping the filter’s sigma small enough that the innovation gate refuses it. It cannot tell a self-consistent stuck match from the truth by motion alone.

Your own README says why: frames stuck on the same wrong place agree with each other once odometry is removed, and every wrong fix that got in on sparse ground arrived while the filter’s sigma was large (median 16 m) after a long gap.

The table shows how far the drone can fly after its last good fix and still refuse a stuck match of a given size. It is my approximation: your 99.9% gate on 2 axes (3.72 sigma), your 1.5 m fix sigma, sigma growing linearly with distance at the larger of the scale and heading errors, and 10 m/s.

| Odometry error (1 sigma) | 10 m stuck match | 20 m | 30 m |
| --- | --- | --- | --- |
| 3% scale, 2 degrees (champion today) | 64 m, 6 s | 148 m, 15 s | 227 m, 23 s |
| 1% scale, 0.5 degrees (the simulator’s VIO) | 223 m, 22 s | 517 m, 52 s | 793 m, 79 s |
| 0.6% scale, 0.3 degrees (range-VIO, heading assumed) | 372 m, 37 s | 861 m, 86 s | 1,322 m, 132 s |

The first row agrees with your takeoff study’s 53 m healthy distance, which is a useful check on the approximation. The heading figure for range-VIO is my assumption; the paper reports position, not heading.

What this means:

- **Better odometry roughly multiplies the safe window by 3 to 6.** That matters most for large stuck offsets, which are the dangerous ones.
- **It does not cover a 60 s stuck run on 10 m offsets.** The multi-position filter and the terrain-profile check stay necessary.
- **Honest uncertainty matters as much as small uncertainty.** Filter-based VIO gains false confidence about heading, because heading and absolute position cannot be observed by VIO ([Hesch et al. 2014](https://www-users.cse.umn.edu/~stergios/papers/TRO_2014_OC_VINS_Joel_Dimitris_Sean.pdf)). OpenVINS’s first-estimate Jacobians address this, and OpenVINS’s own simulation shows the cost of an unmodelled error: with a bad calibration left out of the model, position NEES was 1,045 instead of about 2 ([Geneva et al.](https://udel.edu/~pgeneva/downloads/papers/c10.pdf)).
- **Odometry fails where the matcher fails.** Ingenuity’s flight 72 ended when its downward camera found too few features over smooth sand, and navigation errors gave high horizontal speed at touchdown ([JPL, Dec 2024](https://www.jpl.nasa.gov/news/nasa-performs-first-aircraft-accident-investigation-on-another-world/)). In your first Kelso run, the dunes failed the texture gate on 358 of 360 frames. So when tracked features drop, the filter should switch to IMU, barometer and range growth rates, not keep the VIO’s normal noise.
- **Every hypothesis drifts the same way.** In the multi-position filter, odometry moves all hypotheses together, so it cannot separate them. Only fixes and the terrain profile can. Smaller sigma still lets the filter drop the wrong hypotheses sooner.

## One simulation test: swap the odometry error model

The test asks one question: how much of the sparse-ground stuck-match hazard does better, honest odometry remove, and does the scorer catch odometry that overclaims?

It needs no new rendering, because odometry is derived from the true path. `takeoff_study.py` already rewrites logged odometry with a heading and scale error (`worse_vio`), so the test can reuse it.

**Setup, on the locked dev set:**

1. **A, today:** 3% scale and 2 degrees heading, filter told the same.
2. **B, range-VIO class:** 0.6% scale and 0.3 degrees heading, filter told the same.
3. **C, B with honest failure:** on frames that fail the texture gate, the odometry switches to IMU-only growth and says so. The IMU-only rate is an assumption to fit from logs later.
4. **D, overclaim control:** real errors as in A, filter told B.

Draw each flight’s error from its 1-sigma, not a fixed value, and use 3 seeds.

**Score:** natural HMI and MI, injected HMI for 30 s and 60 s stuck matches on sites under 35% availability, mean class availability, and distance flown healthy without a fix.

**Pass marks:**

- A, B and C keep natural HMI and MI at 0.
- B cuts injected 30 s and 60 s HMI on sparse sites by at least half against A. If it doesn’t, the odometry is not the lever and effort should stay on the multi-position filter.
- C keeps 0 natural HMI and loses no more than half of B’s gain.
- D must produce MI. If it doesn’t, the scorer cannot see lying odometry, and that is a scorer gap to fix before trusting any odometry result.

## Review rounds

| Round | What I checked | What changed |
| --- | --- | --- |
| 1 | Every licence read from the repository’s own LICENSE file; every figure re-read at its paper | Found MSCKF-VIO’s licence allows non-profit research only, so it is ruled out. Confirmed xVIO is Apache-2.0 (Caltech) and GeoAnchor is MIT. Fixed an overstated opening line in the comparison |
| 2 | Looked for newer or stronger work, 2023 to 2026 | Added the 2024 JPL and Zurich result that xVIO’s flat-facet range update diverges at altitude over rough terrain, and changed pick 1 to use range-feature initialisation. Added BYU’s real-flight 1.00% drift at 30 m/s, and Hao et al.’s range-VIO with satellite-map fixes, the closest published design to yours |
| 3 | Weak spots in my own reasoning | Put OpenVINS’s NEES figure in its real context (an unmodelled calibration error) and dated the dune figure to the first Kelso run. Checked the rejection table against your takeoff study (64 m vs 53 m). Noted that the table ignores step noise and the heading and scale your filter learns from fixes, so real windows may be somewhat longer after a run of good fixes |

Stopped after round 3, the limit. Still unverified: Hao et al.’s error table, which I could not read, and any range-VIO result flown at 100 m or higher on real hardware. I found none.

## Next experiments

Each one says what would confirm it or rule it out, so the next round can start from here.

1. **The odometry swap test above, on the locked dev set.**
   - *Confirms:* B halves sparse-ground injected HMI against A with natural HMI and MI still 0, and D produces MI.
   - *Rules out:* B changes little. Then odometry is not the lever, and the multi-position filter gets the effort.
2. **Measure real VIO drift at altitude on MARS-LVIG** (downward camera, IMU and RTK at 80 to 130 m, listed in your benchmark-datasets file). Run OpenVINS mono over 60 s windows and fit the scale and heading error.
   - *Confirms:* drift at or under 1% and 0.5 degrees, with position NEES near 3, so model B can be adopted for real.
   - *Rules out:* drift above 2% or NEES far above 3. Then keep the champion’s 3% and 2 degrees, and do not tell the filter better.
3. **Range-feature versus flat-facet range-VIO over relief.** Render 20 Hz frames from `render.py` over badlands and Ozarks at 100 m, with a simulated range finder ray-cast on the DEM, and run xVIO both ways.
   - *Confirms:* range-feature stays under 1% while flat-facet diverges, matching the 2024 study.
   - *Rules out:* both diverge. Then build your own ground-plane odometry using the DEM.
4. **Odometry health switch on dunes and playa.** Run model C on the dune and playa sites with the switch fed by tracked-feature counts, not by the texture gate.
   - *Confirms:* no natural MI in the first seconds after texture is lost, and recovery when good ground returns.
   - *Rules out:* MI appears before the switch fires. Then the health signal needs a lead, for example widening noise as feature counts fall.
5. **Range finder doing both jobs.** Rerun `altimeter_feasibility.py` with model B carrying the terrain profile instead of perfect motion.
   - *Confirms:* refute rates on gentle ground (6 to 52% today) rise when the profile window can grow to 30 s or more.
   - *Rules out:* no gain. Then the range finder’s value is scale for the odometry only.

## Sources

Pages opened for this doc, Dec 22, 2026. Your own code and results come from the public `gnss-denied` branch (README, `sim/s0`, `px4`) and the test-run review in your project files.

- [Delaune, Bayard, Brockers, Range-Visual-Inertial Odometry: Scale Observability Without Excitation (RA-L 2021)](https://arxiv.org/pdf/2103.15215)
- [Delaune et al., xVIO: A Range-Visual-Inertial Odometry Framework](https://arxiv.org/pdf/2010.06677)
- [jpl-x/x repository, Apache-2.0](https://github.com/jpl-x/x)
- [Alberico, Delaune, Cioffi, Scaramuzza, Structure-Invariant Range-Visual-Inertial Odometry (2024)](https://arxiv.org/pdf/2409.04633v1)
- [Geneva et al., OpenVINS: A Research Platform for Visual-Inertial Estimation](https://udel.edu/~pgeneva/downloads/papers/c10.pdf)
- [OpenVINS repository, GPL-3.0](https://github.com/rpng/open_vins)
- [Bayard et al., Vision-Based Navigation for the NASA Mars Helicopter (2019)](https://dartslab.jpl.nasa.gov/References/pdf/2019-mars-heli.pdf)
- [JPL, NASA performs first aircraft accident investigation on another world (Dec 11, 2024)](https://www.jpl.nasa.gov/news/nasa-performs-first-aircraft-accident-investigation-on-another-world/)
- [Stone, Petersen, Peterson, Real-Time Thermal-Inertial Odometry on Embedded Hardware (2026)](https://arxiv.org/pdf/2603.02114)
- [Hao et al., Range-Visual-Inertial Odometry with Coarse-to-Fine Image Registration Fusion (Drones 2023)](https://www.mdpi.com/2504-446X/7/8/540)
- [Delmerico and Scaramuzza, A Benchmark Comparison of Monocular VIO Algorithms for Flying Robots (ICRA 2018)](https://scispace.com/pdf/a-benchmark-comparison-of-monocular-visual-inertial-odometry-168jcq0ww2.pdf)
- [Jeon, Jung, Myung, Run Your Visual-Inertial Odometry on NVIDIA Jetson (RA-L 2021)](https://arxiv.org/pdf/2103.01655)
- [George et al., Visual-Inertial Odometry Using High Flying Altitude Drone Datasets (Drones 2023)](https://mdpi.com/2504-446X/7/1/36)
- [Choi, OpenVIO (2026)](https://arxiv.org/pdf/2610.41671)
- [Günel, Knowing When You Do Not Know: Sequential Map-Anchored Visual Localization (2026)](https://arxiv.org/pdf/2612.00042) and [GeoAnchor code, MIT](https://github.com/YusufGUNEL/GeoAnchor)
- [Sivalingam and Hagen, Integrated Vision-Aided Inertial Navigation with Orthophoto Matching on a Fixed-Wing UAV (2026)](https://www.mdpi.com/2673-4591/126/1/3)
- [Kinnari, Verdoja, Kyrki, GNSS-denied geolocalization of UAVs by visual matching (2021)](https://arxiv.org/pdf/2103.14381)
- [Hesch et al., Consistency Analysis and Improvement of Vision-aided Inertial Navigation (T-RO 2014)](https://www-users.cse.umn.edu/~stergios/papers/TRO_2014_OC_VINS_Joel_Dimitris_Sean.pdf)
- [Honegger et al., PX4Flow open-source optical flow camera (ICRA 2013)](https://scispace.com/pdf/an-open-source-and-open-hardware-embedded-metric-optical-kuvbhck417.pdf)
- [PX4 v1.18, Optical Flow](https://docs.px4.io/v1.18/en/sensor/optical_flow)
- [PX4 v1.17, Visual Inertial Odometry](https://docs.px4.io/v1.17/en/computer_vision/visual_inertial_odometry)

Licences for ROVIO, Basalt, SVO Pro, Kimera-VIO, VINS-Fusion, VINS-Mono and MSCKF-VIO were read from each repository’s LICENSE file.
