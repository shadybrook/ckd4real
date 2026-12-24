# Slow creeps: the creep test

Marks written 2026-12-24 14:44 UTC, before the test saw any attack. Loop round 1, first of at most two tries for this cause.

**Diagnosis** (dev, round 15, toughened exam; `diagnosis.json`). 34 of the dev creeps still give 1,440 hazardous outputs of the 1,910 left. 1,317 of them (29 creeps) begin before the system was ever trusted in that flight.
The filter takes the creep for a heading and scale error of the odometry. In a turn that error has to swing (`garden_city` loop 3: scale -1.7 to +1.2 % within a minute). Every one becomes hazardous 49 s or later after it began, which is when 0.3 m/s has made 15 m. 184 of the 371 hazards of the 18 m creep come after it has ended, while the system still trusts itself.
What was tried before and failed: copies kept 120 s instead of 60, other allowances in the anchors (`results/anchors`): they judge only what happens after trust began.

**The test** (`sim/s0/creep.py`). Matches that agree with each other form a story, from its first match on, used or not. Match minus odometry is fitted with everything S1's odometry may do, plus a steady creep since the story began. If the creep is needed (chi-square over 6.9) the system is not trusted; nothing else changes.
The limit comes from the spec alone: with odometry exactly as in S1's spec and right matches, 5 % of synthetic flights have a false alarm within 120 s. It was not tuned on flights or attacks.
**What it cannot do:** at 50 s a creep stands out by about 6 on the same scale, at 60 s by 10 (computed on the exam's paths). So about half are caught by the time they become dangerous, most of the rest within the next 10 to 20 s.

| # | Mark | |
|---|---|---|
| K1 | Dev, attacks | at most 1,430 (round 15: 1,910, so at least a quarter less), no kind above round 15 (0 / 0 / 85 / 385 / 371 / 1,069 / 0) |
| K2 | Dev, without attack | 0 / 0, available at least 29.74 % (round 15: 30.24, so at most 0.5 less) |
| K3 | 652 random flights, once, only if K1 and K2 are met | available at most 1.0 point below round 15 (41.3 %), 0 / 0, attacks lower in sum and no kind above round 15 (0 / 0 / 599 / 1,306 / 2,638 / 8,226 / 50) |

If all are met: the locked exam once, against round 15 (rule 4b).

**Dev: K1 and K2 met at the first try (14:45 UTC, `dev1.md`).** Attacks 0 / 0 / 85 / 385 / 104 / 209 / 0 = **783** (1,910), available 30.21 % (30.24), 0 / 0.

**Doubt, and a stress run beside K3** (written before it ran). The exam's creeps go in a straight line on the map at a constant speed from the truth, and that is the very shape the test fits. So other shapes, dev flights, same places and lengths as the exam's 36 m creep, for information, no mark: 0.2 m/s; 0.5 m/s; speed swinging between 0 and 0.6 m/s every 40 s; direction turning by 90 deg on the way; and one that turns with the vehicle's own course (always to its right). The last is exactly a heading error of 1.7 deg: expected not to be seen, by this or any test that has only odometry and matches.

**Other shapes of creep** (`shapes1.md`, dev, for information). Seen as well as the exam's: swinging speed 663 -> 84, direction turning by 90 deg 991 -> 83, 0.5 m/s 580 -> 93. Slower is harder: 0.2 m/s 1,453 -> 510. **Not seen, as expected: a creep that turns with the vehicle's course, 1,122 -> 1,097.** It is the same as a heading error of 1.7 deg. The exam has no such creep, so its number flatters this test to that extent.

**652 random flights, once: K3 met** (`random1.md`). Attacks 12,819 -> **4,861** (18 m creep 2,638 -> 1,241, 36 m 8,226 -> 1,715, 30 m 50 -> 0, stuck unchanged), available 41.31 -> 40.91 %, 0 / 0. 23 of 652 flights lose trusted time to a false alarm; worst site `r050`, -9.5 points.

**Recorded closed-loop flights without attack** (`replay1.md`, 215 flights in PX4, most with a constant VIO velocity error of 0.05 m/s; for information). Healthy time 72.7 -> 72.6 % (dev sites), 36.8 -> 36.6 % (163 random sites), 91.1 -> 90.7 % (24 with the ground lock); 19 flights lose some. The 469 hazardous outputs in `random_sites` are those of the version flown then (before round 12); the creep test does not change them.

All marks met at the first try, nothing was tuned in between. Next: the locked exam, once, against round 15.

**The locked exam, once (14:58 UTC, `../gauntlet/score_stripexam_creep1.md`): PROMOTE over round 15 (4b) and over round 12 (4a). Round 16.** Dev 1,910 -> 783, available 30.24 -> 30.21 %. Test 1,240 -> 395 (0 / 0 / 57 / 33 / 32 / 273 / 0), available 36.73 -> 36.73 %. 0 / 0 on both. Lock checks pass before and after.

**What is left on dev:** 470 of 783 are matches stuck at one false place for 30 or 60 s (13 flights); the test cannot see those, they do not creep. 313 are creeps in 17 flights; all lie between 49 and 73 s after the start, with the test value still below the limit.

**Live** (`px4/round16.py`, `live_equal.txt`): 216 dev flights, 74,772 frames, identical to the exam's version. Not flown in the closed loop yet; that gets its own marks.
