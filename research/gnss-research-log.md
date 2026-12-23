# GNSS research log

Hourly research loop for the GNSS-denied drone navigation software (kept separate from the Quad-FC board).

## Dec 23, 4:45 AM IST (Dec 22, 23:13 UTC run)

**What I checked**

- Research files: the channel file tools (list\_all\_project\_files, read\_other\_project\_file) were not available in this run, and /mnt/project-files is not mounted here either. So none of the research files were read this hour.
- Research log: this Doc did not exist yet, so this run created it.
- GNSS session “GNSS-denied drone board design”: nothing new since the usage limit hit on Dec 22 at 19:33 UTC. The session says the limit resets at 23:30 UTC (5:00 AM IST). Last result (19:35 UTC) is the sequence-matching prototype table: across fl\_none and three an\_s\* settings, no hazardous misleading information (HMI 0, MI 0), dev availability 31 to 35%, max difference to exam flights 0 over 24,545 frames.

**What I advanced: the top integrity gap (no wrong-match fault term in the protection level)**

- The NAVI survey on visual-navigation integrity (Zhu, Joerger, Meurer, 2022) says the usual ARAIM bias-vector fault model fits wrong visual associations poorly. Zhu et al. (2020) instead model a wrong association as a permutation of the measurement equations, estimate the probability of incorrect matching, and add that to the integrity risk. That is the closest published match to our gap.
- Multiple-hypothesis solution separation (Blanch et al., 2007) has been applied to visual feature measurements (Wang et al., 2020) to catch several faults at once. Al Hage et al. used a Student’s t overbound for heavy-tailed residuals.
- Li and Waslander (2019) adapt RAIM to optimization-based visual localization for UAVs and report a more reliable bound than 3 sigma on EuRoC.
- Open problems the survey names that apply to us: repeated texture (fields, rooftops) makes wrong matches hard to spot from appearance alone; RANSAC and M-estimator thresholds are not derived from an integrity requirement; residuals can hide correlated errors.
- Suggested design for our filter: treat each accepted satellite-image match as one fault hypothesis with a prior P(wrong match) taken from the matcher’s score and the terrain texture class, run solution separation across hypotheses, and add the worst-case separation plus its prior-weighted risk to the protection level. Our stuck\_10s/30s/60s injection runs could set that prior empirically.

**Sources**

