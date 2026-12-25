# The second matcher over Indian ground: pass marks

Written 2026-12-25, 10:24 UTC, before any flight with it.

**Cause.** Over Indian fields only 42 % of the pictures give a match, and the position is trusted 30 % of the time (`results/india_real/PASS_MARKS.md`). The front end has two ways in: one matcher with a clear peak, or **both matchers pointing at the same place within 3 m** with 0.10 of margin together ("agree", `frontend.py`). The second way is open only on ground that two older photos show to have held still.
Our Indian maps have no such older photos, so the second way has been **shut in every Indian test so far**, iDEX included. That was never a decision, it follows from an empty list in the map's certificate.

**Seen before writing this** (development ground, `real_pairs.json`): 19 real pairs of dates, 5,491 patches: the first way takes 3,050 (56 %), the second 1,028 more (together 74 %). Of the 1,028, 0 are over 10 m off and 3 over 5 m. With the window at a wrong place: 1 of 3,847 taken.
And the practice places (non-commercial, not for iDEX): taken only by the second way with the photos at most 12 months apart 0 of 782 over 10 m off; 1 to 2 years apart 54 of 1,382, nearly all in places photographed from the side.

**The rule tested.** On a map that passed the map check against Sentinel-2 (`results/india_sets/sentinel.md`) and is **at most 12 months old**, the second way is open everywhere on the map. Everything else as before: `nav_system.py`, both matchers, their gates. No number is set anew except the 12 months, which come from the table above.
Program: `india_real.py fly --level day --second`; same 68 flights, same draws as on this morning's runs. All pairs of the Veraval blocks are 9 to 32 days apart.

| # | Mark | Limit |
|---|---|---|
| K1 | Day: hazardous; misleading; trusted while the loss is reported | 0; 0; 0 |
| K2 | Day: accepted matches over 10 m off, all / only the second way | at most 0.1 % each |
| K3 | Day: trusted time (15 m), now 30.0 % | at least 36.0 % |
| K4 | Hard: hazardous; misleading; accepted matches over 10 m off | 0; 0; at most 0.5 % |
| K5 | The seven attacks of the exam, laid over the recorded day flights with and without the second way (3 placements each): hazardous in sum | not more with it than without it |
| K6 | Window never holds the true place, the six one-date areas and the 13 wide areas (`away`, running since 10:17 UTC, no number seen): taken only by the second way | at most 0.2 % of the windows |
| K7 | **Prediction for the 65 locked places,** none of them fetched: photos at most 12 months apart, taken only by the second way, 10 m or more off | at most 0.2 % |

Told beside them: calm level; each block; flights never trusted; under 10 m; each kind of attack.
**At most two tries.** The exam cannot judge this: its maps have older photos and do not change. So if all marks are met it goes to the owner for a decision, as mark R3 says. The version frozen for iDEX (76eaa82) stays as it is.
**What this cannot show:** another season (all photos are from October to December), photos taken from another side, a camera's own picture.
