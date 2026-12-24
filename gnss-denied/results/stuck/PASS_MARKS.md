# Stuck matches: the memory test

Marks written 2026-12-24 15:16 UTC, before the test saw any attack. Loop round 1, first of at most two tries for this cause.

**Diagnosis** (dev, round 16, toughened exam; `diagnosis.json`). A "stuck" match rides along with the vehicle at a fixed wrong offset (10 to 60 m) for 30 or 60 s. 13 bursts give all 470 hazardous outputs. In none of them was the system trusted when the burst began.
- **7 bursts, 271 outputs: nothing was known.** No usable match since the start, the start known to 25 m. A fixed offset looks exactly like a map that is shifted by it. Nothing measured on board contradicts it, so no check on these data can find it.
- **6 bursts, 199 outputs: known and forgotten.** Right matches came before (`garden_city` loop 3: 215 usable ones within 120 s), but the filter weighs a new story against the last 40 s only.

**Not used, on purpose:** the exam's injected matches all have the same quality values (0.5 / 0.2 / 0.3) and come in every frame. A test on that would beat the exam, not the problem. Nor a longer burst of agreeing ground than the exam's bursts have (300 or 600 m): it would pass by construction.

**The test** (`sim/s0/memory.py`). Every usable match belongs to a story, and stories are kept. The filter's own story and each other one are fitted together with everything S1's odometry may do in between, plus a jump. If the jump is needed (chi-square over 6.3), both cannot be right, and the filter's existing rule applies (`conflict_ratio` 3): believed only with three times the independent ground of the other. The memory ends by itself, when the odometry can no longer tell the two places apart.
The limit comes from the spec alone: 95 % of synthetic flights with two right stories stay below 6.23. Not tuned on flights or attacks.

| # | Mark | |
|---|---|---|
| T1 | Dev, stuck matches (30 and 60 s) | at most 352 (round 16: 470, so at least a quarter less); no kind of attack above round 16 (0 / 0 / 85 / 385 / 104 / 209 / 0) |
| T2 | Dev, without attack | 0 / 0, available at least 29.71 % (round 16: 30.21, so at most 0.5 less) |
| T3 | 652 random flights, once, only if T1 and T2 are met | available at most 1.0 point below round 16 (40.91 %), 0 / 0, stuck matches lower in sum and no kind above round 16 (0 / 0 / 599 / 1,306 / 1,241 / 1,715 / 0) |

If all are met: the locked exam once, against round 16 (rule 4b).

**Dev: T1 and T2 met at the first try (15:18 UTC, `dev1.md`).** Stuck 85 + 385 = 470 -> 34 + 304 = **338**, all attacks 783 -> 651, available 30.21 % before and after, 0 / 0.

**Beside T3, for information, no mark** (written before it ran): lengths and offsets the exam does not have (20, 45, 90, 120 s; 60 to 150 m), and the same bursts with the start known to 3 m instead of 25 m (`stuck_shapes.py`); false alarms in the recorded closed-loop flights (`creep_replay.py --test memory`).

**652 random flights, once: T3 met** (`random1.md`). Stuck 599 + 1,306 = 1,905 -> 128 + 1,088 = **1,216**, all attacks 4,861 -> 4,166, no kind above round 16, available 40.91 -> 40.90 %, 0 / 0. One flight of 652 loses trusted time.

**What the test missed on dev:** `central_valley` loop 3 (67 of the 338 left). It sees the contradiction (chi-square 151), but the right matches covered 2 patches and the false ones 6, so the false story has three times the ground. The rule was not changed for this one case.

**Other lengths and offsets** (`shapes1.md`, dev, one fresh burst per flight): **hardly any gain, 1,980 -> 1,904.** Only the 120 s bursts improve. Where nothing was known before, or the false story outlasts three times the right one, the memory has nothing to say. The exam's few bursts on dev flatter it.
**The same with the start known to 3 m: 2,334 -> 2,334, no gain**, and no better than with 25 m. The filter does not use the start as evidence.

**Recorded closed-loop flights without attack** (`replay1.md`, 215 flights): healthy 72.6 -> 72.6 % (dev sites), 36.6 -> 36.2 % (random sites), 90.7 -> 89.4 % (ground lock); 11 flights lose some, the worst 24 points.

**Found on the way** (`stuck_start.py`, dev): with a start known to 3 m, the odometry since the start contradicts 38 of the 39 false stories that are believed (2,294 of 2,334 hazardous outputs). Every flight in PX4 starts like that. That is the second try, below, with its own marks.

All marks of the first try are met, nothing was tuned in between. Next: the locked exam, once, against round 16.

