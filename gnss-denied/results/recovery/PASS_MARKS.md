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
