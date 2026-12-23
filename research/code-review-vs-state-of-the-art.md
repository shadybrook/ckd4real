# GNSS-denied navigation: independent code review against the state of the art

Dec 23, 2026 · for Chintan · code read at `shadybrook/ckd4real`, branch `gnss-denied` @ `8bbeeb8` and `s1/closed-loop` @ `81254e2` (read-only clone, nothing pushed, no session messaged)

## The short answer

The code is careful and honest, and the exam around it (locked scorer, truth hidden from the system, dev/test split, render checks) is already industry-level practice. The biggest weakness I found is one the exam cannot see: **a wrong fix that drifts away slowly gets followed while the system still calls itself healthy.** In synthetic flights, the champion filter gives 0 hazardous outputs when a wrong match jumps to 30 m, but hazardous outputs in 20 of 20 flights when the same 30 m is reached as a slow drift. Two more problems carry real-world weight: the protection level assumes fix errors are independent from frame to frame, and the exam always keeps the true position inside the matcher’s search window, which the closed loop will not.

**Top three fixes:**

1. Add slow-drift (ramp) wrong fixes to the threat model, and test the innovation sequence over a window, not one frame at a time.
2. Bound time-correlated fix error in the protection level (a bias state, or an overbound from measured correlation).
3. Make the search window follow the filter’s own uncertainty, and score a variant of the exam where the window is centred on the filter, as in S1.

## What I read, and what I couldn’t reach

- **Read in full:** `estimator.py`, `nav_system.py`, `gates.py`, `frontend.py`, `matcher_v2.py`, `matcher_struct.py`, `navfix.py`, `relevel.py`, `attitude.py`, `evaluate_gauntlet.py`, `gauntlet.py`, `run_s0.py` (flight and prior), `sites.py`, `swarm.py`, `data/certify_maps.py`, `px4/agp_backdoor.py`, and on `s1/closed-loop`: `geo.py`, `online.py`, `chain.py`, `test_online.py`. README sections on the filter, gauntlet and rounds 1 to 7.
- **Read for alignment:** every other file in `gnss/` (test-run review, sim realism plan, learned matchers, benchmarks, integrity standards, cooperative localization).
- **Ran:** synthetic flights through the champion filter itself (`estimator.run_filter` with the champion’s settings, no rendering). Scripts are in `gnss/code-review-probes/`.
- **Couldn’t reach:** the multi-position filter (`gd-mht`) and sequence matching (`gd-seq`) work, which is not pushed; the S1 loop script that sends fixes to PX4 (not in `s1/closed-loop`); anything that needs OpenCV, because it isn’t installed here and installing what the project’s lock file lists needs your yes. So I did not re-render or re-score the locked exam.

## Findings, ranked by impact

| # | Finding | Where | Impact | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Slow-drift wrong fixes are followed while healthy; the exam injects only constant offsets | `estimator.py` 256-286; `evaluate_gauntlet.py` 80-96 | High | Probe: ramp gives HMI in 20/20 flights, jump gives 0 |
| 2 | Protection level assumes white fix errors | `estimator.py` 274-292 | High | Probe: 3 m error correlated over 30 s gives 29% misleading outputs with a 2 m map bound |
| 3 | Exam’s search window always contains the truth; closed loop won’t | `run_s0.py` 69-75, 91; `navfix.py` 113; `chain.py` 24; `online.py` 32-36 | High for S1 onward | Read: prior error under about 42 m, window radius 60 m |
| 4 | In a hover or slow flight the system can never confirm itself | `estimator.py` 81-130, 161-177; `nav_system.py` 14-17 | High for the S1 hold | Probe: 0 of 600 fixes used at 0 to 0.5 m/s from a 25 m start |
| 5 | Map bound is a relative inter-year offset, not an absolute error; datum gap to WGS84 | `certify_maps.py` 12-14, 55-62, 104-109; `geo.py` 17 | High for real flights, low in sim | Read; NGS-based teaching page: NAD83 vs WGS84 up to 1 to 2 m |
| 6 | Swarm hang after the first site: likely fork after OpenCV threads | `swarm.py` 100, 133-136 | Medium (blocks evidence) | Read; not reproduced |
| 7 | Promotion decided on one injection placement, seeded by name length | `evaluate_gauntlet.py` 151 | Medium | Read; doubt passed by 0.005 points |
| 8 | Conflict memory’s trust never ages | `estimator.py` 161-166, 177 | Medium (availability) | Read |
| 9 | Takeover keeps heading, scale and attitude learned under the old story | `estimator.py` 264-268 | Medium | Read |
| 10 | S1 may count VIO twice | `chain.py` 50-82; loop script not pushed | Medium, to check | Read |
| 11 | Small-angle VIO model | `estimator.py` 218-221 | Low | Read |
| 12 | Plain covariance update, not Joseph form | `estimator.py` 282-285 | Low | Read |
| 13 | float32 coordinates in raster sampling | `world.py` 59-64; `navfix.py` 31-37 | Low (fine in site-local metres) | Read |
| 14 | Test gaps | `test_estimator.py`, `test_online.py` | Medium | Read |