**The locked exam, once (15:28 UTC, `../gauntlet/score_stripexam_memory1.md`): PROMOTE over round 16 (4b) and over round 12 (4a). Round 17.** Test 395 -> 305 (0 / 0 / 0 / 0 / 32 / 273 / 0), stuck 90 -> 0, available 36.73 -> 36.73 %. Dev 783 -> 651, available 30.21 -> 30.21 %. 0 / 0 on both. Lock checks pass before and after.

## Second try: the start as evidence (15:27 UTC, marks before its first run)

A start known better than 5 m (the filter's own limit `acquire_sigma_m`: above it the position is unknown) is evidence like a story. If the odometry since the start contradicts the filter's own story, the system is not trusted, however much ground the story has. That ends by itself when the odometry can no longer tell.
The start's own limit is 6.9: 95 % of synthetic flights with a right start (3 m) and a right story stay below 6.82.
**The exam cannot show it:** its start is known to 25 m, so there the second try is the first, bit for bit. It is judged on flights that start as in the closed loop: 2 m wrong per axis, told 3 m. Known beforehand: the count of 38 of 39 above, with 3 m per axis on dev. So the random flights decide.

| # | Mark | |
|---|---|---|
| U1 | Start known to 25 m, dev | identical to the first try, every number |
| U2 | Dev, exam's attacks and the other lengths, 3 m start | stuck matches at most a quarter of the first try's with the same start, no kind of attack above it, 0 / 0 without attack, available at most 1.0 point less |
| U3 | 652 random flights, 3 m start, once, only if U1 and U2 are met | stuck matches (30 and 60 s) at most half of the first try's with the same start, no kind above, 0 / 0, available at most 1.0 point less |
| U4 | Recorded closed-loop flights without attack (215) | healthy at most 1.0 point less than with the first try, in each set |

If all are met, the start as evidence goes into the version for the closed loop. No exam score: there is nothing for the exam to score.

### Result of the second try (15:33 UTC): U2 and U4 missed, NOT adopted, U3 not flown

| # | Result | |
|---|---|---|
| U1 | 74,772 frames identical to the first try | met |
| U2 | Exam's attacks, 60 dev flights: stuck 202 -> **0**, all 471 -> 255 (`start_dev.md`). Other lengths: 2,277 -> **40** (`start_shapes.md`). 0 / 0. **Available 36.91 -> 35.81 %, 1.10 points less** | **missed** (at most 1.0) |
| U3 | not run: only allowed if U1 and U2 are met | - |
| U4 | Healthy 72.6 -> 68.8 % (dev sites), 36.2 -> 33.9 % (random sites), 89.4 -> 76.4 % (ground lock); 89 of 215 flights lose time (`start_replay.md`) | **missed** (at most 1.0 point) |

**Why U2:** one flight of 60. `amboy` loop 0 drew a start 6.7 m wrong (told 3 m; chance about 0.4 %), and the level came out just over 15 m. Not repeated with other random numbers.

**Why U4** (`why_start.py`, samples every 30 s while trusted, every fourth random site):
- The test knows only the straight line between start and story, not the way flown, and so underrates the odometry's error. With the way flown the share of samples over the limit falls from 4.9 to 3.1 % (dev sites) and 6.8 to 4.3 % (random sites). Better, not enough: 6 of 20 and 11 of 31 flights still have one. The rest is not explained yet.
- In flights with the ground lock the logged odometry jumps (median 3.4 m) where it is corrected afterwards. The live filter starts again from the corrected path, the log does not show it. So these 24 logs cannot judge this test. The same holds for the ground lock rows in `replay1.md` here and in `../creep/`: their losses may be too high.

**What stays:** a known start is strong evidence against stuck matches, and the filter ignores it. Both tries for this cause are used. A third needs the owner's yes and new marks, on flights not used so far: the way flown between start and story, and live flights with the ground lock instead of logs.

**Live** (`px4/round17.py`, `live_equal.txt`): the first try, round 17, equals the exam's version frame by frame on 216 dev flights. Not flown in the closed loop yet.

## Third try: the start as evidence, with the attitude error (2026-12-24 16:23 UTC, marks before it saw any attack)

Allowed by the owner on 2026-12-24, on the two conditions named above: the way flown is modelled, and it is judged on flights not used so far.

**What caused the false alarms** (used flights only; odometry of the ground-lock flights rebuilt as the live filter had it):

| Errors switched on | Samples over the limit: dev sites / random sites / ground lock |
|---|---|
| all | 3.1 / 3.8 / 7.9 % |
| only the odometry's | 0.0 / 0.0 / 0.0 % |
| only the matches' | 1.3 / 2.1 / 7.1 % |

The match error turns with the vehicle: in `west_texas` 5 it lies 2 to 3 m to the left of the flight direction on every leg and changes sign at each turn. That is the camera's attitude error (0.5 deg per axis, half of it constant). In a turn it looks like a drift, and the test extrapolated that over up to 500 s back to the start.

**The test** (`sim/s0/start.py`): the way flown; the attitude error through each match's own sensitivity, computed on board, with the size from S0's spec; matches over the same 80 m share their error. The limit is 7.4, from the spec alone: at most 5 % false alarms in the harder of two kinds of synthetic flight (hover and survey: 95 % below 7.39; circles: 6.00). Not tuned on flights or attacks.
**Before these marks:** a first draft without the attitude error, limit 7.9, still gave 3.1 / 3.8 / 7.9 % on the used flights and was dropped; six descriptions of the match error were compared there. With the attitude error (limit still 7.9) the used flights lose 0.00 points. A test that never fires would do that too, so X2 and X3 decide.

| # | Mark | |
|---|---|---|
| X1 | Start known to 25 m, dev | identical to round 17, every number |
| X2 | Dev, exam's attacks and the other lengths, start 2 m wrong per axis, told 3 m, fresh start errors. Dev was used by the second try: a gate, not the proof | stuck matches at most a quarter of round 17's with the same start, no kind of attack above it, 0 / 0 without attack, available at most 1.0 point less |
| X3 | 652 random flights with such a start, once, only if X1 and X2 are met. Never flown with a known start | stuck matches (30 and 60 s) at most half of round 17's, no kind above it, 0 / 0, available at most 1.0 point less |
| X4 | The 25 ground-lock flights of sub-session B that no test has seen, without attack | trusted at most 1.0 point less than with round 17's tests, 0 hazardous |
| X5 | Live in PX4 with the ground lock, after round 17's flights, only if X1 to X4 are met | own marks before the first flight |

If a mark is missed, the third try is not adopted. There is no fourth without the owner.

### Results of the third try so far (16:27 UTC): X1, X2 and X4 met, X3 is running

| # | Result | |
|---|---|---|
| X1 | 74,772 frames identical to round 17 (`start3_same.md`) | met |
| X2 | Exam's attacks, 60 dev flights: stuck 211 -> **0**, all 510 -> 299 (`start3_dev.md`). Other lengths: 2,304 -> **174** (`start3_shapes.md`; left are bursts of 45 to 120 s). No kind above round 17, 0 / 0, available 36.92 -> 36.92 %, no flight loses trusted time | met |
| X4 | 25 unseen ground-lock flights: trusted 46.4 -> 46.4 %, no flight loses, 0 hazardous (`start3_replay.md`) | met |

The first run of X1 and X2 stopped with a program error before any result (values stored as text); fixed, nothing else changed. Creeps stay as they were (132 and 167): this test does not see them.

**Idea weighed (16:27 UTC), not used: a limit from each flight's own trusted fixes instead of one fixed limit.** It came with the owner's go-ahead, as a suggestion. With only the odometry's errors switched on there was no false alarm (0.0 % in all three sets), so differing drift was not the cause. Such a limit would also be learned from the very matches the test has to doubt: a wrong match that is believed would widen it. Changing the test now, after its marks, would be another variant.

### X3, the 652 random flights, once (16:34 UTC): met (`start3_random.md`)

| Part of the mark | Round 17 | Third try | |
|---|---|---|---|
| Stuck matches (30 and 60 s), at most half | 67 + 1,269 = 1,336 | 0 + 147 = **147** | met |
| No kind of attack above round 17 | 0 / 1 / 67 / 1,269 / 1,226 / 1,580 / 0 | 0 / 1 / 0 / 147 / 1,226 / 1,499 / 0 | met |
| Without attack | 0 / 0 | 0 / 0 | met |
| Available, at most 1.0 point less | 41.74 % | 41.45 % (-0.29) | met |

All attacks together 4,143 -> 2,873. The loss of trusted time sits in 7 of the 652 flights, so those few lose a lot (about 27 points each on average, from the rounded figures). Dev and the recorded PX4 flights showed no loss at all: without the random flights this cost would have gone unseen.
**X1 to X4 are met. X5, live in PX4, comes next, with its own marks (`../live18/PASS_MARKS.md`), after round 17's flights and the usage reset at 17:40 UTC.** Not adopted before that.

**X5, live in PX4, 20:18 UTC: missed** (W3 and W4 of `../live18/PASS_MARKS.md`). 30 m off for 225 s no longer fools it (945 -> 0), 20 m off for 300 s still does (1,764 -> 1,177), and in two flights it was worse than round 17. Not adopted, cause closed.
