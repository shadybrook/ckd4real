# The second way on real drone photos: pass marks

Written 2026-12-26, 07:14 UTC, before the second way was tried on any of these photos. Real images; odometry simulated. Program: `sim/s0/ext/second_real.py`, run once.

**Question.** Since today the second way is open on maps without older photos where the map does not look like itself within 200 m. All its tests so far used satellite photos. Does it hold with a real drone camera?

**Data, both already on this machine.** Germany: 718 photos of one 16.5 km flight, scale 3.38 (a patch is 271 m), map with a measured bound of 4 m. Ohio: 76 photos of two flights at about 100 m, 460 x 385 m, ten draws of start, odometry and attitude each (the draws of `results/ohio/`).
**Not unseen.** Both flights were used before to judge other changes, and Germany to look for causes. The second way and its limits (3 m, 0.10, 200 m, 0.20) were not set on them and are not changed here. Lengths go with the scale, as for the matchers themselves.
**On both maps the way is taken by the rule for maps without older photos,** although Ohio has older ones: the question is the rule.

| # | Measure | Mark |
|---|---|---|
| R0 | Set-up: with the way shut, trusted time as known before | Germany 28.0 %, Ohio 29.3 % |
| R1 | With the way open, both flights | 0 hazardous, 0 misleading |
| R2 | Matches only the second way takes, at a wrong place (over 10 m off; Germany over 34 m, which is 10 m times its scale) | none |
| R3 | German photos searched at least 1 km from where they were taken, two shifts, about 1,400 windows: taken by the second way | at most 1 |
| R4 | Trusted time on the German flight | at least 1.2 times that with the way shut |
| R5 | Trusted time in Ohio | not more than 3 points less |

**Reported, no mark:** matches over 10 m off in Germany; largest errors; taken by the first way in R3.
**What it can show at most:** two places, two cameras, a few dozen independent patches of ground. No rate under a few per cent.
**If R1, R2 or R3 is missed** the owner is told at once, with the advice to shut it again for real flights. If only R4 is missed, it is safe there but of little use. Nothing is tuned on these photos.