### 1. Slow-drift wrong fixes get followed (High)

**Where:** the innovation gate tests each fix alone (`estimator.py` 256-262). The exam’s injection puts every wrong fix at truth plus a constant offset (`evaluate_gauntlet.py` 90-91), so it never tries a drift.

**Why it matters:** a fix that moves a little further off each frame always looks close to where the filter already is, so every frame passes the gate, and the filter’s own heading and scale states soak up the drift as if it were VIO error. Classic aviation integrity work names this exact case: snapshot innovation monitors “respond poorly to faults that build up gradually” (Tanil, Khanafseh, Joerger and Pervan, ION GNSS+ 2018). A matcher creeping along a repeated texture, a map seam, or a filter-centred window that drags its own matches (finding 3) can all produce one.

**Evidence (synthetic, champion settings, 20 flights of 5 minutes, a fix every frame, wrong fixes replacing good ones as the exam does):**

| Wrong fix | Hazardous outputs | Misleading outputs | Flights with a hazard |
| --- | --- | --- | --- |
| Jumps to 18 m, held 60 s | 0 | 0 | 0/20 |
| Jumps to 30 m, held 60 s | 0 | 0 | 0/20 |
| Drifts to 18 m over 60 s | 621 | 1,996 | 20/20 |
| Drifts to 30 m over 120 s | 2,379 | 4,006 | 20/20 |
| Drifts to 30 m over 30 s | 508 | 1,016 | 19/20 |

During a 0.1 m/s drift the filter reported a 4.3 m protection level while 20 m off, with its scale estimate still inside 2%.

**Suggested fix:**

- Add ramps (0.1 to 1 m/s, 30 to 120 s) to the threat model. That is a scorer change, so it’s your decision; a dev-only stress script like `stress_stuck.py` can come first.
- Add a sequential test on the innovations (sum of whitened innovations over a window, or a CUSUM), as in Tanil et al. 2018. A naive version I tried (window of 40 used fixes, 2-dof chi-square at 99.9%) cut drift hazards by 79 to 100% and never false-alarmed on white noise, but it doesn’t close the hole and costs availability under correlated error. It needs a recovery step on alarm, which is exactly what the multi-position filter could provide.
- Bound how far the heading and scale states may move per km against the VIO spec, so they can’t absorb a drift larger than the VIO can produce.

### 2. The protection level assumes independent fix errors (High)

**Where:** each fix is fused with a white 1 m sigma (`estimator.py` 247, 282-285); the PL is 6 sigma plus the map term (289-292). Adaptive fix noise (274-281) learns only from accepted innovations, which look small when the filter follows a slow error.

**Why it matters:** at 2 Hz with 80 m patches, neighbouring fixes share most of their ground, and real matcher error from season, relief or orthorectification varies over hundreds of metres, not frame to frame. Fusing 20 such fixes shrinks sigma as if they were independent. The README’s own west\_virginia result (7 m median error while available, step 2) is likely this effect. García Crespillo, Langel and Joerger (IEEE TAES 2023) show how to bound Kalman filter error under Gauss-Markov errors with uncertain parameters.

**Evidence (synthetic, 20 flights, 12,000 outputs each row):**

| Fix error | Map bound | Median PL | Misleading | Hazardous |
| --- | --- | --- | --- | --- |
| white 1 m | 2 m | 4.3 m | 0 | 0 |
| 3 m correlated over 30 s | 2 m | 4.9 m | 3,459 | 0 |
| 3 m correlated over 30 s | 6 m | about 9 m | 308 | 0 |
| 4 m correlated over 60 s | 2 m | 4.9 m | 6,139 | 59 |
| 4 m correlated over 60 s | 6 m | about 9 m | 1,562 | 59 |

The real exam shows 0 misleading outputs, so its fix errors are mostly white or constant today. The point is that nothing in the code bounds the part that isn’t.

**Suggested fix:** measure the correlation of fix error on real logs first (next experiment 3). Then either add a Gauss-Markov bias state for the matcher (2 states, time constant set by distance flown), or count fixes by independent ground for the covariance update, and overbound with the measured sigma and time constant as in García Crespillo et al. 2023.

