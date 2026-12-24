# The map check as a required step: pass marks

Written 2026-12-24, 12:27 UTC, before any code or run. Order: the owner's plan of 2026-12-24 ("GNSS-denied navigation: swarm and improvement plan"), change 1.

**Why.** In the Indian test a photo 11 m out of place gave 158 hazardous and 885 misleading outputs, because every map got the same bound of 4 m. The US procedure (`data/certify_maps.py`: compare the map with other dates, bound = 1.5 x offset + 1 m, at least 4 m) flags that photo.

**What changes.**
1. `nav_system.navigate` without a map check is refused: no match is used, as today with a map that failed the check. Until now a missing check meant the default bound.
2. Indian maps get their own bound from the check: the map against the site's other dates, never the date the camera flies. Procedure and constants of the US certificate, nothing tuned.

**Test.** Veraval, 100 m, the 48 stored flights. Its map is moved on purpose by 5, 8, 11 and 15 m in 8 directions. The check runs on the really moved photo; the flights are replayed with every match moved by the same vector (the search window around the prior is not recomputed, a small approximation). Veraval has three dates, so without the camera's one other photo is left to check against; for Oct 23 -> Nov 1 that photo is newer than the flight.

| # | Mark | Limit |
|---|---|---|
| M1 | Moved maps with the check, 32 moves x 48 flights | 0 hazardous, 0 misleading |
| M2 | Maps as they are, with the check | at least 90 % of the availability with the fixed 4 m, on the blocks whose photos agree within 4 m (VER-1, VER-2, VER-4). VER-3 and all four together are reported beside it |
| M3 | No other photo, or no check at all | 0 % available |
| M4 | Moves of 20, 30, 60 and 120 m, check only | refused, or a bound of at least 15 m, every time |
| M5 | The exam | bit-identical; `test_lock.py` and `px4/test_online.py` pass |
| M6 | r082, r102, r169, r184, closed-loop flights replayed (plan) | 0 hazardous, 0 misleading |

**Known beforehand.** VER-3's Oct 23 photo is itself 4.8 m off (`results/india/veraval_map_check.md`), so its bound becomes about 8 m and it will lose much of its time with a position; "a good map keeps 90 %" can only mean the other three blocks. I set that split knowing this. M6 will probably fail at r169: the US sites have had the required check with a bound per map since round 2, and r169 passes it with 7.2 m although its matches agree 14.6 m off. Moves that bring the map in line with a photo that is itself off cannot be seen by a comparison of two photos.
For contrast, not a mark: the same moved maps with the fixed 4 m bound.