- [Integrity of Visual Navigation: Developments, Challenges, and Prospects (NAVI, 2022)](https://navi.ion.org/content/69/2/navi.518) (read the first 100,000 of 120,000 characters)
- [Visual Measurement Integrity Monitoring for UAV Localization (arXiv 1909.08537)](https://arxiv.org/abs/1909.08537v1) (abstract only)

**Top 5 next items**

1. Read Zhu et al. 2020 (wrong data association integrity risk) in full and turn it into a protection-level term for the health-gated filter.
2. Estimate P(wrong match) by terrain type from the stuck-match injection results (needs the session’s raw numbers).
3. Save the unpushed filter work in the repo (top finding of the test-run review; needs the GNSS session once its limit resets).
4. Read the research files once a file route works for this routine, and fold their Next experiments lists in here.
5. Check AerialVL and UAV-VisLoc licences and splits before the first benchmark run.

**Run status:** partial. Research files still out of reach; log now exists.

## Dec 23, 5:45 AM IST (Dec 23, 00:14 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read again this hour.
- GNSS session: it came back after its usage limit reset and is working again. A helper reran the sequence-matching checks for sparse terrain (16 min run): SEQUENCE CHECKS PASSED. Highlights: on repeating crop rows a single frame is never trusted (median margin 0.000), but a sequence resolves the position within 2 m; rows alone never give a fix; VIO scale and heading errors of 1% and 1.7 degrees are absorbed (median 0.4 m, max 1.3 m).
- Two known limits the session logged: up to 6 m of error along the rows, and ground that moved as one block (new construction, a shifted field) gives a confident wrong fix 11.8 m off. Its answer is that only ground certified as unmoved may vote (held still in one archive year, moved in none, two years needed).
- A new commit: f2c594f, swarm.py no longer forks the OpenCV thread pool, which could hang workers.

**What I advanced: Zhu, Joerger and Meurer, “Quantifying Feature Association Error in Camera-based Positioning” (IEEE/ION PLANS 2020), read in full**

- A wrong match is modelled as one of NL! orderings of NL identical landmarks. Each wrong ordering i adds a bias b\_i = (I - A\_i) h(x) to the EKF innovation, where A\_i is a permutation matrix.
- The filter picks the ordering with the smallest weighted innovation norm. The chance of a correct pick is lower-bounded from the separation b\_i’ S\_i^-1 b\_i / 4 between orderings (a result carried over from Joerger and Pervan’s laser work), then multiplied over epochs.
- Integrity risk is bounded as P(HMI) <= P(HMI | all correct) x P(all correct) + (1 - P(all correct)). Every wrong association is assumed to be hazardous. The paper gives no protection level, only this risk bound.
- Limits: simulation only (three chessboards), Gaussian pixel noise, linearised EKF, landmarks assumed identical with known poses, detection assumed correct.
- What it means for us: our gap is a continuous version of the same problem (a satellite tile matched at the wrong offset, not a swapped landmark). The workable transfer is the separation bound: for each accepted match, take the second-best peak of the match surface as the competing hypothesis, compute its separation from the best peak in innovation units, and turn that into P(wrong match). This lines up with the session’s own margin and “evidence of a wrong place is Exp(1)” result, which could give the per-match prior directly.
- The moved-ground limit is outside this model: the paper assumes the map is right. That case needs the map-certification rule the session already proposed, or a separate map-fault term.

**Sources**

- [Quantifying Feature Association Error in Camera-based Positioning (full text, CORE)](https://core.ac.uk/download/324170667.pdf)
- [Publication record, PLANS 2020 (researchr)](https://researchr.org/publication/ZhuJM20)

**Top 5 next items**

1. Turn the session’s margin and Exp(1) wrong-place evidence into P(wrong match) per accepted match, and add the Zhu-style bound to the filter’s integrity risk.
2. Add a map-fault term for ground that moved as one block (the 11.8 m confident wrong fix), alongside the two-year certification rule.
3. Save the unpushed filter work in the repo; the session is running again, so this is now possible.
4. Read the research files once a file route works for this routine.
5. Check AerialVL and UAV-VisLoc licences and splits before the first benchmark run.

**Run status:** done. Research files still out of reach; session results and one paper advanced.

## Dec 23, 6:43 AM IST (Dec 23, 01:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: new results since the last entry (00:41 to 00:58 UTC). Swarm wave 1 is done: 780 flights over 195 random sites, 35.3 h, no errors. Hazardous outputs 0 (fewer than about 1.5% of sites), misleading outputs 121 at 2 sites (r102 in Vermont, 9.5 m; r133 in Georgia, 13.2 m, the 15 m limit not crossed). Availability 37% mean, 34% of sites get nothing.
- Natural wrong matches: 1,208 of 122,306 accepted fixes (0.99%), 3.85 runs an hour, longest 30 s. Of these, 969 are explained by a shifted map and 229 (0.19%) are a truly wrong place.
- Lidar as an independent referee (USGS 3DEP intensity and height maps, 49 sites): map error median 0.8 m, 90% 2.5 m, max 4.7 m (r185, against a certified bound of 3.1 m). The certified bound is too small at 4 of 49 sites. Older archive photos often share the map’s error, so they wrongly confirm it. The simulator’s world photo is about as far off as the maps.
- The place-by-place map check caught only about 1 in 5 bad fixes and was dropped.
- Map-bound replay over all 780 flights: a 4 m minimum takes misleading outputs from 121 to 0 and injected hazards from 13,879 to 11,490, at a cost of availability 37.5% to 33.3% (random) and 31.04% to 29.48% (dev). A 6 m minimum gives 24.8%; doubling the certified bound gives 28.5%; both also 0 misleading.
- **Open decision for Chintan (asked by the session at 00:58 UTC):** adopt the 4 m minimum even though the locked rule (a safety fix may cost at most 1.0 point of dev availability) rejects it, since it costs 1.56. The session recommends adopting it and building lidar map correction next. Commit 64577c0; the closed-loop test was still flying, next check about 01:24 UTC.

**What I advanced: what accuracy the maps and lidar actually promise**

- NAIP, the usual US archive orthophoto, is specified to put all well-defined points within 6 m of true ground at 95% confidence, tied to ground control since 2006 and in every state since 2009. So if the base map is NAIP, the published guarantee is 6 m, not 4 m. The 4 m floor covers 48 of 49 lidar sites, but it is tighter than what the data provider promises.
- That makes the 6 m row of the replay the one that matches the spec (24.8% availability). The 4 m floor is backed only by our 49-site lidar sample, and r185 already exceeds it at 4.7 m.
- The USGS Lidar Base Specification sets no horizontal accuracy threshold; its limits are vertical. A USGS check in eastern Iowa found horizontal RMSE of 0.04 to 0.10 m against surveyed roof planes and painted markings, and about 0.15 m between swaths. So lidar is a strong referee, roughly ten times better than the map errors we are measuring, but not a guaranteed one, and its intensity image does not always show markings.
- Suggestion for the decision: adopt 4 m now as the session proposes, record it as an empirical bound with r185 as a known exceedance, and treat lidar-corrected maps as the way to earn availability back. Where no lidar exists (as at r133), fall back to the 6 m NAIP spec. That keeps the bound tied either to a measurement or to a published guarantee.

**Sources**

- [USGS EROS Archive: National Agriculture Imagery Program (NAIP)](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-aerial-photography-national-agriculture-imagery-program-naip)
- [Validation of the Geometric Accuracy of Airborne Lidar Data for Eastern Iowa, 2019 (USGS OFR 2025-1017)](https://pubs.usgs.gov/publication/ofr20251017/full)

**Top 5 next items**

1. Chintan’s decision on the 4 m minimum map bound (the session is waiting on it).
2. Lidar map correction before flight, with a 6 m NAIP fallback where no lidar exists; confirm which archive the base map actually is.
3. Explain the r133 Georgia near miss (13.2 m while healthy, no lidar there).
4. Turn the session’s margin and Exp(1) wrong-place evidence into P(wrong match) per accepted match and add the Zhu-style bound; the 0.19% truly-wrong-place rate is a first prior.
5. Read the research files once a file route works for this routine.

**Run status:** done. New session results logged; map accuracy specs checked. Research files still out of reach.

## Dec 23, 7:43 AM IST (Dec 23, 02:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: one new result since the last entry (01:25 UTC). The S1 closed loop passed in all 25 flights: PX4’s simulated drone, GPS off, stayed within 15 m for the 5-minute hold, worst 4.9 m (Amboy), with 0 hazardous or misleading outputs in 38,850. The session recomputed this from the raw flight logs. Dev sites only; exam and champion files untouched.
- Caveats the session gave: Central Valley (the poor site) passed with no map fix at all, on odometry alone while hovering, and drifted to 11.9 m on the survey flight while correctly never calling itself healthy. The simulated ground is flat and the camera’s world photo can itself be a few metres off.
- Running in the session: 48 attack flights with wrong matches stuck for 10, 30 and 60 s, then control flights with no map fixes. Next session check about 03:26 UTC.
- Still open: Chintan’s decision on the 4 m minimum map bound (the session repeated the question at 01:25 UTC and still recommends yes).

**What I advanced: how an operational scene-matching system guarded against false fixes**

- Irani and Christ (JHU APL, 1994) describe Tomahawk DSMAC scene matching. Planning predicted the chance that the true correlation peak beats every sidelobe, and reported a predicted probability of correct update to planners. The paper gives no formula for it.
- Block II accepted a fix only when at least 2 of 3 consecutive frame positions agreed with the inertial velocity, altitude and attitude. Otherwise it gave no update.
- Block IIA instead shifted each frame’s correlation surface by the inertial motion and summed them. True peaks add up and sidelobes do not, so one summed peak gives the update.
- What it means for us: our sequence matching is the Block IIA idea, and the session’s result (rows unresolvable per frame, resolved within 2 m by a sequence) matches what APL reported. The 2-of-3 consistency check is a cheap extra gate we do not have yet. The peak-versus-sidelobes framing is the same as the second-best-peak prior proposed in the 5:45 AM entry, so P(wrong match) can be taken from the summed surface’s best peak against its strongest sidelobe.
- Neither method covers ground that moved as one block; that still needs the map-fault term.

**Sources**

- [Image Processing for Tomahawk Scene Matching (Irani and Christ, JHU APL Technical Digest 15(3), 1994)](https://secwww.jhuapl.edu/techdigest/Content/techdigest/pdf/V15-N03/15-03-Irani.pdf) (read through a page summary, not line by line)

**Top 5 next items**

1. Chintan’s decision on the 4 m minimum map bound (the session is still waiting).
2. Read the stuck-match attack flight results (due after 03:26 UTC) and use them to set the P(wrong match) prior.
3. Add a 2-of-3 frame consistency gate with odometry, and a peak-versus-strongest-sidelobe P(wrong match), on the summed sequence surface.
4. Lidar map correction before flight, with a 6 m NAIP fallback; explain the r133 Georgia near miss.
5. Read the research files once a file route works for this routine.

**Run status:** done. New session result logged; one primary source advanced. Research files still out of reach.

## Dec 23, 8:43 AM IST (Dec 23, 03:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: nothing new since 01:25 UTC. The session is idle, with its turn ended, and its status reads “needs input” on the 4 m minimum map bound question. Its five-hour limit is not the cause (status allowed). So the stuck-match attack flights and the 03:26 UTC check from the last entry will not be read by the session until Chintan answers; any flights still running in the background have no one checking them.

**What I advanced: a correct false-fix probability for the peak-versus-sidelobe P(wrong match)**

- Vio and Andreani (arXiv 1602.02392) show that when a matched filter searches many positions, the single-position Gaussian tail badly underestimates the false-detection chance. Their worked example: a peak at z = 3.68 looks like 1.2e-4 by the usual formula but is really about 2.6e-3, roughly 2 spurious peaks expected among 806.
- Their fix: use the tail of the distribution of local peaks of a smooth Gaussian random field (Cheng and Schwartzman), set by one shape number κ = -ρ'(0)/√ρ'’(0) taken from the noise correlation function ρ(r). For white noise below pixel size, use order statistics of the largest of the pixels searched. They also suggest checking the expected peak count against what is seen, and testing on a phase-randomised noise map with the same spectrum.
- What it means for us: a satellite-tile correlation surface is exactly this case. A P(wrong match) built from the best peak against its strongest sidelobe must account for how many sidelobes the search window holds and how wide the correlation is; otherwise it will be too optimistic in big search windows over repeating texture. The cheap check is empirical: on frames with a known true position, record the best off-truth peak height in z units, and compare its spread with the peak-field tail. The swarm’s 0.19% truly-wrong-place rate is the number this must reproduce.
- RAND’s 1976 image-correlation reports (Bailey et al., Part I; Wessely, Part II) derive an approximate lower bound on the probability of a correct match and argue the product (correlation) metric suits low signal-to-noise and mean absolute difference suits high. The Part II PDF is a scan with no readable text, and the DTIC copy would not load, so I could not check their formulas.

**Sources**

- [On the Correct Estimate of the Probability of False Detection of the Matched Filter in Weak-Signal Detection Problems (Vio and Andreani, arXiv 1602.02392)](https://arxiv.org/pdf/1602.02392) (read through a page summary)
- [Image Correlation: Part I, Simulation and Analysis (RAND R-2057/1, 1976)](https://www.rand.org/pubs/reports/R2057z1.html) (abstract only)
- [Image Correlation: Part II, Theoretical Basis (RAND R-2057/2, 1976)](https://www.rand.org/pubs/reports/R2057z2.html) (abstract only; PDF unreadable)

**Top 5 next items**

1. Chintan’s decision on the 4 m minimum map bound; the session is idle until he answers, so the stuck-match results wait too.
2. Read the stuck-match attack flight results once the session reports them, and set the P(wrong match) prior from them.
3. Build P(wrong match) from the summed sequence surface’s best peak against its strongest sidelobe, using the peak-field tail and the search window size, and check it against the 0.19% truly-wrong-place rate; add the 2-of-3 frame consistency gate.
4. Lidar map correction before flight, with a 6 m NAIP fallback; explain the r133 Georgia near miss.
5. Read the research files once a file route works for this routine.

**Run status:** done. No new session results (session waiting on Chintan); one primary source advanced. Research files still out of reach.

## Dec 23, 9:43 AM IST (Dec 23, 04:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: it woke at 03:26 UTC and reported the stuck-match attack set. In 48 attack flights (wrong matches 30 m off, stuck for 10, 30 or 60 s), no wrong fix was accepted and there were no hazardous outputs; checked from the raw logs. The session says these attacks were easy: they started 30 to 50 s into a flight phase, after the system was already sure of itself, so early wrong matches and the very first evidence are still untested.
- New finding, a correction from the session: hovering is a problem. In 15 flights that climb straight up and hover, the system called itself healthy 0% of the 5-minute hover (94 to 95% once moving; farthest error 4.3 m hovering, 5.2 m moving). The health logic wants fresh ground, and a hovering camera keeps seeing the same spot. So the S1 hold test was passed on odometry alone and needs a harder mark.
- One survey flight at Central Valley drifted 15.3 m on odometry alone, with no fix used and never called healthy.
- The unfinished multi-position filter is now backed up on GitHub (commit 2562db7), which closes the old “save the unpushed filter work” item.
- Still running: 15 control flights without map fixes and 10 with worse odometry; next session check about 04:58 UTC.
- Still open for Chintan: the 4 m minimum map error bound. The session now puts its cost at about 4 points of availability on the random sites (1.56 on the dev sites) and still recommends yes.

**What I advanced: how to let a hovering drone use map fixes without counting the same view twice**

- García Crespillo, Langel and Joerger (IEEE TAES 59(4), 2023) bound a time-correlated error whose first-order Gauss-Markov time constant τ is only known to lie in \[τmin, τmax\]. A Kalman filter stays bounding if it uses τ = √(τmin·τmax) and inflates the variance to √(τmax/τmin)·σ²max. A nonstationary start can use a smaller first variance, 2σ²max / (1 + √(τmin/τmax)). Limits: first-order, linear-Gaussian, one 1-D example.
- What it means for us: a hovering camera’s match errors are strongly correlated from frame to frame, so the filter must not treat them as fresh evidence. That is why the health gate is right to refuse to grow confidence. But refusing all fixes throws away the first, useful one.
- Suggested change: model the match error as correlated over ground distance moved (correlation length about one image footprint), not over time. While hovering, the drone then gets one fix’s worth of evidence that never grows, instead of none. Treat it as one measurement with the inflated variance above; use the time-based bound only as a ceiling.
- Risk: this makes the first fix count, and the session says first evidence is the known weak spot. So it should only go in together with the early-attack test and the P(wrong match) prior, and the hover health mark should allow that one fix only above a set margin.

**Sources**

- [Tight Bounds for Uncertain Time-Correlated Errors With Gauss-Markov Structure in Kalman Filtering (García Crespillo, Langel, Joerger, IEEE TAES 2023)](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/Tight_Bounds_for_Uncertain_Time-Correlated_Errors_With_GaussMarkov_Structure_in_Kalman_Filtering.pdf) (read through a page summary)
- [A New Look at Bounding Integrity Risk in the Presence of Time-Correlated Errors (Joerger, ION GNSS+ 2017)](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/gnss2017integrity_risk_bounding.pdf) (not read; found in the search)

**Top 5 next items**

1. Chintan’s decision on the 4 m minimum map bound (cost now about 4 points on random sites, 1.56 on dev).
2. An early-attack test: wrong matches injected at take-off or right after a phase starts, before the system is sure of itself.
3. A harder S1 hold mark that our navigation must earn, plus a distance-correlated match error so hovering gets one bounded fix instead of none.
4. Build P(wrong match) from the summed sequence surface’s best peak against its strongest sidelobe, check it against the 0.19% truly-wrong-place rate, and add the 2-of-3 frame gate.
5. Lidar map correction before flight, with a 6 m NAIP fallback; explain the r133 Georgia near miss.

**Run status:** done. New session results logged; one primary source advanced. Research files still out of reach.

## Dec 23, 10:43 AM IST (Dec 23, 05:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: new result at 05:01 UTC. The S1 closed loop finished flying: control (15 flights, no map fixes), bias (10 flights, extra 0.05 m/s odometry speed error) and bias\_control (10 flights, same with no fixes). Each flight was paired by seed with a no-fix twin. No hazardous outputs in any flight.
- Paired result at the four good sites (farthest error): normal odometry hovering 4.9 m with fixes vs 3.0 m without; moving 4.9 m vs 14.9 m. With the 0.05 m/s error: hovering 7.1 m vs 16.5 m; moving 6.6 m vs 40.6 m. All 8 biased flights with fixes stayed within 15 m; without fixes 1 of 8 did while hovering and none while moving.
- Central Valley: no usable fixes, so with the worse odometry it drifted to 36 m (31.5 to 35.9 m on survey), never calling itself healthy.
- The session’s analysis printout ended with two errors it did not mention: a missing kelso\_mixed manifest.json and a missing Python module named attitude. They may hide a skipped check.
- Open decisions for Chintan, both recommended by the session: the 4 m minimum map error bound (still waiting), and a new one, a harder S1 mark (a moving flight with the worse odometry, within 15 m, at sites where the same flight fails without our fixes). Next session check about 05:42 UTC, then it merges after its report.

**What I advanced: how to define the harder S1 mark**

- Gallo’s stochastic test framework for GNSS-denied fixed-wing navigation uses 100 seeded Monte Carlo runs per scenario, repeated over 4 to 6 terrain types (desert, farm, forest, mix, prairie, urban), with GNSS lost at 100 s. One scenario is a one-hour recovery flight, the other a 500 s mission with eight turns.
- Its metrics are per-run mean, spread and maximum error, error at the end of the flight, and those aggregated over runs. An estimate counts as bounded when its error does not grow with time. It sets no pass/fail thresholds and no inertial-only baseline.
- What it means for us: the session’s paired with/without design already goes past this, because the baseline is what shows our fixes matter. Suggested mark: on each good site, a moving survey with the 0.05 m/s odometry error passes only if the run with fixes stays within 15 m and its no-fix twin does not. Add Gallo’s bounded test: compare end-of-flight error for a 5-minute and a 20-minute survey, which should not grow with fixes.
- Count a site with no fixes (Central Valley) as not covered, not as a pass, so odometry-only passes stop counting. Sweep the odometry error at 0.02, 0.05 and 0.1 m/s to show where our fixes start to matter, since 0.05 is a single chosen value.

**Sources**

- [Stochastic High Fidelity Simulation and Scenarios for Testing of Fixed Wing Autonomous GNSS-Denied Navigation Algorithms (Gallo, arXiv 2102.00883)](https://arxiv.org/pdf/2102.00883) (read through a page summary)

**Top 5 next items**

1. Chintan’s two decisions: the 4 m minimum map bound and the harder S1 mark.
2. An early-attack test: wrong matches injected at take-off or right after a phase starts.
3. Build the harder S1 mark as above, with the bounded-growth check, the odometry-error sweep, and Central Valley counted as not covered.
4. P(wrong match) from the summed sequence surface’s best peak against its strongest sidelobe, checked against the 0.19% truly-wrong-place rate, plus the 2-of-3 frame gate.
5. Lidar map correction before flight, with a 6 m NAIP fallback; explain the r133 Georgia near miss.

**Run status:** done. New session result logged; one primary source advanced. Research files still out of reach.

## Dec 23, 11:43 AM IST (Dec 23, 06:13 UTC run)

**What I checked**

- Research files: the channel file tools are still not offered to this routine, and /mnt/project-files is not mounted. No research files read this hour.
- GNSS session: both open decisions are now settled. Commit 64728b7 reads “owner adopts 4 m minimum map bound and a moving flight for S1”. At 06:06 UTC Chintan also asked the session to check the other swarms and push them on, and said the plans from last night would come from Claude Duet.
- The session’s moving-flight S1 table (paired with a no-fix twin, worse odometry): 8 of 10 counting flights pass across 5 sites. The four good sites stay within 4.1 to 6.6 m on the survey with fixes, against 28.1 to 40.6 m without. Central Valley fails (31.5 and 35.9 m, never healthy). The session says it does not yet have enough flights (needs 20 on 4 sites), and at 06:08 UTC started two helper sessions: “S1 moving flight, with our fixes (20 flights)” and the matching control without fixes.
- Swarm wave 2 started on 163 certified random sites with the map-bound rule in the flown system (mapcert). A round 9 candidate (a rival story needs 8 rather than 3 times the independent ground until one story was ever accepted) was built but not promoted: the locked rule rejects it, since dev 60 s hazards rose from 922 to 1041.
- An untracked folder of attack results (attack\_lost\_r9) is not committed yet.

**What I advanced: why the first evidence is the weak spot (the early-attack test)**

- Wang, Gilliam, Kealy, Close and Moran, “Probabilistic Map Matching for Robust Inertial Navigation Aiding” (multi-hypothesis tracker, 100 Monte Carlo runs per setting), found that a shorter evidence window sharply raises how often the tracker locks onto the wrong place. On one map, divergence went from 13% with 30 scans to 69% with 15 scans at the same noise; on another, from 0% to 13%. They blame a wide search window early on, which keeps excluding the true place, and they report the largest errors where the map had little texture.
- They say aiding should stop when local map variability is too low, but give no threshold. They have no explicit test for accepting a first fix.
- What it means for us: at take-off or just after a phase change, the prior is widest and the sequence is shortest. That is where both the number of competing peaks (the Vio and Andreani point from 8:43 AM) and the chance of a wrong lock are highest. The session’s 48 attack flights started 30 to 50 s in, after the sequence was long, which is why they were easy.
- Suggested early-attack test: inject the stuck wrong match within the first 10 s after take-off and after each phase change, sweep the sequence length the matcher has had (for example 3, 5 and 10 looks), and record the first accepted fix’s error. Suggested gate to test with it: before the first fix ever accepted, require a longer sequence and a margin scaled by the search window size; the round 9 “unproven” rule is a first version of this and could be judged on this test instead of on dev 60 s hazards alone.

**Sources**

- [Probabilistic Map Matching for Robust Inertial Navigation Aiding (Wang et al., arXiv 2203.16932)](https://arxiv.org/pdf/2203.16932.pdf) (read through a page summary)
- A NATO STO paper on terrain-referenced navigation (RTO-MP-SET-104) came up in the search but would not load.

**Top 5 next items**

1. The early-attack test above: wrong matches in the first 10 s after take-off and after phase changes, swept over sequence length.
2. Judge the round 9 “unproven” rule on that test, since the dev 60 s hazard count alone rejected it.
3. Read the 20-flight S1 moving results and the control when the helper sessions report; Central Valley stays counted as not covered.
4. P(wrong match) from the summed sequence surface’s best peak against its strongest sidelobe, checked against the 0.19% truly-wrong-place rate, plus the 2-of-3 frame gate.
5. Lidar map correction before flight, with a 6 m NAIP fallback; explain the r133 Georgia near miss; read swarm wave 2 when it lands.

**Run status:** done. Both open decisions now settled by Chintan; new session results logged; one source advanced. Research files still out of reach.