### 3. The exam’s search window always contains the truth (High for S1 onward)

**Where:** flights are rendered with the prior equal to truth plus a smooth offset of at most about 32 m east and 27 m north (`run_s0.py` 69-75, 91). The matcher searches 60 m around that prior (`navfix.py` 113). In S1 the window is centred on the filter’s own prediction (`online.py` 32-36) with the same fixed 60 m (`chain.py` 24).

**Why it matters:** in every exam flight the true place is inside the window, so a wrong match only has to beat the truth. In closed loop, once the filter is 60 m or more off (README: when stuck matches got in, the filter’s sigma had a median of 16 m in step 1 and its PL a median of 111 m in round 3), the truth is outside, the “runner-up” margin is measured only among wrong places, and a wrong filter centres the next window on its own error. Sizing the search region from the filter’s own covariance is the standard answer. This also links to the S1 symptom that PX4 stayed 4 to 6 m from our filter: the feedback path is new and untested.

**Suggested fix:** set the radius to at least 4 sigma of the filter (capped by compute), refuse a fix when the window can’t cover 4 sigma, and score a dev variant of the exam with filter-centred windows (the S1 chain can already produce such flights offline).

### 4. Hover and slow flight can’t confirm (High for the S1 hold)

**Where:** every “independent ground” rule counts metres of odometry travel: `confirmed()` (81-97, 80 m in the champion), doubt (100-130) and conflict (161-177).

**Why it matters:** S1’s requirement is a 5-minute hold. Hovering over the same patch gives no new independent evidence, which is right, but it means the system can never get healthy from an uncertain start, and can’t recover if it goes unhealthy.

**Evidence (synthetic):** from a 25 m start, 0 of 600 fixes were used at 0 and 0.5 m/s (all “unconfirmed”), against 520 at 2 m/s and 583 at 10 m/s. From a 1 m healthy start, a hover stayed healthy through a 60 s fix gap.

**Suggested fix:** state it as a rule: S1 starts healthy (known takeoff point) or flies an acquisition leg of at least 160 m before the hold. Don’t relax the travel rule with time, because a camera in a hover really is looking at the same evidence.

### 5. Map bound is relative, and the datum isn’t WGS84 (High for real flights)

**Where:** certification compares the map against up to two other NAIP years and uses the median tile shift; tiles shifting 15 m or more are dropped; the bound is max(2 m, 1.5 × worst pair offset + 1 m) (`certify_maps.py` 12-14, 55-62, 104-109). Seven sites sit at the 2 m floor. `geo.py` 17 treats site metres as NAD83 UTM.

**Why it matters:** in simulation the world image is also NAIP, so the relative offset is the right quantity. In flight, truth is WGS84: NAIP years can share the same error, the median hides local tiles that are off more, dropping large shifts biases the bound low, and NAD83 and WGS84 differ by up to 1 to 2 m in the continental US (Penn State GEOG 862, from NGS). A 2 m bound can be used up by the datum alone.

**Suggested fix:** for anything past simulation, use max(certificate, absolute spec) plus a datum term, or transform to the flight datum with NGS’s tools; take the worst counted tile instead of the median; and count a dropped big-shift tile against certification.

### 6. Swarm hangs after the first site (Medium)

**Where:** `swarm.py` makes a new worker pool per site (135) after the parent has run OpenCV itself for certification (100), with OpenCV threads limited only inside workers.

**Why it matters:** forking a process that already started OpenCV’s thread pool is a known deadlock: children inherit a locked pool and wait forever. That fits the symptom exactly: the first site works, every worker idles on the second, and one site per process works. I couldn’t reproduce it here (no OpenCV), so this is a likely cause, not a proven one.

**Suggested fix:** call `cv2.setNumThreads(1)` in the parent at import, or use `multiprocessing.get_context("forkserver")` (or spawn) for the pools.

### 7. One injection placement decides promotions (Medium)

**Where:** the exam’s injection seed is `[INJ_SEED, loop index, len(site)]` (`evaluate_gauntlet.py` 151), so sites with names of equal length share placements, and one seed decides “injected HMI did not increase”.

**Why it matters:** doubt passed the rule by 0.005 points, and the test-run review saw the multi-position filter’s lead over the champion move from about 6x on one seed to about 26x on another. Decisions this close are within the noise of one placement.

**Suggested fix (your decision, since the scorer is locked):** score promotions over several injection seeds, hash the site name rather than its length, and require a bootstrap interval over sites, not a single sum.

