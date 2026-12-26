# Moving a map to where its dates agree: marks

Written 2026-12-26, 13:00 UTC, before the full replay (five of 195 sites were seen while testing the program). First try of at most two.

**The gap.** The map check measures how far a map photo lies from other dates of the same ground, but only widens the bound; it leaves the map where it is. At Phayeng (used up, not used here) the bound became 10.7 m and a position was trusted 10.7 % of the time.

**The rule** (`sim/s0/map_agree.py`). The map is moved to the mean of all dates that count, itself one of them. Its new bound: the largest distance of a date from the mean of the **others**, brought to the scale of a mean of n dates, times 1.5 plus 1 m, at least 4 m. The factor, the 1 m and the 4 m are those of the rule in use; nothing was fitted. Only map dates are used, never a picture of the flight. With fewer than two dates nothing changes.

**Seen before these marks: surveyed ground.** 49 US places with lidar, 184 maps with 3 or 4 dates: map error median / 90 % / largest 1.1 / 3.1 / 8.1 m as it is, 0.7 / 2.1 / 4.3 m moved; error over the bound 0 and 0 times. Two dates only, 516 cases: 6 and 6 times over; three dates, 480 cases: 2 and 0.
At Veraval, with the third date as truth and two dates left: 2 of 48 over, with and without. There the truth itself is the photo that lies apart from the other two.

| # | Test | Limit |
|---|---|---|
| M1 | 780 stored random US flights, replayed (exact: a moved map moves every match by the same vector) | hazardous 0, misleading not more than now |
| M2 | The same, sites whose bound is 6 m or more now | trusted time at least 1.5 times now; over all sites not less than now |
| M3 | The same with the exam's seven attacks | hazardous outputs per 1,000 trusted ones at most 1.05 times now |
| M4 | The same with every map 5, 8 and 11 m further off, the archive years right | hazardous 0; misleading not more than the rule in use under the same fault |
| M5 | `test_lock.py` | passes; exam maps are not touched |

What it cannot do: an error that all dates share stays (13 of the 49 lidar maps are over 2 m off, at 6 of them another date has the same error). The truth in the replay is the newest photo, itself about 1 m off the ground. Many Indian places have one date only.
