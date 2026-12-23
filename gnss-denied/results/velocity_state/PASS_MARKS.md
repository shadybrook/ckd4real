# Velocity state (round 12): pass marks, written before it was built (2026-12-23)

Problem: with correct fixes, the champion of round 11 is honest at the 0.05 m/s VIO velocity error of our spec, but the filter behind the anchors becomes misleading from
0.12 m/s and hazardous at 0.2 m/s; the anchors turn that into "not healthy" from 0.07-0.1 m/s on.
Change: two filter states for a slowly changing VIO velocity error (east, north).

Judged on dev sites and on the random development flights only. "VIO error v" = a constant velocity error of v m/s in a random direction added to the logged odometry.

| # | Mark | Limit |
|---|---|---|
| 1 | Natural flights with a VIO error of 0, 0.05, 0.1 and 0.2 m/s, exam dev and 780 random flights | 0 hazardous, 0 misleading |
| 2 | Availability with 0.1 m/s / 0.2 m/s, against the same system without VIO error, dev and random | at most 1 / 3 points lower |
| 3 | Synthetic flight with a 5 min hover, 0.2 m/s | 0 hazardous, 0 misleading, healthy at least 90 % of the time |
| 4 | Availability without VIO error, against the champion, dev and random | at most 1 point lower |
| 5 | Exam dev, every injected kind | not above the champion (the locked rule) |
| 6 | 780 random flights and `stress_ramp.py`, sum of injected hazards | not above the champion |
| 7 | Everything switched off | champion bit-identical; online filter bit-identical to the offline one |

Added 11:26 UTC, after the research report and after the plain velocity state had failed marks 4 to 6, before any result of the two-filter handover was seen:

| # | Mark | Limit |
|---|---|---|
| 8 | Natural flights with a VIO scale error of 2, 4 and 6 % (the logs hold 1 %), dev and random | 0 hazardous, 0 misleading; not less available than the champion on the same flights |
| 9 | Creeps of 0.1 and 0.2 m/s for 120 s on dev flights, with and without a 0.1 m/s VIO error | hazardous outputs not above the champion |

Then: candidate committed, test sites scored once, locked rule. The exam's VIO has no velocity error, so the rule cannot see the benefit; if it rejects for that reason alone, the
owner decides. Closed loop last: S1's flights with 0.2 m/s instead of 0.05 m/s, against the champion on the same flights.
