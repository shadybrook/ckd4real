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

## Result, 2026-12-26, 13:11 UTC: M1, M2 and M4 met, **M3 missed**. Not taken into use.

| # | Result | |
|---|---|---|
| M1 | hazardous 0, misleading 0 (now: 0 / 0), 780 flights over 195 sites, 157 with a map check that counts | met |
| M2 | 23 sites with a bound of 6 m or more: trusted 2.9 % -> 8.7 % (3.0 times); all sites 31.7 % -> 32.6 % | met |
| M3 | hazardous per 1,000 trusted outputs under attack: 53.2 -> 56.8, 1.07 times (limit 1.05) | **missed** |
| M4 | every map 5 m further off: 0 / 0, trusted 7.4 % -> 24.1 %; 8 m: 0 / 0, 0.0 % -> 6.4 %; 11 m: 0 / 0, 0.0 % -> 0.1 % | met |
| M5 | `test_lock.py`: passed 12:22 UTC, nothing of the exam was touched since | met |

**Why M3 is missed.** On the 23 sites with a wide bound the rate falls (367 -> 245 per 1,000), on the others it hardly moves (48.4 -> 48.7). But the 23 sites are the ones where attacks do most harm, and they now count for more of the trusted time. A wide map bound also hides attacks by accident: whoever trusts nothing is not fooled.
I set the mark for all sites together, so it is missed as written. Three quarters of these outputs come from slow creeps, which is a cause of its own (task of today). The owner can decide to use the rule anyway; otherwise it is judged again once something is done against creeps.
