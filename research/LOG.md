# Research log

Read this first in every round and every new session; update it at the end of every round. The other files here are background, exported word for word on 2026-12-23.

Goal: S1's locked limits (15 m alert limit, integrity below 1e-4, 5-minute hold, moving flight with worse odometry).

## Results, 2026-12-23
- Ramps confirmed on real dev logs (`stress_ramp.py`, realism/wave2 @ f9ef178): 0.3 m/s for 120 s gives hazardous output in 51 of 60 dev flights, 0.3 m/s x 60 s in 37, 1 m/s x 30 s in 19. 6 m: none; 12 m: misleading only. HIGHEST OPEN HOLE.
- Phase A, camera timing 0-60 ms: 0 hazardous, 0 misleading on dev and 195 random sites; availability unchanged. Rate-aware noise (U1) costs 0.4-0.7 points and gains nothing on smooth flights: keep off until rough flight (R2b) is built.
- Hover hole: closed-loop 10/10 captured -> 0/10 with unproven_ratio 8, flown without the 4 m minimum. Adopted. Exam test sites: neutral (482 -> 478 injected).
- 4 m minimum map bound adopted by the owner. Harder S1 mark adopted.
- S1 moving flight: FAIL, 19 of 20 (0 of 20 without our fixes). garden_city seed 4 reached the hover before any position was confirmed; a hover cannot confirm, so 5 min of right fixes were refused and it drifted to 17.8 m. 0 hazardous, 0 misleading. Flown with nav_system_v13map4.

- Strips swarm, FINAL, 163 random sites, 652 flights (flown with nav_system_v13map4, exam before the creeps): availability +7.5 points per site (95 % 5.8 to 9.4), 39.3 -> 46.8 %, no site worse, natural 0/0, injected unchanged (+0.9 per site, -2.1 to 3.9). Not promoted: the locked rule rejected strips on dev, and they are not yet scored with the current champion or on creeps.
- World photo against map: at 11 of 155 certified random sites all flights share a shift above max(4 m, certified bound), at 6 above 10 m (r082, r194, r049, r042, r065, r184). Mostly woods. At r194 (11.5 m) and r042 the simulator's world photo is the odd one out among the archive years; at r065 lidar backs the map too. At r198 the MAP is the odd one out (7.0 m). Others: too few images or unclear. No hazardous or misleading output there, but only because the filter rarely got healthy: worst error while healthy 12.3 m (r169). So 133 of the 176 strip fixes > 10 m wrong lie at five of these shifted sites.

