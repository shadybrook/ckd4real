# Research log

Read this first in every round and every new session; update it at the end of every round. The other files here are background, exported word for word on 2026-12-23.

Goal: S1's locked limits (15 m alert limit, integrity below 1e-4, 5-minute hold, moving flight with worse odometry).

## Results, 2026-12-23
- Ramps confirmed on real dev logs (`stress_ramp.py`, realism/wave2 @ f9ef178): 0.3 m/s for 120 s gives hazardous output in 51 of 60 dev flights, 0.3 m/s x 60 s in 37, 1 m/s x 30 s in 19. 6 m: none; 12 m: misleading only. HIGHEST OPEN HOLE.
- Phase A, camera timing 0-60 ms: 0 hazardous, 0 misleading on dev and 195 random sites; availability unchanged. Rate-aware noise (U1) costs 0.4-0.7 points and gains nothing on smooth flights: keep off until rough flight (R2b) is built.
- Hover hole: closed-loop 10/10 captured -> 0/10 with unproven_ratio 8, flown without the 4 m minimum. Adopted. Exam test sites: neutral (482 -> 478 injected).
- 4 m minimum map bound adopted by the owner. Harder S1 mark adopted.
- S1 moving flight: FAIL, 19 of 20 (0 of 20 without our fixes). garden_city seed 4 reached the hover before any position was confirmed; a hover cannot confirm, so 5 min of right fixes were refused and it drifted to 17.8 m. 0 hazardous, 0 misleading. Flown with nav_system_v13map4.

- Strips swarm, 154 of 163 random sites (branches swarm/wave2-0..6 and shard 7 here; flown with nav_system_v13map4, exam before the creeps): availability +7.8 points per site (95 % 5.9 to 9.8), 39.4 -> 47.2 % of frames, no site worse, sites at 0 %: 34 -> 24. Natural 0/0. Injected 6,355 -> 6,392, i.e. unchanged (10 s 0 -> 13). Script `strips_report.py`. Not promoted: on dev the locked rule rejected strips, and they are not yet scored with the current champion or on creeps.
- World photo against map: at 11 of 155 certified random sites all flights share a shift above max(4 m, certified bound), at 6 above 10 m (r082, r194, r049, r042, r065, r184). Mostly woods. At r194 (11.5 m) and r042 the simulator's world photo is the odd one out among the archive years; at r065 lidar backs the map too. At r198 the MAP is the odd one out (7.0 m). Others: too few images or unclear. No hazardous or misleading output there, but only because the filter rarely got healthy: worst error while healthy 12.3 m (r169). So 133 of the 176 strip fixes > 10 m wrong lie at five of these shifted sites.

## Queue, highest expected safety gain first
1. Sequential innovation test (window or CUSUM) against ramps. Confirms: ramp hazards near 0 with dev availability down by <= 1 point. Rules out: natural false alarms cost more.
2. Correlation of fix error on the 780 random flights (sigma, time constant). Confirms a bias state is needed: sigma > 1.5 m with time constant > 20 s on a certified site.
3. Realism R1, R2b, R3, R4 (branch realism/wave2, pass marks committed): build, then 4 shards (needs the owner's direct go).
4. Search window that follows the filter's own uncertainty.
5. P(wrong match) from best peak against strongest sidelobe, checked against 0.19 % truly wrong places.
6. Lidar map correction, 6 m where there is no lidar.
8. Strips with the current champion on the creep exam, after item 1; then the locked rule.
9. Certificate: refuse or widen in woods, where aerial photos are off by up to 13 m. Confirms: every site with a shift above the bound is caught, at a small loss of good sites.
7. (Built, afabf76, off by default; pilot of 4 development flights fine, see results/closed_loop/pilot_confirm: healthy hover in 4 of 4 after 74-111 s of loop, one with a 60 s wrong match, 0 of 120 wrong fixes used. Next: attack_confirm, s1_confirm, s1_confirm_control, vertical_confirm.) S1: confirm before hovering (small loop until healthy). Confirms: garden_city seed 4 and the vertical start pass, attack_lost stays 0 of 10 captured. Then all 20 S1 flights again with the current champion.

## Where to resume
Strips swarm: shards 1 and 4 had 9 sites to go at 08:06 UTC on 2026-12-23; merge all branches, run strips_report.py, write the README section. Then re-fly attack_lost (10 flights) with the current champion. S1 moving flights are collected (FAIL, 19 of 20). Then queue item 1, after the usage reset at 09:50 UTC (paused at 65% on 2026-12-23 06:46 UTC).

## Decisions by the owner, 2026-12-23
- Slow creeps are part of the locked exam (`fb386b272852`): 18 m in 60 s, 36 m in 120 s, 30 m in 30 s. Champion: 7,030 creep hazards on dev, 7,248 on test. Baseline file score_creepexam_champion.json.
- 4 m minimum map error bound: yes. Harder S1 mark (moving flight, worse odometry, counts only where the same flight fails without our fixes): yes.
- Repo stays public; research published here with name and links left in.
- Hover fix (unproven_ratio 8): yes, against the locked rule. It is the champion now, `nav_system.py`. No open decisions.
