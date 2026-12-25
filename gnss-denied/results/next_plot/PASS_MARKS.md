# Repeating ground: does the matcher lock one field over? Pass marks

Written 2026-12-25, 02:49 UTC, after the code, before its first run. Point 5 of the owner's work order of 2026-12-24 (idea of another session). It matters for India: Punjab and Haryana are full of plots of one size.

**Question.** The search window reaches 60 m each way. When the filter is further off than that, the true place is not in the window at all. Does the front end then stay silent, or does it take the next field for the right one, and does it do so again and again at the same offset, so that a wrong story looks consistent?

**Test** (`sim/s0/next_plot.py`). The 12 dev sites of the exam, 6 loops each, the pictures stored from the flights, every second one. The window's centre is put D away from the true place, the same D for a whole loop: 90, 130, 180 and 250 m, two directions each, drawn by a fixed seed, the truth always at least 15 m outside the window. **Every accepted match is wrong.** Gates and fusion as in use, nothing is tuned. Control: D = 0.

| # | Measure | Mark |
|---|---|---|
| P1 | Accepted wrong matches, all sites | at most 0.2 % of the windows (one in about four minutes at two pictures a second) |
| P2 | The same for every single site | at most 1 % |
| P3 | A story that repeats: three accepted matches within 10 s whose errors agree within 6 m | in none of the 576 series (12 sites x 6 loops x 8 displacements) |
| P4 | Control D = 0: accepted matches more than 10 m wrong | none, and more accepted than in any displaced case |

**If P3 is missed,** the cause is looked for in the pictures of that series, and the filter's reaction is checked in a replay before anything is changed.
**Known limits:** only two of the 12 sites are farmland (chandler, central_valley), none has the tiny identical plots of Punjab. A clean result here does not clear Punjab; that needs the Indian set (`results/india_wide/`).
