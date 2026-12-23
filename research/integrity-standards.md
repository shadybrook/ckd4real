# GNSS-denied nav: integrity standards and gaps in your health checks

Dec 22, 2026 · @Chintan Dedhia

## Summary

Your system already uses aviation’s integrity vocabulary correctly (alert limit, protection level, MI and HMI, a Stanford-style score), but its protection level covers only normal noise plus the map offset, not the wrong-match fault behind every hazard the exam still finds. Aviation’s answer to that exact problem is a fault term with a measured prior, computed over explicit fault hypotheses by solution separation or a residual test, and your unpushed multi-hypothesis filter is one step away from the first.

- **Top gap:** the protection level has no fault term, so a stuck wrong match is invisible to it by construction (704 hazardous outputs at 30 s and 1,707 at 60 s of injected stuck matches in swarm wave 1).
- **Second:** there is no written threat model with measured fault probabilities, so the 1e-4 integrity target cannot be allocated or checked.
- **Third:** there is no time to alert, and the alert path stops at your output, while PX4 has already fused whatever you sent.
- **Standards picture:** no standard yet covers visual navigation integrity. The accepted route is to borrow the GNSS integrity structure (ICAO Annex 10, RTCA DO-229, ARAIM) for the navigation function, and wrap it in a run-time assurance architecture (ASTM F3269) inside a SORA operational volume.

Code read: `shadybrook/ckd4real`, branch `gnss-denied`, commit `8bbeeb8`.

## How aviation proves a fix can be trusted

Aviation never proves a fix is right. It proves that the probability of being wrong by more than the alert limit, without an alert inside the time to alert, is below a stated number, and it shows the bound was computed from overbounded error models and explicit fault probabilities.

