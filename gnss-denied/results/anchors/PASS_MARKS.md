# Anchors without false alarms: pass marks

Written 2026-12-23, 20:00 UTC, before any code or result. Ordered by the owner ("Fix the anchor false alarms after the reset").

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
