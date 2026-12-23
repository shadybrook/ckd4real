# From-scratch GNSS-denied navigation stack

Dec 23, 2026 · @Chintan Dedhia

## Summary

Most of the stack is already your own code. The outside pieces today are about 20 OpenCV functions, pymavlink for messages, PX4 v1.18 as the flight stack, and the NAIP and 3DEP data. The biggest missing part is real motion estimation: the VIO exists only as a simulated model, so writing it yourself is not a choice but the next large build.

- **Write yourself now:** the matcher kernels (replacing OpenCV), a small MAVLink encoder (replacing the LGPL pymavlink), the camera model and calibration, camera-to-IMU timing, the map pipeline’s inverse projection and datum step, and motion estimation, starting with gyro-compensated downward optical flow rather than full VIO.
- **Already yours, keep going:** the navigation filter, the multi-position filter, the health checks and protection level, the locked exam.
- **Keep for now:** numpy in the research code, and PX4 as the flight controller. Your own autopilot is a separate, later project; your output already stays independent of PX4, so the seam is ready.
- **Writing it yourself fixes licences, not patents.** A University of Minnesota patent on the MSCKF family of visual-inertial filters, [US9766074](https://patents.google.com/patent/US9766074) (priority 2008), is listed by Google as active. A from-scratch MSCKF could still fall under it in the US. Get a patent attorney’s view before that part ships.
- **Two things found in your own code along the way:** the 6 m map-error term in the protection level is NAIP’s 95% accuracy figure, not a bound for a 1-in-10,000 risk, and your own map certificate measured a 9.5 m offset at the Ozarks site. And the maps are in NAD83 UTM while PX4 takes WGS84, which differ by up to 1 to 2 m in the US.

Code read at `shadybrook/ckd4real`, branch `gnss-denied`, commit `8bbeeb8`.

## Part by part

| Part | Your code today | Outside code today | Write it yourself? | Effort (my estimate) |
| --- | --- | --- | --- | --- |
| 1 Camera model and image formation | Pinhole frames, ray-cast renderer | OpenCV remap, resize, blur | Yes | 1 to 2 weeks |
| 2 Image-to-map matching | LCN, NCC, margin gates, edge channels, fused rule | OpenCV matchTemplate, findTransformECC, Sobel, phaseCorrelate | Yes | 1 week in numpy, 2 to 3 weeks in C |
| 3 Motion between fixes | Simulated VIO only | None yet | Yes, optical flow first | 2 to 3 weeks for flow, 3 to 6 months for full VIO |
| 4 State estimation | Own Kalman filter, conflict memory, doubt, multi-position prototype | numpy | Already yours | Small steps |
| 5 Integrity | PL, MI and HMI, locked exam | None | Already yours | As in the integrity research |
| 6 Timing and sync | None | None | Yes | 1 to 2 weeks |
| 7 Map preparation | Own STAC search, own UTM, own TIFF reader, map certificate | Planetary Computer data | Yes, add inverse and datum | Days |
| 8 Flight-controller interface | sih.py | pymavlink, PX4 | Encoder yes, PX4 keep | Days for the encoder |

### 1. Camera model and image formation

**Physics.** A nadir camera is a pinhole: a ground point projects through the intrinsics K and the pose \[R|t\]. Ground sample distance is height times pixel pitch over focal length. Real lenses add radial and tangential distortion. A rolling-shutter sensor exposes each row at a different time, and motion during exposure smears by body rate times exposure.

**Problems already solved, and how.**

- Calibration from a printed flat pattern seen at a few angles: a closed-form solution from the plane-to-image homographies, then a maximum-likelihood refinement with two radial terms. RMS reprojection fell to about 0.3 px on a real camera ([Zhang 2000](https://www-users.cse.umn.edu/~hspark/CSci5980/zhang.pdf)).
- Rolling shutter: integrate the IMU across the readout and keep only the mid-readout pose and velocity in the state. In simulation, treating the camera as global shutter gave 5.4 m position RMSE against about 0.45 m with the model ([Li and Mourikis](https://intra.ece.ucr.edu/~mourikis/papers/LiI2014JRR_RS.pdf)).

**Your code.** `frames.py` has the ENU, body and OpenCV camera frames with pinhole projection. `render.py` ray-casts every pixel onto the DEM and adds optics blur, vignetting, auto-exposure and noise. It has no lens distortion, rolling shutter or motion blur.

**Decision.** Write it yourself: a distortion model, Zhang calibration and a rolling-shutter row-time model in numpy are a few hundred lines. Keep OpenCV’s calibration only as the answer key.

**Test.** Calibrate the same 20 pattern images with yours and with OpenCV: focal length within 0.1%, principal point within 0.5 px and RMS reprojection within 0.02 px of OpenCV.

### 2. Image-to-map matching

**Math.** Zero-mean normalised cross-correlation (NCC) is invariant to brightness gain and offset. It can be computed fast with an FFT for the numerator and running-sum tables for the local mean and energy ([Lewis, Fast Normalized Cross-Correlation](https://scribblethink.org/Work/nvisionInterface/nip.html)). Sub-pixel refinement by enhanced correlation coefficient (ECC) maximisation is also invariant to bias and gain ([Evangelidis and Psarakis 2008](https://www.academia.edu/5287415/Parametric_Image_Alignment_Using_Enhanced_Correlation_Coefficient_Maximization)). The inverse compositional form of Lucas-Kanade precomputes the Hessian once per template, which makes each iteration cheap ([Baker and Matthews 2004](https://www.andrew.cmu.edu/course/42-731/handouts/Baker&Matthews.pdf)).

**Problems already solved, and how.** Tomahawk’s scene matcher (DSMAC) faced your exact problems decades ago ([Irani and Christ 1994](https://secwww.jhuapl.edu/techdigest/Content/techdigest/pdf/V15-N03/15-03-Irani.pdf)):

- **Lighting and season change:** remove local average brightness and binarise both images; analysts measured how much of a scene was unstable (foliage, shadow) and predicted when a map would stop working. Your local contrast normalisation and map certificate are the same two ideas.
- **False fixes:** the earlier version required two of three frames to agree with inertial motion; the later one shifted each frame’s correlation surface by the inertial motion and summed them, so the true peak builds up and sidelobes cancel. The paper says the summing version far outperformed the voting one. That is your sequence-matching prototype, and it is the published answer to stuck wrong matches over sparse ground.

**Your code.** `matcher_v2.py` (LCN, NCC over 60 m, runner-up margin, ECC), `matcher_struct.py` (8 edge-direction channels) and `frontend.py` (fusion rule). OpenCV supplies matchTemplate, findTransformECC, Sobel, GaussianBlur, phaseCorrelate and warpAffine.

**Decision.** Write the kernels yourself. They are a short list of well-defined operations. Your own version can be ported to C for the onboard computer with the same numbers, and every line is yours to certify. Keep learned matchers out of the core: GIM’s weights are research-only and SuperPoint’s are non-commercial (from the learned-matcher research).

**Test.** On the saved patches of the dev flights, your correlation surface equals OpenCV’s within 1e-5 everywhere and ECC lands within 0.01 px. Then rescore dev: every frame accepted or refused exactly as before. Only then run the locked exam.

### 3. Motion estimation between fixes

**Physics.** An accelerometer bias b integrates twice into an error of ½·b·t². A tilt error δθ leaks gravity as g·δθ, which does the same. So 1 mg of bias, or about 1 mrad of tilt, gives roughly 18 m after 60 s. An IMU alone cannot bridge the gaps between your fixes; it needs a velocity measurement. A nadir camera gives one: translational image flow, after removing the flow caused by rotation, times height over focal length is ground velocity. Its error scales with the height error.

**Problems already solved, and how.**

- **Optical flow velocity:** PX4Flow ran block matching at 250 Hz on a microcontroller, subtracted gyro rotation and scaled by distance from a rangefinder. Indoors its start and end points were 0.25 m apart after a 28.44 m square ([Honegger et al.](https://scispace.com/pdf/an-open-source-and-open-hardware-embedded-metric-optical-kuvbhck417.pdf)).
- **Full VIO:** the MSCKF keeps a sliding window of past camera poses and uses each tracked feature as a constraint between them without putting the feature in the state. On a 3.2 km drive it ended about 10 m off (0.31%), at 14 Hz on one core ([Mourikis and Roumeliotis 2007](https://intra.ece.ucr.edu/~mourikis/papers/MourikisRoumeliotis-ICRA07.pdf)). Preintegration combines the IMU samples between keyframes into one constraint on the rotation manifold ([Forster et al.](https://arxiv.org/abs/1512.02363)).
- **Overconfidence:** re-evaluating Jacobians at the newest estimate lets the filter gain false information in directions it cannot observe. The fix is to linearise at the first estimate ([Huang, Mourikis and Roumeliotis](https://intra.ece.ucr.edu/~mourikis/papers/HuangMourikisRoumeliotis2008.pdf)).
- **IMU noise model:** the Allan deviation curve of a still IMU log gives angle random walk, bias instability and rate random walk from its slopes ([MathWorks](https://ch.mathworks.com/help/nav/ug/inertial-sensor-noise-analysis-using-allan-variance.html)).

**Your code.** The VIO is a simulated increment with heading and scale error, and your filter estimates both. The README shows availability depends on VIO quality (1% and 0.5 deg against 3% and 2 deg). No real VIO exists yet.

**Outside options.** [OpenVINS](https://github.com/rpng/open_vins) is GPL-3, so shipping it would force your software open. [Basalt](https://github.com/VladyslavUsenko/basalt) is BSD-3 and fine as a reference. PX4 can also fuse optical flow itself.

**Decision.** Write it yourself, simplest physics first: velocity from frame-to-frame NCC on the downward camera (your matcher kernel again), gyro compensation and height from baro and DEM, fused with the IMU in an error-state filter ([Solà](https://arxiv.org/abs/1711.02508v1)). Full VIO comes later, after a patent check (see Licences and patents).

**Test.** On real flights with IMU logs (AerialVL, from the benchmark research), drift per km within 1.5 times Basalt’s on the same sequences, and filter consistency (NEES) inside its 95% band. In simulation, scale error under the 1% your filter assumes.

### 4. State estimation and filtering

**Math.** A Kalman filter is optimal for linear Gaussian errors. Map matching is not: ambiguous ground gives several peaks. A grid Bayesian (point-mass) filter keeps the whole multi-peak density. Over 100 x 100 km of Swedish terrain it converged from a 1000 m start to a 12.2 m median error and approached the Cramér-Rao bound once its grid was fine, but its cost grows fast with state size ([Bergman 1999](https://rt.isy.liu.se/research/reports/Ph.D.Thesis/PhD579.pdf)).

**Your code.** `estimator.py` is your own numpy filter over position, VIO heading and scale, with chi-square gating, conflict memory and doubt. The multi-position prototype cut 45 s stuck-match hazards from 1,053 to 94 on dev; it is not pushed yet.

**Decision.** Already yours. Add a 15-state error-state INS once a real IMU arrives, and a point-mass filter only for finding yourself again after a long outage. One caution: PX4’s EKF2 then fuses your already-filtered output as if each fix were independent, so it will trust it more than it should. Inflate the sigma you send, or send less-filtered fixes.

**Test.** Monte Carlo consistency: mean NEES inside its chi-square band, as in the Huang and Li papers above.

### 5. Integrity and fault detection

**Math.** Aviation’s advanced RAIM builds the protection level from a fault-free term plus one term per fault hypothesis, each weighted by its prior probability, and solves for the level where the total risk meets the budget ([Blanch et al. 2012](https://web.stanford.edu/group/scpnt/gpslab/pubs/papers/Blanch_et_al_IONGNSS_2012_v2.pdf)).

**Your code.** PL = 6 sigma + 6 m map bias, MI and HMI, a locked exam. All yours.

**Finding.** The 6 m is NAIP’s spec, which is a 95% figure (6 m before 2016, 4 m from 2016, per the [NAIP information sheet](https://www.fsa.usda.gov/sites/default/files/documents/naip_infosheet_2017.pdf)). A 95% figure is not a bound at a 1e-4 risk. Your own certificate logs show a 9.5 m offset between Ozarks archive years and 3.3 m at kelso\_mixed against 2018. Check that the map-certificate widening covers every site, or carry the map term per site.

**Decision.** Keep it yours. No outside code fits this better. The integrity research already ranks the fault term as the top gap.

**Test.** Zero HMI on the locked exam, natural and injected, with the fault term in place.

### 6. Timing and sensor sync

**Physics.** A time offset Δt moves a fix by speed times Δt, plus height times body rate times Δt through tilt. Offsets of tens of milliseconds are typical. In simulation, ignoring one gave 54.6 m north RMSE against 8.1 m when it was estimated online as one more filter state ([Li and Mourikis](https://intra.ece.ucr.edu/~mourikis/papers/Li2014IJRR_timing.pdf)).

**Your code.** None yet. PX4 stamps MAVLink fixes by arrival time; its internal message carries a separate sample time ([AuxGlobalPosition](https://docs.px4.io/v1.18/en/msg_docs/AuxGlobalPosition)).

**Decision.** Write it yourself. It is mostly a hardware choice: a camera trigger or strobe line captured by a timer on the same clock as the IMU, plus the online offset state.

**Test.** Blink an LED the camera can see from an IMU-timed pin. The measured offset is under 1 ms, and the online estimate agrees with it.

### 7. Map preparation

**Physics and geodesy.** NAIP is leaf-on imagery at 1 m standard, 0.5 to 0.6 m as a buy-up, with the accuracy above ([NAIP information sheet](https://www.fsa.usda.gov/sites/default/files/documents/naip_infosheet_2017.pdf)). The 3DEP 1/3 arc-second DEM is about 0.82 m RMSE vertically as of 2022 ([USGS](https://usgs.gov/faqs/what-vertical-accuracy-3d-elevation-program-3dep-dems)). NAD83(2011) and WGS84 differ by up to 1 to 2 m in the continental US ([Penn State GEOG 862](https://courses.ems.psu.edu/geog862/node/1804)).

**Your code.** `fetch_sites.py` already does its own STAC search on the Planetary Computer, its own forward transverse Mercator (Snyder, GRS80) and its own TIFF reader. `certify_maps.py` measures which ground held still.

**Finding.** The maps are in NAD83 UTM. PX4 takes WGS84 latitude and longitude. A flight fix needs the inverse projection plus a datum step, or it carries a 1 to 2 m bias that no gate can see.

**Decision.** Keep writing it yourself. Add the inverse transverse Mercator and the datum transform, and use an established converter only as the answer key.

**Test.** 10,000 random points through forward and inverse projection come back within 1 mm. Datum shifts at the 25 exam sites agree with the NGS tools within 5 cm.

### 8. Flight-controller interface and the flight controller

**Your code.** `px4/sih.py` talks to PX4 through [pymavlink](https://github.com/ArduPilot/pymavlink), which is LGPL-3 (its generated code is MIT). [PX4](https://github.com/PX4/PX4-Autopilot) is BSD-3. The MAVLink message definitions and generated C library are MIT ([mavlink.io](https://mavlink.io/en/)).

**Decision.**

- **Write the encoder yourself.** You send two or three message types. A small encoder built from the MIT definitions takes days and removes the LGPL dependency.
- **Keep PX4 for now.** An autopilot is a separate project: attitude estimation, control (for example geometric control on SE(3), [Lee, Leok and McClamroch 2010](https://arxiv.org/abs/1003.2005v2)), failsafes and years of flight testing. Your README already keeps your output independent of PX4, so replacing it later changes nothing upstream. The PX4 notes also show why its behaviour must be understood first: in its default mode it jumped onto a rejected fix after 8 s.

**Test.** Your encoder’s bytes equal pymavlink’s for 10,000 random messages, and the PX4 jump test in `agp_backdoor.py` gives the same results with it.

## Licences and patents

Writing code yourself removes copyright and licence terms. It does not remove patents: a patent covers the method, however it is coded.

| Piece | Licence or right | What it means for you |
| --- | --- | --- |
| OpenCV 4.5 and later | Apache-2.0, with a patent grant from contributors ([OpenCV](https://opencv.org/opencv-is-to-change-the-license-to-apache-2/)) | Fine to keep; replacing it is for control and porting, not legal need |
| pymavlink | LGPL-3 or later; generated code MIT | Replace with your own encoder |
| MAVLink definitions, C library | MIT | Free to build on |
| PX4 | BSD-3 | Closed software on top is fine |
| OpenVINS | GPL-3 | Avoid in a product |
| Basalt | BSD-3 (some third-party parts differ) | Fine as a reference |
| GIM, SuperPoint, DINOv3 weights | Research-only, non-commercial, military use banned (learned-matcher research) | Keep out of the product |
| Caltech season transform | Patent pending, no code licence (learned-matcher research) | Study only |
| UMN [US9766074](https://patents.google.com/patent/US9766074), “Vision-aided inertial navigation” | Patent, priority 2008, listed as active | Claim 1 covers using feature tracks as constraints between past poses without storing the features: the MSCKF idea. Filed 2009, so likely in force to about 2029 (my estimate, not checked) |
| UMN observability-constrained VINS | Patent issued per the [UMN licensing page](https://license.umn.edu/product/observability-constrained-vision-aided-inertial-navigation-oc-vins) (application 14/186,597) | Touches the consistency fix in part 3 |

These are US patents. I didn’t check Indian or other filings, and this is not legal advice.

## Recommended build order

Ordered by how much risk each step removes for its effort, with each step building on the one before.

1. **MAVLink encoder.** Days; removes the only copyleft dependency.
2. **Matcher kernels in numpy.** A week; proven identical frame by frame on dev, then the locked exam.
3. **Map datum and inverse projection.** Days; removes a likely 1 to 2 m hidden bias before any real flight.
4. **Per-site map term in the PL.** Days; closes the 9.5 m Ozarks gap.
5. **Camera model, distortion and calibration.** 1 to 2 weeks; needed before real footage.
6. **Timing design and LED test.** 1 to 2 weeks; decide the trigger wiring before hardware is fixed.
7. **Optical-flow velocity plus error-state INS.** 2 to 3 weeks; replaces the simulated VIO with something real.
8. **C or C++ port of the onboard path** (matcher, filter, health checks) with small fixed-size matrices. Weeks.
9. **Full VIO.** Months, after a patent attorney’s view.
10. **Your own flight controller.** Last, as its own project.

## Review rounds

**Round 1, every claim against its source.** I opened each licence page and paper cited here. Changes: NAIP’s spec turned out to be a 95% figure, and 4 m since 2016, which led to the PL finding; your fetch code turned out to already do its own projection and TIFF reading, so part 7 moved from “write” to “extend”.

**Round 2, what was missing.** I looked for patents, not only licences, and found the UMN MSCKF patent and the observability-constrained one. I added the DSMAC history, which turned out to be the clearest published answer to stuck matches. I added the double-fusion caution in PX4 and the NAD83 to WGS84 datum step.

**Round 3, what I can’t stand behind.** I couldn’t open the Mahony complementary-filter paper (the page blocked me), so it is left out. I found nothing citable on how DO-178C treats reused open-source code, so certification is mentioned only as a reason, not a rule. The patent’s expiry is my estimate from its filing year. Effort figures are my estimates. I stopped here because this round added nothing new to the plan itself.

## Next experiments

1. **OpenCV-free matcher replay.** Run your own kernels on the saved dev patches. Confirmed if every frame is accepted or refused exactly as before and fixes agree within 0.01 px. Ruled out if any frame flips; find the numerical cause before switching.
2. **Datum audit at the 25 exam sites.** Compute the NAD83(2011) to WGS84 shift at each site. Confirmed as needed if any site shifts more than 0.5 m. Ruled out if all are under 0.1 m.
3. **Per-site map term.** Rescore dev with the map term taken from each site’s certificate offset. Confirmed if misleading outputs fall with under 1 point of availability lost. Ruled out if nothing changes, meaning the current widening already covers it.
4. **Optical-flow velocity in your own renderer.** Frame-to-frame NCC on consecutive rendered frames, gyro-compensated, scaled by DEM height. Confirmed if scale error stays under 1% at good sites. Ruled out if over 3%, the level your README shows hurting availability.
5. **MAVLink encoder.** Byte-identical to pymavlink on 10,000 random messages and the same PX4 jump-test results. Ruled out only by a framing bug, which the comparison will name.

## Sources

- Code: `shadybrook/ckd4real`, branch `gnss-denied`, commit `8bbeeb8`, and the other GNSS research files in the project folder
- [Zhang 2000, camera calibration](https://www-users.cse.umn.edu/~hspark/CSci5980/zhang.pdf)
- [Li and Mourikis, rolling-shutter VIO](https://intra.ece.ucr.edu/~mourikis/papers/LiI2014JRR_RS.pdf)
- [Li and Mourikis, online temporal calibration](https://intra.ece.ucr.edu/~mourikis/papers/Li2014IJRR_timing.pdf)
- [Lewis, Fast Normalized Cross-Correlation](https://scribblethink.org/Work/nvisionInterface/nip.html)
- [Evangelidis and Psarakis 2008, ECC](https://www.academia.edu/5287415/Parametric_Image_Alignment_Using_Enhanced_Correlation_Coefficient_Maximization)
- [Baker and Matthews 2004, Lucas-Kanade 20 years on](https://www.andrew.cmu.edu/course/42-731/handouts/Baker&Matthews.pdf)
- [Irani and Christ 1994, Tomahawk scene matching](https://secwww.jhuapl.edu/techdigest/Content/techdigest/pdf/V15-N03/15-03-Irani.pdf)
- [Honegger et al., PX4Flow](https://scispace.com/pdf/an-open-source-and-open-hardware-embedded-metric-optical-kuvbhck417.pdf)
- [Mourikis and Roumeliotis 2007, MSCKF](https://intra.ece.ucr.edu/~mourikis/papers/MourikisRoumeliotis-ICRA07.pdf)
- [Forster et al., on-manifold preintegration](https://arxiv.org/abs/1512.02363)
- [Huang, Mourikis and Roumeliotis, EKF SLAM consistency](https://intra.ece.ucr.edu/~mourikis/papers/HuangMourikisRoumeliotis2008.pdf)
- [Solà, error-state Kalman filter](https://arxiv.org/abs/1711.02508v1)
- [MathWorks, Allan variance](https://ch.mathworks.com/help/nav/ug/inertial-sensor-noise-analysis-using-allan-variance.html)
- [Bergman 1999, point-mass terrain navigation](https://rt.isy.liu.se/research/reports/Ph.D.Thesis/PhD579.pdf)
- [Blanch et al. 2012, ARAIM](https://web.stanford.edu/group/scpnt/gpslab/pubs/papers/Blanch_et_al_IONGNSS_2012_v2.pdf)
- [Lee, Leok and McClamroch 2010, geometric quadrotor control](https://arxiv.org/abs/1003.2005v2)
- [NAIP information sheet 2017](https://www.fsa.usda.gov/sites/default/files/documents/naip_infosheet_2017.pdf)
- [USGS, 3DEP vertical accuracy](https://usgs.gov/faqs/what-vertical-accuracy-3d-elevation-program-3dep-dems)
- [Penn State GEOG 862, NAD83 and WGS84](https://courses.ems.psu.edu/geog862/node/1804)
- [PX4 AuxGlobalPosition message](https://docs.px4.io/v1.18/en/msg_docs/AuxGlobalPosition)
- [OpenVINS](https://github.com/rpng/open_vins), [Basalt](https://github.com/VladyslavUsenko/basalt), [pymavlink](https://github.com/ArduPilot/pymavlink), [MAVLink](https://mavlink.io/en/), [PX4](https://github.com/PX4/PX4-Autopilot), [OpenCV licence change](https://opencv.org/opencv-is-to-change-the-license-to-apache-2/)
- [US9766074](https://patents.google.com/patent/US9766074), [UMN OC-VINS licensing page](https://license.umn.edu/product/observability-constrained-vision-aided-inertial-navigation-oc-vins)
