# Finding the way back when lost: pass marks

Written 2026-12-24, 12:48 UTC, before any code or run. Order: the owner's plan of 2026-12-24, change 3.

**The gap.** The matcher looks within 60 m of where the filter believes it is (times k at other heights). Once the filter is further off than that, no right match is possible any more, and nothing brings it back. On the recorded German flight the filter used 0 of 29 to 415 accepted matches in five runs;
from about 200 m of drift the true place was outside the window (`sim/s0/ext/MARKS.md`).

**R1, the wide strip** (`sim/s0/recover.py`). Only while the filter's own three sigma are larger than the matcher's window: every second picture is compared with the map over three sigma (at most 300 m, times k), and the evidence of 400 m of ground is added up for every candidate position (`seq_match.py` as it is). All candidates stay
alive until one beats every other place, in both halves of the strip, by the margin fixed on 2026-12-23 (score 1.0). Nothing is tuned for the wider search. A winner enters as strip S1 does (`results/strips/PASS_MARKS.md`): it needs a second strip on separate ground, it moves the position, and it never makes it trusted. Trust still takes single matches.

**R2, only if R1 is right but too slow:** ground flown while the true place may have been outside the window (two sigma over the window) no longer counts as "ground where nothing matches". One more try, no third.

**Tests, development data only**
- *German pictures* (the stretch already used, 718 pictures at about 430 m): runs a, b, c as before and f = real odometry with the flight's own attitude. With S1's attitude error (a, c) no output can be trusted at that height whatever the matches, so trust is only asked of b and f.
- *Losses in simulation:* the 12 dev sites, loops 0 and 3, three laps each. The filter starts 100 to 300 m off in a random direction and says so (sigma 125 m). The stored pictures are matched again at every place the filter looks, with the filter's own window. Good ground: a right single match within 40 m of track.
- *Off the map:* the same flights against the map of another dev site. Every strip accepted there is wrong.
- *Attacks:* the same loss flights with the exam's seven attacks, with and without R1.

| # | Mark | Limit |
|---|---|---|
| W1 | German b and f | some trusted time; 0 hazardous, 0 misleading in all four runs |
| W2 | Accepted wide strips more than 10 m x k off, German runs and losses together | 0 |
| W3 | Losses at sites with at least 1.5 km of good ground in the flight | trusted again within 1.5 km of good ground in at least 9 of 10 |
| W4 | Losses, all | 0 hazardous, 0 misleading |
| W5 | Off the map | 0 trusted outputs; strips accepted: reported, at most 1 % of those decided |
| W6 | Attacks | hazardous outputs not above those without R1, per kind |
| W7 | The exam | with R1 off bit-identical, `test_lock.py` and `px4/test_online.py` pass |

**Known limits of the test.** The maps are 1 km wide: a wide window reaches over the edge, and places outside cannot compete. The off-the-map test is there because of that. Three laps over one site repeat its ground. The German flight has one map and no second photo, so its map check cannot be done (development only, bound 4 m assumed) and moved ground is not filtered out.

## R1 on the German pictures, and the second try (12:59 UTC, written before its run)

**R1 finds the way back there, but nothing is trusted. W1 is missed.** Runs b, c and f with the wide search (a still running): 73 strips accepted (13, 49, 11), none more than 11 m off (limit 34 m). Error at the end 469 -> 75 m in b. Hazardous 0, misleading 0, trusted 0. Single matches used: 2, 1 and 67.

**Two causes, both measured:**
1. *The mark asked for something impossible.* I gave runs b and f the good attitude of the flight's own sensor but left the filter assuming S1's 0.5 deg. With that assumption a PERFECT match on every picture still gives a protection level of 19.0 m at best, 24.9 m median: under 15 m never (`ext/height_ceiling.md` had said so). My mistake in the mark.
2. *Two right matches do not agree.* The filter wants a second match on separate ground, 80 m x k = 271 m away at this height, but still wants both to agree within the 6 m that belong to 80 m. Odometry drift grows with the distance: of right matches 300 to 600 m apart 74 % disagree by more than 6 m with the real odometry (2 % by more than 6 m x k).
   So 192 of 340 accepted, right matches in run f were called suspects. The README had named this ("does not scale with height"); now it is shown to be what blocks the filter.

**R2 as planned above ("barren ground") is dropped without a run: it treats a cause that is not the one found. The second and last try is instead:**
- *Every length in the filter that describes the matcher or the ground between two matches is in matcher metres* (times k, as patch, window and the 80 m steps already are): agreement 6 m, fix noise 1 m and its cap 5 m, start after a take-over 5 m, floor of the anchors 1.5 m. Lengths of the world stay: alert limit 15 m, map bound, odometry. At 100 m k = 1: bit-identical.
- *The filter is told the attitude sensor it really has:* the data state 0.08 deg roll and pitch, 0.15 deg heading (1 sigma). Declared: 1.5 times that, the ratio of our own spec (0.2 built, 0.3 declared, README). Only in runs b and f.

