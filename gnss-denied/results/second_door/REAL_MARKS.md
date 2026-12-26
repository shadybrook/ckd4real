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

## Result, 2026-12-26, run 07:14 to 07:16 UTC, written 07:33 UTC: R1 to R5 met, **R0 missed: the mark itself was wrong**

| Flight | Second way | Pictures | First way takes | Second way alone takes | Of these over 10 m / at a wrong place | Trusted | Hazardous / misleading | Largest error while trusted |
|---|---|---|---|---|---|---|---|---|
| Germany | shut | 718 | 213 | 0 | - | 6.3 % | 0 / 0 | 6.9 m |
| Germany | open | 718 | 302 | 45 | 1 (12.7 m) / 0 | **26.6 %** | 0 / 0 | 9.9 m |
| Ohio | shut | 760 | 184 | 0 | - | 4.2 % | 0 / 0 | 3.8 m |
| Ohio | open | 760 | 182 | 374 | 0 / 0 (largest 3.1 m) | **60.8 %** | 0 / 0 | 4.4 m |

- **R0:** I had taken 28.0 and 29.3 % from two other set-ups. 28.0 % was with the search window kept near the truth; 29.3 % was with the second way open where Ohio's older photos held still. So neither is "shut". That the set-up is right was then checked another way: the German run b of 24 December and all 760 Ohio outputs with the older photos (29.3 %) come back to the last bit.
- **R3:** 1,436 windows at least 1 km away: taken by the first way 0, by the second 0.
- **R4, R5:** 4.2 times the trusted time in Germany, 56.6 points more in Ohio. In Ohio also more than by the older-photo rule (29.3 %).
- **Read with care:** the German figure is one flight, in which each match helps to find the next; another start could give quite another share. In Ohio it is 76 pictures of one small site ten times over. No rate of wrong matches follows from this.
- **Found on the way:** `repeats.py` took every map to be square, so on the German map, wider than tall, the second way stayed shut in the east (119 of 718 pictures). Safe, but not meant. Repaired; flown again after that, seen results and all: the same to the last digit, wrong places again 0 of 1,436. All Indian maps are square: nothing changes there.
- **Taken over:** the replay of real flights now follows the same rule as the version in use (`replay_flight.py`; `--shut` gives the old runs back).