- Confirming loop, first two proof sets (`confirm_report.py`): attack_confirm (former champion, wrong match 30 m off for the loop's first 60 s) 10 flights, 0 hazardous, 0 misleading in 12,458 outputs, 0 of 1,200 wrong matches used; vertical_confirm
  (champion of round 11) 10 flights, 0 / 0 in 3,926, no anchor alarm. Healthy during the whole hover: 8 of 10 in both, after 74 s of loop (111 s under attack). The other 2 of 10 are central_valley: too few matches, three laps flown, "not healthy". So
  "the vertical start becomes healthy" is met at 4 of 5 sites, not at central_valley. There the drone also left the commanded point by 15.6 m once (attack_confirm, seed 2), drifting on VIO while saying "not healthy".

- Closed-loop creeps, champion of round 11 (set `creep`, `confirm_report.py`): 16 flights, 0 hazardous. The 12 judged ones (creep in the hold or the survey): 0 hazardous, 0 misleading, alarm 7-55 s after the start. The 4 that start with the confirming loop (known limit):
  0 hazardous, 65 misleading in two. After a 1 m/s creep, or one in a hover, the filter stays "not healthy" for the rest of the flight: safe, but recovery needs work. The former champion flies the same 16 as the control (`creep_v14`).
- The control for those creeps, former champion (`creep_v14`): 686 hazardous, up to 44 m from the commanded point. Closed-loop marks of round 11 met.
- VIO velocity state: FAILED, 15 variants (gnss-denied/results/velocity_state/README.md). Map fixes alone cannot tell a VIO velocity error from a creep. Champion checked with VIO scale errors of 2-6 %: honest, 7-9 points less available at 6 %.
- Ground lock in the hover (gnss-denied/results/ground_lock, branch code off by default): offline marks 2, 3 met, mark 1 missed at one site 330 m above ground. It also measures VIO's velocity error without the map; that is taken off in moving flight.
  Next: campaign sets lock_bias20, lock_bias20_off, lock_creep, lock_s1. PX4 instances above 9 share a port: never fly them side by side (two pilot flights were void because of that; sih.py refuses them now).
- **First hazardous outputs of the champion without any attack** (swarm, S1's flight in PX4 at random wave sites, VIO error 0.05 m/s, interim: 39 valid flights at 39 sites, branches swarm/wave2-loop-0..3): 11 hazardous and 892 misleading of 69,561 outputs.
  Hazardous at r169 (matches 14.6 m wrong) and r190 (no matches in the hover, VIO drifts 15 m in 5 min while "healthy"), both 15.3 m. Misleading also at r011, r090 and r164 (matches 5-6 m off: map shift), r142.
  Usability: hover healthy on average 65 %, survey after it only 26 %; an alarm there is mostly false and never recovers. The five dev sites had hidden this.
  Emulated on the same logs (lock = logged truth + 2 cm, best case): survey 61 %, sites with a survey over 90 % healthy 5 -> 18 of 39, hazardous 11 -> 0, misleading 892 -> 131 (all r169). To be flown for real.
- Ground lock now also tells the filter VIO's error for the past (it had explained it as heading or scale). Two development flights with 0.2 m/s: hover and survey 100 % healthy, worst error 2.9 m; before that step the survey was 9 % healthy and drifted 65 m.
- **Correction:** computer load CAN affect PX4 flights: under heavy load frames were missing for seconds. Longest frame gap is now a validity check (over 2.5 s: invalid, fly again). `creep` is clean (0.76 s). `creep_v14` has three flights over that (8.9, 7.5, 3.0 s); its clean flights show the same hazards.
  `s1_moving` has gaps up to 8.8 s in single flights and still passed. Swarm: r119 (time jumped) and r127 (PX4 did not start) must be flown again.
- New research, `frontier-2026-12-23.md`: real VIO drifts 2-6 % of distance (we simulate 1 %): test scale errors of 2, 4, 6 %. Count sites or episodes, not outputs. Best cheap idea: ground lock in hover, matching to our own stored image. First real-flight dataset to try: "Leaving the City" (CC BY 4.0).

## Queue, highest expected safety gain first
1. DONE, promoted by the locked rule: anchors (round 11, README). Dev 8,008 -> 3,057, test 7,726 -> 2,080, random 78,514 -> 18,127, cost 0 / 0 / 0.8 points. Closed-loop proof queued: sets creep, creep_v14.
1a. (2026-12-23, 15:00 UTC, highest gain now) The anchors raise false alarms after a hover at S1's VIO error of 0.05 m/s: S1 flights leave 15 m in 10 of 20 (`s1_confirm`), survey healthy 53 % against 99 % without anchors on the same inputs; random sites 26 % against 53 %. The exam has no hover and cannot see it. Remedy to try first: remove the cause (VIO's velocity error, ground lock), not the anchors. Confirms: S1 20 of 20 and `creep` still 0 hazardous. First half shown, 15:25 UTC: with the lock 0 of 20 S1 flights leave 15 m, no false alarm (`lock_s1`); hover creeps 0 hazardous (`lock_creep`). Lock stays off: mark 4 missed at `central_valley`.
1aa. DONE, promoted by the locked rule (17:40 UTC): round 12, protection level + 0.05 m/s times the time since the last match used. README, "Both fixes".
1ab. DONE (17:40 UTC): ground lock steers PX4, marks A1 to A5 met in 44 flights, S1 20 of 20 at most 4.6 m. Lock on by default (owner). Open: confirming loop on by default?
1ac. Attack flights with the champion of round 11: `attack_confirm_v15` and `attack_lost_v15`, 20 flights, 0 hazardous, 0 misleading, 0 of 2,400 wrong matches used.
1ad. In sub-agents (owner's order, 2026-12-23): replay adapter for real footage (DONE and merged, `sim/s0/ext/`, round trip 0.0 mm; needs data: hosts blocked, licence of UAV-VisLoc open; flight 03 at 466 m can only test the matcher) and matching at 50 to 400 m above ground (branch `method-height`). Both start with their pass marks. Heights: DONE and merged, footprint patch NOT adopted (gains only at 50 m, more hazardous at 250 m under a 60 s stuck match). Next: add only 30 to 50 m patches; H4 height faults. From 150 m up the attitude error decides, not the matcher.
1ae. DONE, NOT ADOPTED (20:22 UTC): six variants of the anchors against false alarms, all miss a mark (`results/anchors/PASS_MARKS.md`, README "Anchors: six ways"). Cause on surveys: wander of VIO's heading and scale, not its velocity error. Round 12 stays.
1af. DONE (22:15 UTC): 24 random sites with the ground lock, all with a false alarm without it: D1 to D3 met, 1 alarm in 24 flights, survey healthy 22.5 -> 93.3 %, 0 hazardous. README "Anchors: six ways".
1ag. DONE (2026-12-24, `results/ext/VIO_STUDY.md`): real VIO (OpenVINS) on three stretches of the Leaving the City development flight. The filter's false alarms are real (2.7 per hour, simulated VIO 2.5). Real wander over 60 s: 0.45 deg, 1.20 % (filter assumes 0.85, 0.77). Rule for hardware: feed VIO's summed velocity, not its positions.
1ah. NEXT: anchors that allow more scale and less heading wander. Marks first; needs creeps, dev exam and the S1 surveys like the six variants before. Other stretches or another flight must confirm it, not the three used here.
1ai. FIRST RESULT (2026-12-24, development stretch, `sim/s0/ext/MARKS.md`, `results/ext/ltc_first/`): 718 real pictures from 430 m against the official 2021 photo of Rhineland-Palatinate: 58 % accepted with the window near the truth, median error 2.7 m, worst 13.2 m, no other place. No healthy output of the whole system at that height. NEXT: why the filter uses no fix at k = 3.4 (confirmation step 271 m), then the frozen test flights.
1b. FAILED in 15 variants (`results/velocity_state/README.md`), replaced by the ground lock. VIO velocity state in the filter. Without it the filter is misleading with correct fixes from 0.12 m/s VIO error, hazardous at 0.2 m/s; the anchors only make that safe. Confirms: healthy and honest at 0.2 m/s, dev availability down by <= 1 point.
1c. What is left of the creeps starts before anything is trusted. Idea: align VIO heading and scale with GNSS before it is lost (prior 0.5 deg / 1 % instead of 2 deg / 3 %). Needs the owner: the exam's start would change.
2. Correlation of fix error on the 780 random flights (sigma, time constant). Confirms a bias state is needed: sigma > 1.5 m with time constant > 20 s on a certified site.
3. Realism R1, R2b, R3, R4 (branch realism/wave2, pass marks committed): build, then 4 shards (needs the owner's direct go).
4. Search window that follows the filter's own uncertainty.
5. P(wrong match) from best peak against strongest sidelobe, checked against 0.19 % truly wrong places.
6. Lidar map correction, 6 m where there is no lidar.
8. Strips with the current champion on the creep exam, after item 1; then the locked rule.
9. Certificate: refuse or widen in woods, where aerial photos are off by up to 13 m. Confirms: every site with a shift above the bound is caught, at a small loss of good sites.
7. (Built, afabf76, off by default; pilot of 4 development flights fine, see results/closed_loop/pilot_confirm: healthy hover in 4 of 4 after 74-111 s of loop, one with a 60 s wrong match, 0 of 120 wrong fixes used. Next: attack_confirm, s1_confirm, s1_confirm_control, vertical_confirm.) S1: confirm before hovering (small loop until healthy). Confirms: garden_city seed 4 and the vertical start pass, attack_lost stays 0 of 10 captured. Then all 20 S1 flights again with the current champion.

## Where to resume
2026-12-24, 14:58 UTC. The owner's plan of Dec 24 ("start the swarm plan") runs until Dec 28; order: map check, strips, finding the way back, real pictures. State:
- **Exam champion: round 17, `nav_system_memory1.py`** = round 16 + memory test (raises the level only; `gnss-denied/results/stuck/PASS_MARKS.md`): test 36.73 % available, attacks 395 -> 305 (stuck 90 -> 0), dev 783 -> 651, 0 / 0 without attack. Baseline for the next candidate `score_stripexam_memory1.json`. The exam flatters it: other lengths 1,980 -> 1,904. Second try, the start as evidence (`nav_system_memory2.py`): nearly closes the hole on dev (2,277 -> 40) but missed U2 and U4 (false alarms), not adopted; a third try needs the owner's yes.
- Before that round 16, `nav_system_creep1.py`, = round 15 + creep test (raises the level only; `gnss-denied/results/creep/PASS_MARKS.md`): test 36.73 % available, attacks 1,240 -> 395, dev 1,910 -> 783, 0 / 0 without attack. Baseline for the next candidate `score_stripexam_creep1.json`. Not seen: a creep that turns with the course. First of two tries for slow creeps used; stuck matches (470 of 783 on dev) are the biggest cause left.
- Before that round 15, `nav_system_s3witness.py`, = round 12 + strips that move the position but neither give nor prolong trust (S3) + weak matches as witnesses. Exam toughened by the owner on Dec 24 (attacks also mislead the strips, scorer `73e9f24b6cb5`): test 34.62 % -> 36.73 % available, attacks 2,051 -> 1,240, 0 / 0 without attack. Baseline `score_stripexam_s3.json`. `nav_system.py` stays round 12 (India, iDEX, closed loop by default). Live version `px4/round14.py` (`Flight(r14=True)`), marks `results/live14/PASS_MARKS.md`.
- **Map check: required** (`gnss-denied/results/mapcheck/`); M6 missed at r169.
- **Finding the way back: not adopted** (`gnss-denied/results/recovery/PASS_MARKS.md`). German pictures: first trusted time ever (8.6 and 6.8 %, 0 hazardous), but on a map turned by 180 deg wrong strips were accepted. Both tries used. Repair for the loop: second strip only on fully new ground, threshold growing with the search area. Loss flights in simulation still running (`recover_sim.py lost`), W3 will be missed; the attack flights (W6) are not flown for a version that is not adopted.
- **What the logs say** (`gnss-denied/results/analysis/README.md`): the gate refuses a right match in 26.6 % of frames (ceiling +11 points), map bound (ceiling +9 with 2 m), creeping attacks next.
- Sub-sessions: A weather (`swarm/wave3-weather`), B long flights and closed loop (`swarm/wave3-long`). Only their result files are merged. C (learned matcher) after Dec 28, needs the owner's yes for packages.
- iDEX entry (due Dec 31, package by Dec 30): ready, `gnss-denied/results/india/SUMMARY.md`. Phayeng last, once; download needs the owner's yes.
- Waiting for the owner: confirming loop on by default; a second score with a trusted start; two German map photos (156 MB each); near ties in the exam.

Before that (12:07 UTC): Indian test DONE (`gnss-denied/results/india/SUMMARY.md`): I1 to I5 met at both final sites, I6 (bad photo) only by the map check. Table, plot and pictures for iDEX are ready (entry due Dec 31). NEXT, in this order: (1) the map check with a bound per map as a fixed part of the system in India, marks first, on fresh sites (Porbandar and Visakhapatnam are used up); (2) 1ai, the real-image test at a height the system is made for; (3) the scale of the odometry measured instead of allowed for (`results/anchors/PASS_MARKS.md` entry 5). Open for the owner: confirming loop on by default; move into a Claude project after the iDEX entry. Phayeng only if time allows. Champion: round 12.

## Decisions by the owner, 2026-12-23
- Slow creeps are part of the locked exam (`fb386b272852`): 18 m in 60 s, 36 m in 120 s, 30 m in 30 s. Champion: 7,030 creep hazards on dev, 7,248 on test. Baseline file score_creepexam_champion.json.
- 4 m minimum map error bound: yes. Harder S1 mark (moving flight, worse odometry, counts only where the same flight fails without our fixes): yes.
- Repo stays public; research published here with name and links left in.
- Hover fix (unproven_ratio 8): yes, against the locked rule. Was the champion (`nav_system_v14hover.py`) until round 11 replaced it by the rule. No open decisions.

## Decisions by the owner, 2026-12-24
- Work moves into a Claude project after the iDEX results are in, not before. Planned threads: Indian test, real flights, filter upgrades, iDEX. Before the move: everything committed, project instructions written, flight pictures on this machine named as re-fetchable (`sim/s0/ext/vio_tools/ltc_get.py`).
- Simulations go to sub-sessions, the main session keeps the bigger work.
- Access to the Rhineland-Palatinate photo server: yes (card). New German flight data: paused until after Dec 31.
