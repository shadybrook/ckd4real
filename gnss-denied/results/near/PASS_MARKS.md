# "Near": a weak match may keep trust, never make it

Written 2026-12-26 13:18 UTC, before the rule was run on any of the flights that decide. First of at most two tries.

**Why.** `results/loop/BOARD.md`: half of the time without a trusted position over India the matcher has a place and the gate throws it away. While the system is healthy, a match that is refused for its small margin and lies within 8 m of where the filter expects it is within 5 m of the truth in 4.03 % of all outputs of the ordinary-day flights, 5 to 10 m off in 0.31 %, further off in none (counted over all 68 flights, VER-5 to VER-8 too: these totals were seen, the rule was not run there).

**Rule** (`estimator_near.py`, `nav_system_near1.py`; everything else as in the version in use). A match the gate refuses for a weak peak or a small margin counts all the same if
1. the position was trusted at the last output, and the last match that passed the gate is at most 60 s old,
2. it lies within 8 m of where the filter expects it, with a margin of at least 0.03 and a peak of at least 0.1,
3. a second such match within 10 s, at least 20 m of ground away, agrees with it within 4 m.

It is believed to 3 m instead of 1 m. It is no witness, no "ground that matches" and no anchor copy. If the position is off by more than 8 m, the right weak matches lie outside and trust runs out as before.

**How it was chosen.** Every second flight of VER-1 to VER-4, day and hard, 10 forms (distance 6, 8, 10 m; margin 0 to 0.05; 30, 60, 90 s): day 19.6 % -> 24.1 to 26.6 %, hard 4.2 % -> 5.1 to 5.5 %, 0 / 0 for all; under attack (4 forms) hazardous 1,667 -> 1,667 and 179 -> 182. The middle form was taken, not the best.

Different from "second opinion" (closed): that rule let weak matches in anywhere when both matchers agreed, also to win trust. Both matchers see the same ground, so on repeating fields they err together. Here the independent witness is the system's own motion.

| # | Mark | Limit |
|---|---|---|
| N1 | Without attack: hazardous; misleading. India day and hard (VER-5, -7, -8), 13 areas of India, 780 random US flights | 0; not more than the version in use, in each set |
| N2 | Trusted time | India day at least 3 points more; no set less |
| N3 | Seven attacks, one placement a flight, each set: hazardous outputs, and per 1,000 trusted outputs | at most 1.05 times the version in use; not more |
| N4 | False speed of the odometry that nobody reports (0.3, 0.5, 0.8 m/s for 30 or 60 s, three starts a flight), day and hard and 13 areas together: runs with a hazardous output; misleading outputs | not more than the version in use; not more |
| N5 | Merged into `estimator.py` and `px4/online.py` with the switch off: every output as before; with it on: both give the same | bit-identical |

If all are met, it goes to the locked exam once, as a finished candidate. If N1, N3 or N4 is missed, it is not used. One second try is allowed only if a cause is found first.

**Limit of the test:** stored flights, filter only. The search window follows the stored flight, not the better position, so the gain in flight can be larger; new wrong matches from a changed window cannot appear here, they are looked for in new closed-loop flights afterwards.