### 8. Conflict memory’s trust never ages (Medium, availability)

**Where:** `n_t` counts independent patches of the trusted story up to 10 and never decays (`estimator.py` 164-165); a rival needs 3 × `n_t` (177).

**Why it matters:** after a long stretch with no fixes, the filter may really have drifted, and true fixes then need 30 independent patches, about 2.4 km, to take over. Safe, but costly, and it pushes the system toward being unavailable exactly where it needs to recover.

**Suggested fix:** decay `n_t` with distance flown since the last accepted fix, at the same rate the takeoff study measured for losing health (about 50 m).

### 9. Takeover keeps the old story’s heading and scale (Medium)

**Where:** on takeover, position is reset to the rival and its covariance set to 5 m, but heading, scale and attitude estimates are kept and their cross terms with position zeroed (`estimator.py` 264-268).

**Why it matters:** those states were learned while the filter believed the old story. If that story was wrong, they’re wrong too, and their small variances make the filter trust them.

**Suggested fix:** re-inflate the heading, scale and attitude covariances to their initial values on takeover.

### 10. S1 may count VIO twice (Medium, to check)

**Where:** the S1 chain feeds the same simulated VIO to PX4 as velocity and to our filter as odometry (`chain.py` 50-82). The script that decides what goes to PX4 isn’t in the repo.

**Why it matters:** if PX4 gets our fused position, which already contains the VIO, and also fuses the VIO velocity, it counts that information twice and becomes overconfident, which can also shift where it settles.

**Suggested fix:** send first-hand map fixes with their own sigma (as the cooperative localization research also recommends for sharing), or send the fused output and don’t fuse VIO in EKF2. Either way, set `EKF2_AGP0_NOISE` and `EKF2_AGP0_DELAY` from measured values.

### 11 to 13. Numerical points (Low)

- **Small-angle VIO model** (`estimator.py` 218-221): the propagation is first order in heading error. At 3 degrees the error is about 0.007 m per 5 m step, mostly absorbed by the scale state. An exact rotation with the same Jacobian costs nothing.
- **Covariance update** (`estimator.py` 282-285): the plain form plus symmetrising is fine with the optimal gain in float64, but the Joseph form keeps the matrix positive definite if the gain or noise is ever changed mid-update (adaptive noise already changes between frames).
- **float32 coordinates** (`world.py` 59-64, `navfix.py` 31-37): exact enough for 1 km site windows. Keep site-local origins when porting, as `geo.py` already does; raw UTM in float32 would lose about 0.5 m.

### 14. Test gaps (Medium)

Tests cover convergence, stuck matches, map bias, causality, conflict and doubt, and the online filter is proven bit-identical. Missing: ramp faults, correlated fix error, the truth outside the search window, hover and slow flight, takeover with a wrong rival story, a multi-site run of `swarm.py` in one process, and fix latency (the sim realism plan’s camera timing).

## Against published methods

| Part | Yours | Published practice | Gap |
| --- | --- | --- | --- |
| Matching | LCN + NCC with ECC refinement; edge-direction second matcher; fusion by agreement | Learned dense matchers as a cross-check (see `learned-matcher-research.md`) | Both matchers see the same patch, so their agreement is weaker evidence than two sensors |
| Filter | EKF with gating, VIO drift states, persistent attitude states | Multi-hypothesis or particle filters for terrain-relative navigation | Your unpushed multi-position filter closes most of this |
| Integrity | PL = 6 sigma + map term; gates instead of a fault term | Kalman filter integrity monitoring with fault hypotheses (Joerger and Pervan, JGCD 2013); solution separation (see `integrity-standards-research.md`) | No fault term, per-frame tests only (findings 1, 2) |
| Correlated errors | White fix noise | Overbounded Gauss-Markov errors (García Crespillo, Langel and Joerger, TAES 2023) | Finding 2 |
| Timing | Fix used at frame time | Online time-offset estimation (Li and Mourikis; see the sim plan’s U1) | Covered by the sim plan |
| Evaluation | Locked scorer, hidden truth, dev/test, render checks, sealed sites | Same, on real logs (AerialVL, UAV-VisLoc; see `benchmark-datasets.md`) | Exam threats are narrower than the field’s (findings 1, 3, 7) |

## How this lines up with the other research

- **Integrity standards research:** it found the PL has no fault term. Findings 1 and 2 are two concrete fault kinds that term must cover, and the sequential test is the residual-based route it describes.
- **Test-run review:** its top hole is stuck matches on sparse ground. Finding 1 is a second hole that exists even on good ground. Finding 6 gives a likely cause for its swarm hang.
- **Sim realism plan:** finding 3 belongs beside its realism changes (a filter-centred window is a realism change), and finding 10 beside its PX4 work.
- **Cooperative localization:** finding 10’s fix (send first-hand fixes only) is the same rule it sets between drones.

