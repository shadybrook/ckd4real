# Anchors without false alarms: pass marks

Written 2026-12-23, 19:54 UTC, before any code or result. Ordered by the owner ("Fix the anchor false alarms after the reset").

**What is wrong.** The anchors compare the filter with copies of itself that stopped listening to fixes. The test allows for a constant VIO velocity error of 0.05 m/s (S1's spec) as 0.05 m/s x age of the copy. But by then the filter has taken part of that error
for heading or scale, and after a turn, or when it moves off from a hover, the copy flies on with a wrong heading or scale. The test does not know that and calls right matches an attack: 7 alarms in 3 surveys with a perfect match in every frame.

**What is tried.** `estimator.Drift` carries the exact, linear effect of a constant VIO velocity error on the filter and on every copy (matrix B, states x 2 directions). Between filter and copy it makes M v, M = B(filter) - B(copy). The test allows for that instead of 0.05 m/s x age. Two forms, both tried:

- *spread*: M M' is added to the covariance of the difference (as today's term is),
- *bounded*: the difference is an attack only if no error v of at most 0.05 m/s explains it (smallest chi-square over all such v).

0.05 m/s stays fixed (spec). Gate, floor and all other settings of the anchors stay as they are. If neither form meets the marks, that is the result; further ideas get a new entry here before they are run.

