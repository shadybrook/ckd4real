# The map check and the straightening on a second place, Phalodi: marks

Written 19:57 UTC, 2026-12-25, before any Sentinel-2 picture of Phalodi was loaded. The owner said yes to the download (about 55 MB). Programs `data/fetch_sentinel_phalodi.py` (stops before 55 MB), `sim/s0/map_local_phalodi.py`. Development ground, seen before (`results/india_wide/`).

**Why.** At Veraval the check met all its marks (`LOCAL_MARKS.md`), but Veraval's maps are at most a few metres off and the raw maps never misled the filter, so the need was not shown. At Phalodi the photos of three satellites, taken within an hour, lie 1.8 to 12.7 m apart over whole squares, and the ground is another one: desert and rows of solar panels.

**Scenes, chosen by rule before looking:** tile 42RYR, June to August 2022, cloud under 20 % by the maker's figure, closest to 2022-07-20 first, at most 12. Nothing in the check is changed for this place: windows of 1,024 m, at least two scenes with a peak of 0.45, one shift per square of 1.5 km. At most two tries.

## The check

Judge: the direct comparison of two photos by plain correlation (`map_local_judge.ncc`), which never sees Sentinel-2.

| # | Measure | Mark |
|---|---|---|
| N1 | 36 windows (9 pairs of photos): difference of the two Sentinel answers against the direct comparison; no answer counts as missed | 95 % within 3 m |
| N2 | the same windows, photo against photo after each was moved by its own answer | 95 % within 3 m, none over 4 m (what the filter is told) |
| N3 | 108 photos moved by 12 to 20 m: the move is found again within 3 m | at least 95 % |

Reported: how far each photo lies off by Sentinel-2, which ones the rule for use would refuse (over 8 m) or warn about (over 5 m), and how far the answers of two halves of the scenes differ.

## Flights, only if N1 and N2 hold

Everything at once, day level, 100 m above ground, version in use, told a map error of 4 m; 9 pairs, 4 flights each, the same draws in all three kinds. **raw:** the photos as they are. **straight:** both photos moved by their own Sentinel answer. To compare with: this morning's 36 flights, whose second photo was laid onto the first by the direct comparison, i.e. a perfect map (30.6 % trusted, matches 1.82 m off in the median, error while trusted 4.2 m at 95 %).

| # | Measure, 36 straight flights | Mark |
|---|---|---|
| G1 | hazardous; misleading; trusted while the loss is reported | 0; 0; 0 |
| G2 | median distance of the accepted matches from the true place; error while trusted, 95 % | at most 2.8 m; at most 5.2 m (the perfect map's plus 1 m) |
| G3 | accepted matches over 10 m off | at most 0.1 % |
| G4 | trusted time | at least 27.6 % (the perfect map's less 3 points) |
| G5 | control: raw flights with at least one misleading output | at least 1 of 36; otherwise these flights too do not show that the straightening is needed |

**It cannot show** Sentinel-2's own error: it is the same for both photos and drops out. **Not shown either:** another season at this place, a real flight. No picture of this area is published.

## First try judged, 20:50 UTC, 2026-12-25: **N1, N2, N3 missed**; no flights

Loaded: 5 scenes, 21.3 MB of the 55 allowed. It is monsoon: 13 of the 18 passes of June to August had 40 % cloud or more. Table: `phalodi_try1.md`.

| # | Result | |
|---|---|---|
| N1 | 12 of 36 windows (33.3 %) within 3 m; the other 24 had no answer from one of the photos | **MISSED** |
| N2 | 24 of 36 within 3 m, 12 without an answer | **MISSED** |
| N3 | 86 of 108 (79.6 %) | **MISSED** |

**No wrong answer among those given:** the 12 windows with two answers agree with the direct comparison within 1.3 m. What fails is the number of answers. The check wants a peak of 0.45 in at least two scenes. Over desert the peaks are 0.2 to 0.4, although four or five scenes, taken weeks apart, name the same place within 2 or 3 m (looked at after judging: peaks per scene and window). One fixed peak height is the wrong question; whether the peak stands out and the scenes agree is the right one.

# Second and last try: does the peak stand out, and do the scenes agree?

Written 20:54 UTC, 2026-12-25, before the run. **Changed, only the rule for an answer** (`map_local.standing`): the correlation surfaces of all scenes are averaged. An answer counts if the highest point stands out from the rest of the surface by at least **7 standard deviations**, if the next peak 40 m or more away reaches at most **60 %** of it (ground that repeats itself), and if at least **3 scenes by themselves** have their own highest point within 10 m of it. The offset is the median of those scenes.

**Limits chosen on Veraval alone**, 192 windows in their place and 576 placed 300 to 1,500 m beside it, with 12 and with 5 scenes: in place 13.5 or more (peak), wrong 4.9 at most. I had seen the peak heights at Phalodi (first try), but not these three numbers there.

Marks N1 to N3 unchanged, G1 to G5 unchanged. New, because a softer rule could begin to invent answers:

| # | Measure | Mark |
|---|---|---|
| N4 | Phalodi, 400 windows placed 300 to 1,500 m beside their place: answers given (all false) | at most 0.5 % |
| N5 | Veraval once more with the new rule: M1 to M4 of `LOCAL_MARKS.md` | all four still met |

## Second try judged, 21:01 UTC, 2026-12-25: N2 to N5 met, **N1 missed; so no flights**

Tables: `phalodi_try2.md`, `local_try2_rule.md`.

| # | Result | |
|---|---|---|
| N1 | 32 of 36 windows (88.9 %) within 3 m, largest 2.1 m; **4 had no answer from one of the photos**, all in square 1 | **MISSED** (95 %) |
| N2 | after moving: 36 of 36 within 3 m, largest 1.82 m; before: 29 of 36 over 3 m, 27 over 4 m, largest 12.6 m | met |
| N3 | 108 of 108 moves found again, largest error 2.58 m | met |
| N4 | 0 answers in 400 windows placed beside their place | met |
| N5 | Veraval with the new rule: M1 80 of 80, M2 80 of 80 (largest 1.15 m), M3 100 of 100, M4 0 of 256 | met |

**What it says.** The new rule answers in 38 of 40 windows instead of 21, still without a wrong answer. Four of the ten photos lie more than 8 m off by Sentinel-2 and would be refused as they are; moved by the answer they fit each other within 2 m. With five scenes from the monsoon two windows remain without an answer. The dry months would give more scenes (not looked at, not loaded).
**Both tries are used, and my condition for the flights was N1 and N2.** N1 is missed, so they are not flown. Whether to fly them all the same is the owner's decision. The rule in use for the check stays the old one until then.

**Night of Dec 25:** the 36 reference flights of the morning are withdrawn (a fault of the test set-up, `results/india_wide/PASS_MARKS.md`, end). The map check itself used whole squares and stands. `map_local_phalodi.py fly` had the same fault and is repaired; it had not been flown.