## Review rounds

- **Round 1 (re-checked every finding in the code):** confirmed each line reference. Corrected finding 7: the swarm uses its own seed per flight, so the name-length issue is only in the locked exam. Added the 6 m map-bound rows to finding 2, which showed a wider map term reduces but doesn’t remove the misleading outputs. Checked that the drift probe isn’t an artefact of zero attitude sensitivity: with real sensitivities the attitude states can absorb even more of a drift, not less.
- **Round 2 (looked for what I missed):** added findings 4 (hover), 8 (trust never ages), 9 (takeover keeps old states) and 10 (VIO counted twice), and the naive sequential test as evidence for finding 1’s fix. Checked the frontend’s tile lookup for a north/south flip: it is consistent (rows are flipped on load and flipped back in the lookup).
- **Round 3 (weak spots):** marked which findings rest on probes, which on reading, and which are hypotheses (6 and 10). Noted the probes use synthetic circles with a fix every frame, not rendered imagery. This round found nothing new, so I stopped.

## Next experiments

Each says what would confirm the finding or rule it out, so the next round can feed its result back here.

1. **Drift faults on real dev logs.** Inject ramps of 0.1, 0.3 and 1 m/s lasting 30, 60 and 120 s into the 12 dev sites’ logged flights, off the locked exam, and score the champion.
   - *Confirms:* hazardous outputs on sites with frequent fixes, where jumps give none.
   - *Rules out:* 0 hazards, because sparse real fixes break the drift’s continuity. Then finding 1 drops to medium.
2. **Sequential test with recovery.** Add a windowed innovation test (40 used fixes) whose alarm splits the filter into hypotheses (or hands over to the multi-position filter), and score on dev.
   - *Confirms:* drift hazards near 0 with natural dev availability down by 1 point or less.
   - *Rules out:* natural false alarms cost more than 1 point. Then try a CUSUM tuned on dev only.
3. **Measure fix-error correlation.** From the swarm’s logged match error and the gauntlet frames, fit sigma and time constant of fix error per certified site.
   - *Confirms:* sigma above about 1.5 m with a time constant over about 20 s on any certified site. Then add the bias state and rescore.
   - *Rules out:* errors white or constant everywhere. Then finding 2 is a guard for real imagery only.
4. **Filter-centred search window.** Re-fly a dev subset with the window centred on the filter’s prediction and radius max(60 m, 4 sigma), using the S1 chain offline.
   - *Confirms:* more wrong fixes per 1,000 passed fixes than the truth-centred exam, above all after long gaps.
   - *Rules out:* the same rate. Then the exam’s shortcut is harmless at today’s error sizes.
5. **Swarm hang.** Set OpenCV to one thread in the parent at import (or use a forkserver pool) and run 3 sites in one process.
   - *Confirms:* all 3 finish. Then rerun the 162 sites without `--limit 1`.
   - *Rules out:* it still hangs. Then look at numpy’s threads and the fetch step instead.

## Sources

- Tanil, Khanafseh, Joerger, Pervan, “Sequential Integrity Monitoring for Kalman Filter Innovations-Based Detectors”, ION GNSS+ 2018: https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/tanil-gnss18-0154.pdf
- Joerger and Pervan, “Kalman Filter-Based Integrity Monitoring Against Sensor Faults”, Journal of Guidance, Control, and Dynamics 36(2), 2013: https://experts.arizona.edu/en/publications/kalman-filter-based-integrity-monitoring-against-sensor-faults/
- García Crespillo, Langel, Joerger, “Tight Bounds for Uncertain Time-Correlated Errors With Gauss-Markov Structure in Kalman Filtering”, IEEE TAES 59(4), 2023: https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Tight_Bounds_for_Uncertain_Time-Correlated_Errors_With_GaussMarkov_Structure_in_Kalman_Filtering.pdf
- Penn State GEOG 862, “ITRF2014, WGS84 and NAD83” (NAD83 and WGS84 differ up to 1 to 2 m in the continental US): https://courses.ems.psu.edu/geog862/node/1804
- Code: `shadybrook/ckd4real`, branches `gnss-denied` @ `8bbeeb8` and `s1/closed-loop` @ `81254e2`.
- Probes: `gnss/code-review-probes/` (synthetic flights through `estimator.run_filter`, champion settings).