| # | Mark | Limit |
|---|---|---|
| C1 | Off | bit-identical to round 12, batch and online |
| C2 | Surveys with a perfect match in every frame, VIO 0.05 m/s, 100 m (`ext/height_ceiling.py`): its 3 seeds and 7 new ones | no alarm; available at most 0.5 points less than without anchors |
| C3 | The 20 flights of `s1_confirm`, replayed (lock off) | no alarm; healthy in the survey at least 97 % (without anchors 99 %, round 12 about 53 %) |
| C4 | The 163 random-site flights, replayed (lock off); choice on the 140 of `vio_drift/sites_b2.txt`, the 23 of `sites_b3.txt` looked at once, after the choice | healthy in the survey at most 3 points less than without anchors; hazardous only at `r169`, not more than round 12 |
| C5 | Creeping and stuck wrong matches injected into those same flights, i.e. attack and VIO error together (the exam's kinds and generator) | hazardous outputs of every kind at most as many as round 12's |
| C6 | Exam, dev, locked rule against round 12 (`score_r12_coast.json`) | promoted. Test split scored once, after the choice |
| C7 | PX4, lock off: `creep` again | 0 hazardous in the 12 judged flights, alarm at most 5 s later than round 11's |
| C8 | PX4, lock off: `s1_confirm` again | at least 19 of 20 within 15 m (former champion without anchors: 19), 0 hazardous |

C2 to C5 choose the form. C6 decides the promotion, as always; the exam has no VIO velocity error, so it can show the price but not the gain. If C6 says no and everything else is met, the owner decides.

**Known beforehand.** Allowing for more must let slower attacks pass: a creep that looks exactly like a VIO error of up to 0.05 m/s can never be told from one. C5 measures that price. With the ground lock (on by default since today) the error is mostly gone, M is small, and both forms are stricter than today's term.

(Times corrected at 20:24: entries first carried estimated times, up to two hours late; these are the commits'.)

## Entry 2, 2026-12-23, 19:59 UTC: the cause above was wrong for the surveys; variants 3 and 4

**Result of variants 1 and 2 so far.** C3 met by both (survey healthy 52.8 -> 98.6 %, no alarm). C2 missed by both, worse than round 12: 50 and 48 alarms in 10 surveys against 27.

**Correction.** "What is wrong" above explains the flights (hover, then moving off), not the surveys. There the velocity error does nothing: without it 6 surveys give as many alarms. Without the slow wander of VIO's heading and scale error they give none (19 -> 0). Two reasons:

1. The test allows for less wander than S1's VIO has: the filter's 0.11 deg and 0.1 % per square root of a second, against 0.137 and 0.137 (1.5 deg and 1.5 %, half of the variance wandering with 120 s: sqrt(2/120) x 1.06).
2. The gate, 6.0, is the 95 % point of chi-square with two axes. A right model would still raise an alarm in 5 % of independent tests, and there is a new copy every 10 s.

**Variant 3, *spec + gate*.** Like *spread*, plus the covariance that S1's wander adds to the difference of filter and copy beyond what the filter assumes (exact, linear, carried along as B is; the filter itself is not changed). The gate is set from false alarms only: at most 1 in 100 flight hours, from the statistic's distribution in 40 new surveys (seeds 100 to 139, 31 h) without alarms, upper tail extrapolated as exp(-q/2) if needed. It is fixed before any attack is looked at.

**Variant 4, *two steps*.** Only if variant 3 misses C5 or C6. Between today's gate 6.0 and the new one no alarm, but the protection level reaches from that copy (distance to it + pl_k of its sigmas, `Anchors.reach`): a doubt makes the output unhealthy for as long as it lasts and does not throw the position away.

Marks C1 to C8 stay as they are.

**Gate of variant 3: 17**, fixed 2026-12-23 before any attack was run (written right after the 40 surveys; committed only with entry 3 at 20:08, so the commits alone do not prove the order). 40 surveys, 30.9 h, exact allowance and S1's wander in the test: median 1.52 (a right model: 1.39), 29 separate crossings of 8 (0.94 per hour), 3 of 10, 1 of 14, worst 15.6.
From the best counted point: 8 + 2 ln(0.94 / 0.01) = 17.1. Without the wander in the test: 11 crossings of 6 per hour, 1 per hour even at 12.

## Entry 3, 2026-12-23, 20:08 UTC: results of variants 3 and 4; variants 5 and 6, the last two

| Variant | C2: alarms / available (at least 99.2 %) | C3: survey | C4: survey (without anchors 53.9 %) | C5, `s1_confirm`: creeps, hazardous (round 12: 0) | C6 preview, injected (round 12: 2,996) |
|---|---|---|---|---|---|
| 3, spec + gate | 0 / 99.7 % | 98.6 % | 53.9 % | 602, missed | 7,047, missed |
| 4, two steps | 0 / 97.8 %, missed | 98.6 % | not run | 34, missed | 3,430, missed |

**Why.** The exam flies at 10 m/s. There a match that creeps at 0.3 m/s looks like a heading error of 1.7 deg or a scale error of 3 %, about two sigma of S1's VIO (1.5 deg, 1.5 %). A test that allows for S1's wander must see it later. The exam's own VIO hardly wanders (heading 0.37 deg within a flight), so there the allowance is pure loss. C2 and C6 pull against each other, and I do not expect any setting to meet both.

**Variant 5.** Doubt by the exact allowance *without* the wander, gate 6.0 (today's strictness, right about the velocity error); alarm as in variant 3 (with the wander, 17). Expected: C3, C4 as without anchors, C6 near round 12, C2 missed at about 94 %.
**Variant 6.** Variant 5 with copies kept up to 120 s instead of 60 s, because the longest creep of the exam takes 120 s.

These are the last variants. If none meets C1 to C6, the best goes to the owner with its price, unpromoted.

## Entry 4, 2026-12-23, 20:22 UTC: result of variants 5 and 6; none is adopted; the ground lock at the sites with alarms

| Variant | C2: alarms / available | C3: survey | C4, 140 sites: survey | C5: creeps, `s1_confirm` / 140 sites | C6 preview, injected | Verdict |
|---|---|---|---|---|---|---|
| round 12 | 27 / 88.7 % | 52.8 % | 26.0 % | 0 / 1,194 | 2,996 | champion |
| 3, spec + gate | 0 / 99.7 % | 98.6 % | 53.9 % | 602 / 7,149 | 7,047 | missed C5, C6 |
| 4, two steps | 0 / 97.8 % | 98.6 % | 53.8 % | 34 / 2,731 | 3,430 | missed C2, C5, C6 |
| 5, strict doubt | 0 / 93.9 % | 98.6 % | 53.7 % | 31 / 2,503 | 3,109 | missed C2, C5, C6 |
| 6, the same, copies to 120 s | 0 / 85.8 % | 98.6 % | not run | 31 / not run | 3,043 | missed C2, C5, C6 |

Variants 1 and 2 missed C2 (50 and 48 alarms). C1 is met: off is bit-identical, and online = batch for variants 4 and 5 also under creeps (20,770 frames each). Six variants tried, **none is adopted, round 12 stays**. The 23 kept sites and the test split were not looked at; C7 and C8 were not flown, because there is no candidate.
Part of the price is that the output is healthy more often (54.6 instead of 40.6 % of all frames at the 140 sites), but the marks are the marks.

**What the flights already flown show.** With the ground lock (default since today) round 12 raised no alarm in the 40 natural flights of `drift_s1`, `drift_fresh`, `drift_bias20` (9.1 h with hover); without it 12 in 4.3 h (`s1_confirm`). The lock takes away the velocity error that the anchors mistake for an attack, and it costs no detection. Those are 5 dev sites.

**Flown now:** 24 sites (`sites_d.txt`), drawn with seed 20261223 from the 57 of 140 where round 12 raises a false alarm without the lock. Same start, wind and noise as in `random_sites`, but with the lock (`random_sites_lock`). Imagery is fetched again. Not valid: frame gap over 2.5 s or simulator error (flown again).

| # | Mark | Limit |
|---|---|---|
| D1 | False alarms | in at most 1 of 24 flights (without the lock: 24 of 24) |
| D2 | Healthy in the survey | at most 3 points less than the same flights replayed without anchors |
| D3 | Hazardous outputs | 0 |

If D1 to D3 hold, the false alarms after a hover are solved by the lock and the anchors stay as strict as they are. What remains then is the wander on long, fast legs: replayed without a velocity error, round 12 raises 1 alarm in 10 h at 4 m/s, but 14 in 4 h at 10 m/s (available 99.0 and 90.4 %).

### Result of D1 to D3 (22:15 UTC): all met

24 of 24 flights valid, 5.3 h (`px4/lock_sites_report.py`; `r182` was cut off by the time limit of the first run and flown in a second one).

| Mark | Result |
|---|---|
| D1, false alarms | met: 1 flight of 24 |
| D2, healthy in the survey | met: 93.3 %, without anchors 95.1 % |
| D3, hazardous outputs | met: 0 (misleading 0) |

The same 24 sites, seeds and wind, without and with the lock: healthy in the survey 22.5 -> 93.3 %, misleading outputs 170 -> 0, most metres from the commanded point (median) 21.7 -> 4.8, worst 32.7 -> 8.8, flights over 15 m 18 -> 0.
These sites were chosen because they had an alarm, so the gain at an average site is smaller, and where the map gives no matches the lock does not help the survey.
The one alarm (`r120`, 225 s into the survey) is neither VIO nor lock: the matches there were 5.5 m off for more than a minute and then jumped to 1.9 m. The anchors took the jump for an attack; the level rose from 11 to 20 m.

**So the false alarms after a hover are solved by the lock, and the anchors stay as strict as they are.** Open: fast long legs (14 alarms in 4 h at 10 m/s, replayed).

## Entry 5, 2026-12-24, 09:32 UTC: variant 7, more scale and less heading wander, as a real VIO shows it (written before any run)

**Why.** On three stretches of a recorded flight (`results/ext/VIO_STUDY.md`) a real VIO's summed velocity wandered by 0.041 to 0.062 deg and 0.123 to 0.155 % per root second. The filter assumes 0.11 deg and 0.10 %. The alarms with the real VIO (2.7 per hour) come from scale.
**What.** `theta_rw_deg_per_sqrt_s` 0.065 and `scale_rw_per_sqrt_s` 0.0016: the largest measured values, rounded up. In the whole filter, not only in the copies. Beside it, for comparison only: scale alone widened (0.11 deg, 0.0016). No other value is tried.
**Checked offline, in this order:** (1) alarms with the real VIO on the three stretches: this is where the numbers come from, so it can only fail the idea, not prove it; (2) the ten surveys with S1's VIO, which has twice the heading wander of the real one: expected to get worse; (3) dev exam: injected hazardous outputs against 2,996 of round 12 and availability against 29.44 %.
**Rule.** Dropped if (1) is not at least halved or (3) is above 2,996. If it survives, it is only a candidate: it needs another recorded flight (paused until January) before the promotion rule is even tried. S1's VIO model is not changed to make it pass.

### Result of entry 5 (2026-12-24, 09:46 UTC): dropped, round 12 stays

| Settings | (1) real VIO, summed velocity: false alarms in 6 h / available | (2) ten surveys, S1's VIO: alarms / available | (3) dev exam: injected hazardous / available |
|---|---|---|---|
| round 12 | 16 / 87.9 % | 27 / 88.7 % | 2,996 / 29.44 % |
| variant 7 (0.065 deg, 0.16 %) | 6 / 94.3 % | 58 / 75.7 % | **3,003** / 29.27 % |
| scale only (0.11 deg, 0.16 %), comparison | 4 / 94.5 % | 18 / 92.3 % | 3,063 / 28.91 % |

(1) is met (more than halved), (3) is missed by 7 outputs: 3,003 against at most 2,996. Dropped, as written. The comparison misses it too. 0 hazardous and 0 misleading without attacks in all runs. Eight variants tried so far, none adopted.
**What it teaches.** Every widening of what the anchors allow buys fewer false alarms with a few more outputs under slow attacks (here +2 % for a quarter of the alarms). The scale is the part that matters with the real VIO; less heading wander brings nothing there and costs a lot with S1's. A way out would be to *measure* the scale better (for example from the matches on straight legs, or a height sensor), not to allow for more. Needs its own entry.
