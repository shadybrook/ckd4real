# A second opinion lets weak right matches through

Written 2026-12-24 18:10 UTC, before any candidate was run. Development ground only. First of at most two tries for this cause. The locked exam, its scorer and the promotion rule are not touched.

**Cause.** The gates refuse 268 of 718 real pictures although the best place is right (`results/ext/why_lost.md`). `matcher_v2` finds every place twice, by normalised cross-correlation and by phase correlation, and logs how far the two are apart (`v2_agree_m`). Nothing uses it. Diagnosis (`sim/s0/ext/second_diag.py`), refused matches with signal where the two are within 2 m of each other:

| Margin over the runner-up | German real pictures, right / wrong (> 10 m) | Our dev flights, right / wrong |
|---|---|---|
| under 0.01 | 1 / 0 | 80 / 5 |
| 0.01 to 0.03 | 3 / 0 | 164 / 4 |
| 0.03 to 0.06 | 18 / 0 | 174 / 1 |
| 0.06 to 0.15 | 147 / 0 | 260 / 1 |

For comparison: the gates in use accept 9,994 matches on the same dev flights, 222 of them more than 10 m off.

**Rule** (`gates.GateConfig.second_margin_min`, candidate `sim/s0/nav_system_second1.py` on round 17): a match refused for a weak peak or a small margin counts all the same if both methods point to the same place within 2 m and the margin is at least 0.03. The 2 m are the gate's own old default; the 0.03 was read off the table above, so dev and the German stretch are no proof of it. The 652 random flights and the wrong-ground control were not looked at for this.

**What could go wrong:** both methods see the same two pictures and may fall for the same wrong place (dunes, rows, repeating fields). C1 and R1 look for that.

| # | Mark | Limit |
|---|---|---|
| G1 | German development stretch as in `why_lost.md` (real attitude sensor, lengths scaled): trusted time | at least 35 % (now 28.0 %), 0 hazardous, 0 misleading, no added match wrong |
| C1 | Control, wrong ground: the 718 pictures searched for 1 minute and 2 minutes of flight away from where they were taken (more than 1 km outside the window) | the new path adds at most 3 acceptances in 1,436 |
| D1 | Dev without attack, against round 17 | 0 / 0, availability at least 0.5 points higher |
| D2 | Dev, the exam's seven attacks, and the six bursts of `stuck_shapes.py`: hazardous in sum | neither more than round 17 |
| R1 | 652 random flights: matches the new path adds that are more than 10 m off | at most 1 % of the added ones |
| R2 | 652 random flights without attack | 0 hazardous, 0 misleading, availability higher than round 17 |
| R3 | 652 random flights, seven attacks, hazardous in sum | not more than round 17 |

All met: one run of the locked exam. One missed: not adopted as it is. The random flights were used for other questions before (strips, start), never for this one.

**Added 18:17 UTC**, after G1, C1, D1 and D2 were known and before R1 to R3 and C2 were: a control on our own ground, because the German country looks different everywhere and dunes or crop rows do not.

| # | Mark | Limit |
|---|---|---|
| C2 | Control, wrong ground at the 12 dev sites: every 6th stored picture searched at a random place of the same map, at least 250 m from its own | the second opinion adds not more acceptances than the gates in use make there themselves |
