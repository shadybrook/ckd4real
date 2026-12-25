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
