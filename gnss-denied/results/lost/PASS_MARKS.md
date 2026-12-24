# The filter is told that the odometry is lost

Written 2026-12-24 19:11 UTC, before any run of this change. Found in the owner's Duet chat (https://claude.ai/artifact/PnP3czHsDZCR9yw1s3vkH4): the filter always believes the odometry step. If the odometry freezes or carries on blindly and no match comes, it goes on claiming a position (there: 440 of 571 runs trusted at that moment became hazardous with round 12, 434 with round 17). Read in our code: true, `run_filter` has no input for it.

**The change.** A frame may carry `odo_lost`: the step into this frame is not valid. Without the mark nothing changes. With it (`lost.py`, `estimator.run_filter`):
- the step is replaced by the last speed (mean of 3 to 1 s before the loss), and the position's uncertainty grows as for a constant speed error of 3 m/s (1 sigma), the Duet chat's number;
- no match and no strip is used and the level is at least 15 m: **no trust without odometry**, however good the matches look, because nothing can check them then;
- all evidence that rests on the odometry path starts anew: witnesses, rival stories, copies, creep and memory test. Trust afterwards has to be earned with fresh ground. Strips (400 m of path) count again only after 400 m with odometry.

**Runs.** Replay, faults of 5, 10 and 30 s, one place per flight drawn by a fixed seed, odometry frozen or carrying on. Matches kept, none during the fault, or a wrong match (10 to 60 m off, as in the exam) for 30 s from the start of the fault. Matches more than 60 m from the filter's prediction are left out, as the matcher would not look there. Round 12 and round 17, each with and without the input.
Sets: 60 dev flights (building); one flight at each of the 163 random sites (seen in the Duet chat for this idea, so no proof); **sub-session A's 144 Veraval flights in gusts, never used for this: these judge.**

| # | Mark | Limit |
|---|---|---|
| N0 | No fault, all sets | every output identical to today's |
| N1 | Fault reported, matches kept or none | 0 hazardous |
| N2 | the same | 0 misleading |
| N3 | Level in every frame without odometry | at least 15 m |
| N4 | Fault plus wrong match | not more hazardous outputs than today |
| N5 | Matches kept, from 60 s after the fault on | at least 80 % of the trusted time without a fault |

Told beside them: the fault reported 1 s late; time until trust returns.
**Known limits.** It covers a tracker that knows it is lost. One that slips or halves the motion without noticing is not covered. How soon a real tracker reports is unknown. In the runs with today's filter the strips stay right during the fault, which flatters today's round 17. If all marks are met: flights in PX4 with their own marks. At most two tries.

**Order, for the record (19:12 UTC):** the replay tool was tried on two dev and two gust flights before this file was committed, and the first lines of its table were seen. The marks above were written before that and are unchanged.
