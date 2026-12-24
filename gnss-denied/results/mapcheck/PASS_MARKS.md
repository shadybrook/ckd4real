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

## Result (2026-12-24, 12:34 UTC; `veraval_moved.md`, `us_sites.md`; one version, nothing tuned)

| # | Result | |
|---|---|---|
| M1 | 1,536 replays with a moved map: 0 hazardous, 0 misleading. With the fixed 4 m bound the same replays give 31,150 hazardous and 77,089 misleading outputs | **met** |
| M2 | VER-1, 2, 4 keep 100 % (33.1 of 33.2 %). VER-3 keeps 24 % (14.9 of 62.2 %); all four 70 % (28.5 of 40.5 %) | **met** as split beforehand |
| M3 | 0 available without a check; no other photo: refused | **met** |
| M4 | 1,536 of 1,536 moves of 20 to 120 m refused | **met** |
| M5 | `test_lock.py`, `px4/test_online.py`, `test_estimator.py` pass | **met** |
| M6 | r082, r102, r184: 0 / 0. r169: 2 hazardous, 27 misleading | **missed** at r169 |

**r169.** Offsets in the east direction, photo against photo (the 2020 photo as zero): map -4.1 m, 2018 photo -3.1 m, 2020 photo 0, the simulator's ground photo +7.7 m. The odd one out is the photo that plays the real ground, so most likely
the simulator's truth is off there and not the map (woods; nobody has surveyed it). A check of maps against maps can neither see that nor needs to in a real flight, where the ground is where it is. The mark stays missed.

**Adopted:** `nav_system.navigate` uses no match without a passed map check. **Price:** where another date is itself shifted, a good map loses time too: the check cannot tell which photo is wrong. **Limits:** the moves are the same over the whole
window; a map bent inside, or two dates with the same shift, stay unseen. `nav_system.py` is on the list of the Indian freeze, so the final sites cannot be flown with this version (they are used up anyway; the frozen code is commit 76eaa82).
**For Phayeng:** the check needs a second photo of the same ground from another date. Without one the system refuses the map and gives no position.