Marks: W1 and W2 as above, for b and f with R1 + R2. New, **W8: the same pictures with the German map turned by 180 deg, where every match is wrong** (runs b and f): 0 trusted outputs; strips accepted at most 1 % of those decided.
What this can show and what not: a flight at 430 m with a survey-grade attitude sensor. A drone with our own spec (0.3 deg declared) stays above 15 m at this height.

**W6, added before its run.** Without R1 these flights never claim a position, so they cannot be hazardous, and any attack that works on an ordinary flight will count against R1. The mark stays as written. Beside it the same flights are reported that were never lost (start as in the exam).

**Run a, finished later (13:14 UTC):** 75 strips accepted, 3 to 28 m off (limit 34 m): worse than b, c and f, S1's 0.5 deg of tilt alone moves a match by 3.8 m per axis at this height. None of them moved the filter, no second strip agreed with a first within 6 m (simulated odometry drifts most in this run): error at the end 562 m, as before. So R1 alone does **not** bring run a back.
Run f without the wide search: error at the end 330 m, 66 matches used, never trusted; with it 66 m.

## The second try on the German pictures (13:34 UTC): trusted for the first time, but W8 is missed

| Run, R1 + R2 | Trusted | Hazardous / misleading | Median error while trusted | Error at the end |
|---|---|---|---|---|
| f, real odometry | 62 of 718 frames (8.6 %) | 0 / 0 | 3.1 m | 61 m |
| b, simulated odometry | 49 (6.8 %) | 0 / 0 | 5.3 m | 21 m |
| f, **map turned, every match wrong** | 0 | 0 / **94** | - | 1,419 m |
| b, **map turned** | 0 | 0 / **76** | - | 1,131 m |

- **W1 met** (b and f). **W2 met** so far: no wrong strip in runs with the right map (largest 28 m, run a, limit 34 m).
- **W8 missed, in both runs.** On the turned map 3 strips (f) and 14 strips (b) were accepted 1,100 to 1,290 m off (f: of about 92 tries, 3 %; limit 1 %), and the filter was moved there. Nothing was trusted, but 94 and 76 outputs had an error above their level.
- **Two faults of the design, both mine.** (1) "A second strip on separate ground" was not separate: a strip is 1,353 m long here, the second one only has to start 271 m further on, so four fifths of the ground is the same. The three wrong strips followed each other at 149 m. (2) The score a strip needs was fixed for a search of 125 m. The wrong ones came at a radius of 1,015 m, the right ones at 244 to 380 m: more places, more chance winners, same threshold.
- **So R1 + R2 is not adopted.** Both tries for this cause are used. For the loop: a second strip only after a full strip length of new ground, and a threshold that grows with the area searched.
- Fault (1) is also in strips S1 (400 m strips, second after 80 m). S1 takes the exam as committed; its strips search 60 m, not 300, and never make the filter trusted.
- Next cause in run f: from km 11.2 on, 167 right matches in a row were refused as "suspect", because a rival story needs three times the ground of the old one.

## Loss flights, final (13:49 UTC, `lost_r1.json`, 24 flights with R1 and the same 24 without)

| # | Result | Mark |
|---|---|---|
| W2 | 43 strips accepted, largest error 9.0 m (`chandler`), none over 10 m; German runs with the right map: largest 28 m (limit 34 m) | met |
| W3 | trusted again within 1.5 km of good ground: **8 of 12** (without R1: 0 of 12). The eight need 639 to 687 m of good ground (634 to 753 m flown), at most 1.7 m off when trusted. Failed: `central_valley` (loop 0 ended 185 m off, loop 3 at 22 m), `idaho_conifer` (no strip was ever decided: the ground check for strips passes only 1.9 % of its places, although single matches are right there) | **missed** (9 of 10) |
| W4 | 0 hazardous, 0 misleading in all 48 flights | met |
| W5, W6 | not flown: R1 is not adopted (W8), the repaired version has to fly them | - |

Good to know: 6 more flights at poor sites came back to within 14 to 22 m without being trusted (`badlands`, `chandler` twice, `ozarks` twice, `central_valley`).

Correction, same day: the first version of this table said "637 to 753 m" and "12 % of the ground held still" for `idaho_conifer`. The 12 % had no source. Both are now computed from `lost_r1.json` and the ground maps; no mark changes.