**Terms** ([Navipedia, Integrity](https://gssc.esa.int/navipedia/index.php/Integrity)):

- **Alert limit (AL):** the error that must not be exceeded without an alert.
- **Protection level (PL):** a bound on position error computed so that P(error > PL) is at or below the integrity risk target.
- **Time to alert (TTA):** the most time allowed between going out of tolerance and the alert.
- **Integrity risk:** probability that the error exceeds the AL without an alert.
- **MI:** system available, error above PL but below AL. **HMI:** system available, error above AL.
- **Integrity failure:** an integrity event that lasts longer than the TTA with no alarm.
- **Stanford diagram:** error on the x axis, PL on the y axis; points below the diagonal are integrity events.

**Requirements aviation sets** (ICAO SARPs as tabulated in [Navipedia’s SBAS integrity page](https://gssc.esa.int/navipedia/index.php/The_SBAS_Integrity_Concept_Standardised_by_ICAO:_Application_to_EGNOS); LPV-200 from [Stanford’s ARAIM chapter](https://web.stanford.edu/group/scpnt/gpslab/pubs/books/Chapter12ARAIM.pdf)):

| Operation | Horizontal AL | Vertical AL | Time to alert | Integrity risk |
| --- | --- | --- | --- | --- |
| En-route | 2 to 4 NM | none | 15 s to 5 min | 1e-7 per hour |
| Non-precision approach | 0.3 NM | none | 10 s | 1e-7 per hour |
| APV I | 40 m | 50 m | 10 s | 1 to 2e-7 per approach |
| LPV-200 | 40 m | 35 m | 6 s | 2e-7 per approach |
| CAT I | 40 m | 15 to 10 m | 6 s | 1 to 2e-7 per approach |
| Your S1 (README) | 15 m | not used | not defined | 1e-4 per output |

LPV-200 also has a continuity requirement of 8e-6 per 15 s and a 95% vertical accuracy of 4 m (Stanford chapter). Your S1 has neither continuity nor TTA.

**How the PL is built.**

1. **Fault-free term.** SBAS scales the position sigma by a fixed K: K\_H = 6.0 horizontally for APV and CAT I, 6.18 from en-route to non-precision approach (Navipedia SBAS page). Your `pl_k = 6` is the same idea.
2. **Faulted terms.** ARAIM ([Stanford chapter](https://web.stanford.edu/group/scpnt/gpslab/pubs/books/Chapter12ARAIM.pdf); [Blanch et al. 2022, ION ITM, baseline algorithm updates](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Baseline%20Advanced%20RAIM.pdf)) lists fault hypotheses, gives each a prior probability (P\_sat, P\_const), and runs solution separation: the all-in-view solution is compared with each subset solution. The PL is the value where the prior-weighted sum of the fault-free and faulted tail probabilities equals the integrity budget. Faults too unlikely to monitor are counted against the budget, not ignored.
3. **Priors come from data with padding.** [Walter et al. 2019 (IEEE TAES 55(6))](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Determination_of_Fault_Probabilities_for_ARAIM_2019.pdf) set P = fault rate x mean time to notify, estimate the rate as (k + 1/2)/T from k observed faults in time T, recommend counting at least one more fault than observed, and take the worst sliding window of at most a third of the record. GPS ended at P\_sat = 1e-5 from 11 years of data.
4. **Residual test or solution separation.** [Joerger, Chan and Pervan 2014 (NAVIGATION 61(4))](https://experts.arizona.edu/en/publications/solution-separation-versus-residual-based-raim/) find solution separation better matched to the fault hypotheses in principle, but residual-based RAIM gave tighter integrity bounds with conventional implementations. Your chi-square innovation gate is the residual-based kind.
5. **Filters, not snapshots.** For Kalman filters, [Joerger and Pervan 2013 (JGCD 36(2))](https://experts.arizona.edu/en/publications/kalman-filter-based-integrity-monitoring-against-sensor-faults/) evaluate integrity risk directly from current and past residuals, updated recursively. [Tanıl et al. 2018 (ION GNSS+)](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/tanil-gnss18-0154.pdf) show the worst-case undetected fault over time “is neither a step, a ramp, nor a quadratic function”, so a filter’s PL must be computed against the worst fault profile, not a fixed shape.
6. **Overbounding.** A Gaussian sigma fitted to data can understate tails. Aviation uses CDF overbounding and paired overbounding (Rife et al. 2006) so the tail model is provably at least as heavy as the real one ([Zhang et al. 2019, Sensors](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6631503/)). For errors correlated in time, CDF overbounding does not apply; [García Crespillo, Joerger and Langel](https://arxiv.org/pdf/2009.09495) give a Gauss-Markov model that bounds any such error whose time constant lies in a known interval.

## Published integrity work for visual navigation

The research consensus is that no mature framework exists yet, and that GNSS methods carry over only with explicit visual fault models.

- [Zhu, Meurer and Günther 2022, NAVIGATION 69(2)](https://navi.ion.org/content/69/2/navi.518), the main review: “one cannot simply transplant the GNSS integrity monitoring methods for camera-based positioning”. Visual fault modes are photometric (exposure, blur), feature bias, association faults (wrong matches, repetitive texture), and nonlinearity or convergence to a wrong optimum. Quantifying errors “remain an open issue”, and “higher accuracy and availability does not necessarily lead to better integrity”.
- [Li and Waslander 2019](https://arxiv.org/pdf/1909.08537), UAV visual localization: RAIM-style parity test on reprojection residuals, iterative outlier rejection for outlier ratios above 10%, and a PL shown more reliable than a 3-sigma bound on EuRoC.
- [Bruvik et al. 2026 (Stanford and Airbus A3, accepted for DASC 2026)](https://arxiv.org/pdf/2608.10023): residual RAIM PLs for camera pose from runway keypoints. They assume a per-keypoint fault probability of 1e-4 and say no calibrated fault model exists for neural keypoint detectors. Validation is simulation only.
- [Gupta and Gao 2021, NAVIGATION 68, 643 to 660](https://navi.ion.org/content/navi/68/3/643.full.pdf): data-driven PLs for camera matching to a 3D map, with a Gaussian-mixture error model learned from data. Their PL failed about 1% of the time against an integrity risk target of 1%, a target two orders of magnitude looser than your 1e-4. In [a GNSS paper](https://ar5iv.labs.arxiv.org/html/2101.06380) the same authors keep several fault hypotheses in a particle filter, the idea behind your multi-hypothesis filter.
- [Maharmeh, Alsayed and Nashashibi 2025, Sensors 25(2)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11768486/): 73.3% of integrity papers are GNSS-only, and non-GNSS PL methods often assume Gaussian noise or give no PL formula. Their 2026 follow-up ([Sensors 26(16)](https://www.mdpi.com/1424-8220/26/16/5140)) grows PLs fast and shrinks them slowly, like your doubt rule, and still reports 2.3% integrity risk under severe degradation.
- State-of-the-art satellite-image matchers report no integrity at all. [Zhang et al. 2025](https://arxiv.org/pdf/2506.09748) count a fix as a success under 25 m and average 17.7 to 18.7 m error on two public UAV datasets. Your simulated fixes are far tighter and carry a PL, but on simulated imagery, so this is not a like-for-like comparison.

## Standards and guidance drone navigation is judged by

No standard sets integrity requirements for visual navigation on drones. The pieces below are what a certifying authority or a serious customer would map your system against.

| Document | What it governs | What it means for you |
| --- | --- | --- |
| ICAO Annex 10 Vol I | GNSS signal-in-space accuracy, integrity, TTA, continuity | The template for writing your AL, TTA, integrity and continuity numbers |
| [RTCA DO-229F (2020)](https://gssc.esa.int/navipedia/index.php/SBAS_Standards), [DO-401 (2023)](https://standards.globalspec.com/std/14647880/do-401) | SBAS receiver MOPS; the receiver must compute PLs and declare the operation unavailable when PL exceeds AL | Your “healthy = PL < AL” is exactly this rule |
| [FAA AC 20-138D](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-138D_Chg_2.pdf); [draft PS-20-INS](https://www.faa.gov/aircraft/draft_docs/PS_20_INS) | Airworthiness approval of installed positioning and navigation equipment; the draft policy lets GNSS-aided inertial systems provide HPL integrity at 1e-5 or 1e-7 per hour | The closest analogue to your hybrid: integrity is claimed per hour for the integrated system |
| [DO-178C](https://en.wikipedia.org/wiki/DO-178C) | Airborne software assurance, levels A to E (71, 69, 62, 26, 0 objectives) | Defines the evidence: requirements, traceability, structural coverage, independence |
| [ASTM F3201-24](https://store.astm.org/f3201-24.html) | Software dependability for UAS, VLOS and BVLOS, typically below 400 ft, up to 1,320 lb | The practical drone-scale route before DO-178C |
| [ASTM F3269-21](https://store.astm.org/f3269-21.html) | Run-time assurance: complex function, safety monitor, RTA switch, recovery function; components at the assurance level the safety assessment sets | Lets an unassured complex function (your matcher and filter) fly behind a simpler, assured monitor ([NASA and FAA on F3269](https://ntrs.nasa.gov/api/citations/20200001756/downloads/20200001756.pdf)) |
| [JARUS SORA 2.5](https://www.caa.cz/wp-content/uploads/2024/12/SORA-v2.5-Main-Body-Release-JAR_doc_25.pdf) | Specific-category risk assessment; operational volume must account for navigation accuracy, flight technical error, path definition error and latency; ground TLOS 1e-6 fatalities per hour | Where your AL comes from in a real operation |
| [EUROCAE ED-301](https://eurocae.net/news/posts/2022/september/ed-301-guidelines-for-the-use-of-multi-gnss-solutions-for-uas-specific-category-low-risk-operations-sail-i-and-ii) (2022) | Using multi-GNSS on UAS in low-risk specific operations, SAIL I and II | Shows the drone navigation guidance that exists is GNSS-only; nothing covers vision yet |
| [EASA MOC Light-UAS.2511 (containment), comment-response document](https://www.easa.europa.eu/sites/default/files/dfu/crd_moc_light-uas-2511.pdf) | Containment by flight termination; FTS credited at 1e-2 failure per flight hour, exit from ground buffer 1e-5 per flight hour for SAIL II | Gives per-hour numbers to aim the whole nav and failsafe chain at |
| [EASA CoDANN](https://www.easa.europa.eu/en/document-library/general-publications/concepts-design-assurance-neural-networks-codann); [ED-324 / ARP6983](https://na.eventscloud.com/file_uploads/115fca49330a77ce92d7fe04e9874faf_Day1-Jahn-202508ED-324ARP6983presFAAAI-MLTechExchangeMeeting_8-5-25-Read-Only.pdf) | Learning assurance for neural networks; an Aug 2025 briefing targeted ED-324 Issue 1 for June 2026, covering non-adaptive supervised ML up to DAL C. I couldn’t confirm it has been published | Applies only if a learned matcher (your U6) enters the safety path |

I read the public abstracts and summaries of the paywalled standards (ASTM, RTCA, ICAO), not their full text.

## What your system does today

Your health logic is a layered, causal integrity monitor with one fault-free PL, and it has passed every natural test so far.

- **Per-frame gates (`gates.py`):** noise floor, NCC peak at least 0.2, margin over the runner-up at least 0.15. The odometry-consistency stage exists but the filter does the work.
- **Filter (`estimator.py`):** chi-square innovation gate at 99.9% (13.82, 2 dof); odometry support while acquiring; persistent tilt, heading and height error states; conflict memory; doubt after barren ground; 80 m independent-ground confirmation; adaptive fix noise capped at 5 m.
- **PL:** `PL = 6 x sqrt(largest position eigenvalue) + map bias bound`; healthy when PL < 15 m. Maps that fail certification are refused.
- **Scoring:** HMI = error > 15 m while PL < 15 m; MI = error > PL; 95% bound 3/N per output when no HMI occurs.
- **PX4 link:** PX4 has no PL input, so unhealthy fixes are withheld; dead-reckoning mode with VIO velocity always fused is the one safe setup found.
- **Evidence:** 0 natural HMI and MI in 51,925 gauntlet outputs (README); swarm wave 1 had 0 wrong fixes in 24,073. Injected stuck matches still get through: 704 hazardous outputs at 30 s and 1,707 at 60 s. The multi-hypothesis prototype cut dev hazards at 45 s stuck from 1,053 to 94 but is not pushed yet.

## Gaps, ranked

Ranked by how much each one stands between today’s evidence and an integrity claim a reviewer would accept.

1. **The PL has no fault term.** Your PL is a fault-free bound plus the map offset. ARAIM and Kalman integrity monitors add a term per fault hypothesis. A stuck wrong match is a fault, so the PL cannot see it. Every hazard the exam still finds is this fault, all of it injected.
   - **Change:** turn the multi-hypothesis filter into solution separation. Keep the all-evidence estimate x0 and, for each live hypothesis k (“the current track is a wrong match that began at t\_k”), the estimate without that evidence, xk. Set PL = max over k of (|x0 - xk| + K\_k sigma\_k), with K\_k from the share of the integrity budget that hypothesis k gets by its prior. Because residual-based bounds can be tighter, also build the residual version: a worst-case undetected fault slope on your existing innovation test (Joerger and Pervan 2013; Tanıl et al. 2018), and keep whichever gives more availability at the same integrity.
   - **Test:** on dev and wave sites, natural plus injected 10, 30 and 60 s stuck: 0 HMI under the stated prior, availability cost reported; Stanford diagram per terrain class.
2. **No threat model with measured priors.** ARAIM cannot run without P\_sat and P\_const; your system has no equivalent, so 1e-4 cannot be split or checked.
   - **Change:** a versioned `threats.json`: wrong match passing the gates (single, stuck by duration), map offset beyond its bound, VIO fault or drift beyond model, camera freeze or timing offset, DEM error, attitude beyond spec. Each gets a prior set the ARAIM way: rate (k + 1/2)/T padded by one extra event, times the mean time until your system notices (Walter et al. 2019), plus the monitor that covers it and the residual risk.
   - **Test:** a unit test that the prior-weighted missed-detection sum stays within 1e-4; priors refreshed from every swarm wave.
3. **No time to alert, and the alert stops at your output.** Aviation counts an integrity failure only when HMI outlasts the TTA, and the protected quantity is what the aircraft flies on. PX4 fuses your fixes with its own 3-sigma gate and has no PL input, so a wrong fix sent while “healthy” is already inside PX4’s estimate.
   - **Change:** write a TTA into S1 (for example 2 s, 4 outputs at the 2 Hz the S0 flights use, against 6 to 10 s in approach operations). Score HMI events by duration, not frames. In S1 closed loop, score PX4’s own position error while PX4 reports a valid position.
   - **Test:** S1 with injected stuck matches: time from HMI start to health false under the TTA; PX4 error under 15 m whenever PX4 claims a valid position.
4. **The evidence counts correlated outputs.** The scorer’s 3/N treats every 2 Hz output as independent; your README already says the honest sample is closer to the 150 loops. A 1e-4 claim with zero events needs about 30,000 independent samples.
   - **Change:** count independent samples by the error decorrelation time (attitude wander is 60 s), report HMI events as well as frames, and fit an extreme-value or overbound model to the tail of error divided by PL. The sequence-matching runs already log it (worst 0.27 to 0.51 per site).
   - **Test:** report N independent, its 3/N bound, and the extrapolated P(error/PL > 1) per terrain class.
5. **Nominal errors are not overbounded.** Fix noise comes from covariance matching under a Gaussian assumption, and errors are correlated in time (persistent attitude, map year shift, DEM bias).
   - **Change:** per terrain class, fit a paired overbound to normalised fix error on dev and wave sites; model attitude and height errors as bounded Gauss-Markov processes with a time-constant interval instead of a single value; derive K from the overbound instead of fixing 6.
   - **Test:** on held-out wave sites, the empirical tail stays under the overbound at every level the data reaches.
6. **The monitor is not independent of what it guards.** Fix, PL and health all come from one estimator. ASTM F3269 separates the complex function from a simpler safety monitor and a recovery function.
   - **Change:** a small separate monitor with its own inputs (VIO, baro, the published position, frame timestamps and an image hash): output inside a dead-reckoning envelope grown from the last trusted position, fresh frames, no frozen image, VIO alive. It can veto output and trigger the failsafe.
   - **Test:** force the estimator to accept a stuck match; the monitor must veto within the TTA. 100% branch coverage on the monitor.
7. **No continuity or false-alert figure.** LPV-200 carries a continuity requirement next to integrity. You report availability but not how often a healthy system drops out mid-flight, which sets how long PX4 must dead-reckon.
   - **Change:** define continuity as P(losing healthy within a mission phase once healthy) and the longest unhealthy gap per class; size the SORA contingency volume from that gap times dead-reckoning drift.
   - **Test:** report per class next to availability.
8. **No assurance trail.** DO-178C (with its DO-330 tool-qualification supplement) and ASTM F3201’s review, quality and testing practices expect requirements with IDs, tests traced to them, structural coverage, and trusted tools. Your locked scorer is a strong start.
   - **Change:** `requirements.md` with IDs (AL, integrity, TTA, each gate and each threat), tests tagged by ID, branch coverage on `gates.py`, `estimator.py` and the monitor, and the scorer treated as a qualified tool.
   - **Test:** CI shows every requirement has a test and coverage meets a written floor.
9. **The AL is not tied to an operational volume.** SORA asks that the flight geography margin cover navigation error, flight technical error, path error and latency.
   - **Change:** derive 15 m from a stated volume: margin of at least AL plus flight technical error plus latency times speed.
   - **Test:** a short written derivation reviewed with the S1 requirements.

## Next experiments

1. **A fault term in the PL, two ways.** Commit `estimator_mht.py`, add a solution-separation fault term and, separately, a residual-based worst-case fault term, and run both through the locked exam and the 30 and 60 s stress. Confirmed if either takes injected 30 and 60 s HMI to 0 for no more than 1 point of dev availability. Ruled out if both cost more than 3 points with hazards left.
2. **Measure the priors.** From waves 1 and 2, count wrong fixes that pass the gates (over 10 m from a perfect match) per frame and per stuck duration. Confirmed if the natural wrong-match prior bounds below 1e-4 per frame with no natural stuck runs. Ruled out if natural stuck runs appear, which makes the stuck fault a real threat rather than an injected one.
3. **Overbound and K.** Fit per-class overbounds on dev and wave sites and recompute K. Confirmed if K under 6 bounds every class (more availability at the same integrity). Ruled out if some class needs K over 6, which would mean today’s PL is optimistic there.
4. **Time to alert in closed loop.** In S1 with injected stuck matches, log PX4’s error and our health timeline. Confirmed if PX4 never exceeds 15 m while it reports a valid position. Ruled out if PX4 drifts past 15 m before our health drops, which means a lower latency path or gating inside PX4 is needed.
5. **Independent monitor.** Prototype the dead-reckoning envelope veto. Confirmed if it catches at least 90% of the stuck events the estimator lets through at under 1 point of availability. Ruled out if it fires on natural flights more than once per hour of flight.

## Review rounds

1. **Round 1, every claim against its source.** Changed: the ARAIM citation is the 2022 ION ITM update paper, not the original; K factors now name the operations they belong to; the DeCleene attribution was dropped because the source garbles it; the Gupta and Gao figures (1% failure at 1% target) and the satellite-matcher errors (17.7 to 18.7 m) were taken from the papers; the error-over-PL figures are labelled as coming from the sequence-matching runs; AC 20-138D’s role was narrowed to what the page says.
2. **Round 2, stronger work.** Added Walter et al. 2019 on how fault priors are set from data, which now shapes gap 2, and Joerger, Chan and Pervan 2014, which shows residual-based bounds can beat solution separation, so gap 1 and experiment 1 now try both. I could not open an NTNU paper on solution separation for GNSS, IMU and camera, so it is not cited.
3. **Round 3, drone-specific guidance.** Added EUROCAE ED-301 (2022), which confirms the existing drone navigation guidance is GNSS-only, and narrowed “every remaining hazard” to the hazards the exam finds, all injected. Nothing else new turned up, so review stopped here.

## Sources

- [Navipedia: Integrity](https://gssc.esa.int/navipedia/index.php/Integrity)
- [Navipedia: The SBAS integrity concept standardised by ICAO](https://gssc.esa.int/navipedia/index.php/The_SBAS_Integrity_Concept_Standardised_by_ICAO:_Application_to_EGNOS)
- [Navipedia: SBAS standards](https://gssc.esa.int/navipedia/index.php/SBAS_Standards)
- [Stanford GPS Lab, Chapter 12: Advanced RAIM](https://web.stanford.edu/group/scpnt/gpslab/pubs/books/Chapter12ARAIM.pdf)
- [Blanch et al. 2022, Baseline Advanced RAIM user algorithm: proposed updates](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Baseline%20Advanced%20RAIM.pdf)
- [Walter et al. 2019, Determination of fault probabilities for ARAIM](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Determination_of_Fault_Probabilities_for_ARAIM_2019.pdf)
- [Joerger, Chan and Pervan 2014, Solution separation versus residual-based RAIM](https://experts.arizona.edu/en/publications/solution-separation-versus-residual-based-raim/)
- [Joerger and Pervan 2013, Kalman filter-based integrity monitoring against sensor faults](https://experts.arizona.edu/en/publications/kalman-filter-based-integrity-monitoring-against-sensor-faults/)
- [Tanıl et al. 2018, Sequential integrity monitoring for Kalman filter innovations-based detectors](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/tanil-gnss18-0154.pdf)
- [Zhang et al. 2019, Modified paired overbound method](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6631503/)
- [García Crespillo, Joerger and Langel, Tight bounds for uncertain time-correlated errors](https://arxiv.org/pdf/2009.09495)
- [Zhu, Meurer and Günther 2022, Integrity of visual navigation](https://navi.ion.org/content/69/2/navi.518)
- [Li and Waslander 2019, Visual measurement integrity monitoring for UAV localization](https://arxiv.org/pdf/1909.08537)
- [Bruvik et al. 2026, Protection levels for vision-based pose estimation](https://arxiv.org/pdf/2608.10023)
- [Gupta and Gao 2021, Data-driven protection levels for camera and 3D map-based safe urban localization](https://navi.ion.org/content/navi/68/3/643.full.pdf)
- [Gupta and Gao 2021, Reliable GNSS localization against multiple faults using a particle filter framework](https://ar5iv.labs.arxiv.org/html/2101.06380)
- [Maharmeh, Alsayed and Nashashibi 2025, A comprehensive survey on the integrity of localization systems](https://pmc.ncbi.nlm.nih.gov/articles/PMC11768486/)
- [Maharmeh, Resende and Nashashibi 2026, Integrity as a control problem](https://www.mdpi.com/1424-8220/26/16/5140)
- [Zhang et al. 2025, Hierarchical image matching for UAV absolute visual localization](https://arxiv.org/pdf/2506.09748)
- [RTCA DO-401 listing](https://standards.globalspec.com/std/14647880/do-401)
- [FAA AC 20-138D Change 2](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-138D_Chg_2.pdf)
- [FAA draft policy PS-20-INS](https://www.faa.gov/aircraft/draft_docs/PS_20_INS)
- [DO-178C overview](https://en.wikipedia.org/wiki/DO-178C)
- [ASTM F3201-24 abstract](https://store.astm.org/f3201-24.html)
- [ASTM F3269-21 abstract](https://store.astm.org/f3269-21.html)
- [Skoog, Hook and Ryan, Leveraging ASTM F3269 for safe operations of a highly autonomous aircraft (NASA)](https://ntrs.nasa.gov/api/citations/20200001756/downloads/20200001756.pdf)
- [JARUS SORA 2.5 main body](https://www.caa.cz/wp-content/uploads/2024/12/SORA-v2.5-Main-Body-Release-JAR_doc_25.pdf)
- [EASA CRD to MOC Light-UAS.2511](https://www.easa.europa.eu/sites/default/files/dfu/crd_moc_light-uas-2511.pdf)
- [EUROCAE ED-301 announcement](https://eurocae.net/news/posts/2022/september/ed-301-guidelines-for-the-use-of-multi-gnss-solutions-for-uas-specific-category-low-risk-operations-sail-i-and-ii)
- [EASA CoDANN](https://www.easa.europa.eu/en/document-library/general-publications/concepts-design-assurance-neural-networks-codann)
- [ED-324 / ARP6983 status briefing, Aug 2025](https://na.eventscloud.com/file_uploads/115fca49330a77ce92d7fe04e9874faf_Day1-Jahn-202508ED-324ARP6983presFAAAI-MLTechExchangeMeeting_8-5-25-Read-Only.pdf)
- Project code: `shadybrook/ckd4real`, branch `gnss-denied` at `8bbeeb8` (`gates.py`, `estimator.py`, `nav_system.py`, `evaluate_gauntlet.py`, `px4/README.md`, `README.md`); the GNSS session’s Dec 22 log for the multi-hypothesis and sequence-matching results
