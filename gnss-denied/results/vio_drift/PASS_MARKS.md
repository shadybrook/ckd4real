# VIO drift, two fixes: pass marks

Written 2026-12-23, 16:11 UTC, before any code or result. Ordered by the owner ("Build both fixes").

## A. PX4 gets the corrected velocity (only with the ground lock on)

**What.** So far PX4 steers on VIO's raw velocity and hears from us only while we are healthy, so it drifts with VIO's error wherever the map gives no match (`central_valley`, 100 m).
In the hover the velocity we send is corrected so that its sum follows the ground lock; while moving, the error the lock has measured is taken off. If the filter is not healthy when the hover is due,
the drone first hovers until that error is measured (60 s of lock, 90 s at most) and only then flies the confirming loop. No position is sent while we are not healthy, as before.

| # | Mark | Limit |
|---|---|---|
| A1 | Lock off | filter and velocity sent bit-identical to today |
| A2 | Mark 4 of the ground lock again, same 10 flights (VIO error 0.2 m/s) | 0 hazardous, 0 misleading, never over 15 m from the commanded point; hover healthy over 90 % on average on sites with matches |
| A3 | The same on ground not used while building: seeds 3 and 4 of the 5 sites, VIO error 0.2 m/s | as A2 |
| A4 | Creep in the hover (`lock_creep` again) | 0 hazardous, alarm at most 5 s later than without the lock |
| A5 | S1 flights at 0.05 m/s (`lock_s1` again) | all 20 within 15 m, 0 hazardous, 0 misleading, healthy at most 1 point less than `lock_s1` |

## B. The protection level carries VIO's velocity error

**What.** The filter also carries what a constant VIO velocity error of 0.05 m/s (S1's spec, not tuned) would do to its estimate, through every prediction and every update, and adds the worst direction of it to the protection level.
While the ground lock holds, VIO is not used, so nothing is added. The estimate, the gates and the alarms are not touched.

| # | Mark | Limit |
|---|---|---|
| B1 | Against the champion on the same inputs | position, used matches and reasons bit-identical; protection level never lower. So no output can become less safe |
| B2 | Replay of the valid flights at random sites merged so far (140 sites, VIO error 0.05 m/s) | 0 hazardous at every site except `r169`, whose matches are wrong themselves |
| B3 | Random sites still being flown when this was written (23), not looked at before | 0 hazardous, except where the matches used are themselves more than 10 m wrong; such sites are named |
| B4 | Exam, dev split, locked promotion rule | promoted: 0 natural hazardous, misleading and injected not above the champion, availability at most 1.0 point less. The test split is scored once, after the choice, and only reported |
| B5 | 780 random development flights | availability at most 1.0 point less |
| B6 | S1 flights with the ground lock, replayed and then flown (A5) | healthy at most 1 point less |

A form simpler than B, a term that grows with the time since the last match used, is tried next to it. If B1 to B6 are met by both, the one with less availability lost on dev is taken. Every variant tried is reported, failures too.

**Known limits, stated beforehand.** A VIO worse than the spec is not covered by B, only by the lock. The lock assumes that VIO's velocity error stays the same, in map axes, when the vehicle moves again; in the simulator it does.
The simulated ground never moves. Matches that agree with each other and are all wrong (`r169`) are a different problem.
