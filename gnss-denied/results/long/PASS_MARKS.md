# Long flights and more places: pass marks

Written 2026-12-24, before any flight, sweep or script of this round. Branch `swarm/wave3-long`.
**Goal:** bound the hazard rate over places, and find what builds up in flights of 30 to 120 minutes.
**System:** round 12 with the ground lock on, unchanged. Nothing is tuned here.

## Words

- **Healthy / available:** protection level under 15 m.
- **Hazardous:** true error over 15 m while healthy. **Misleading:** true error over the protection level.
- **False alarm:** one `anchor_alarm` (no attack is injected anywhere in this round). Rate = alarms / flight hours.
- **Loss:** the output has been healthy and is then unhealthy for at least 10 s without a break. The acquisition at take-off is not a loss.
- **Good ground:** ground where a match exists (sweep: the drawn clumps; pictures: a place where the front end of that block gives a match from the true pose, as measured in the same flight: frames with an accepted match).
- **Trusted again within 1.5 km of good ground:** from the start of a loss, the distance flown over good ground until healthy again is at most 1.5 km. A flight that ends
  still unhealthy with less than 1.5 km of good ground flown does not count either way (those are listed); with more, the loss is failed. Good ground counts even where the filter is too far off to see it.

## Marks

| # | Mark | Limit |
|---|---|---|
| L1 | Hazardous outputs | 0 |
| L2 | Misleading outputs | 0, or each one explained from its log |
| L3 | False alarms at 10 m/s | at most 1 per flight hour |
| L4 | Losses trusted again within 1.5 km of good ground | at least 9 of 10 |
| L5 | Available, last quarter of a flight against its second quarter (mean over flights of a group) | at most 5 points less |

A mark is met or missed per part; a part that is not finished says so. L3 to L5 are judged on parts 3 and 4 (the closed-loop flights last minutes; their alarms and availability are reported, not judged).

## Part 2: closed loop, 139 more places (L1, L2)

`px4/swarm_loop.py --lock` on the wave sites not yet flown with the lock: same seeds, wind and start as `random_sites`. 24 are already in `random_sites_lock` (chosen for their false alarms,
`results/anchors`); they are not flown again and count with the rest. 163 sites in all. A flight with a frame gap over 2.5 s or a simulator error is invalid, is listed, and may be flown again.
Judged per **site** with the numbers of `px4/lock_sites_report.py`. Reported: sites with a hazardous output, and the exact one-sided 95 % upper limit of that share (Clopper-Pearson), with and without `r169`
(its ground photo is itself off, `results/mapcheck`; it counts against L1 all the same). Every hazardous or misleading site gets a cause from its log. These sites are development sites of kinds the
filter was built on; the limit is a statement about places like them in this simulator, not about the world.

## Part 3: no pictures (L1 to L5)

`sim/s0/long_flight.py sweep`. `ext/height_ceiling.py`'s model (a perfect match plus attitude and height error plus 0.35 m noise, 100 m, a frame every 0.5 s, S1's odometry), survey legs to and fro,
300 m apart, 8 legs and back again. A match exists only over good ground **and** while the filter's predicted position is under 60 m from the truth (the matcher sees no further). No wrong matches.

- Speeds 5, 10, 15, 20 m/s; legs 0.5, 1, 3, 10 km; good ground 20, 40, 60, 80, 100 % in clumps of about 300 m and 1.5 km; 3 seeds.
- Each flight is 120 minutes; 30, 60 and 90 minutes are its first part (the filter is causal).
- Two arms, judged separately: **no hover** (VIO velocity error 0.05 m/s, the ground lock never engages) and **hover first** (error 0: what the lock leaves after it has learned it; an idealisation).

## Part 4: with pictures, Veraval (L1 to L5)

24 rendered flights at 100 m inside the four Veraval blocks: 4 blocks x 3 pairs of dates (map, camera) x 5 and 10 m/s, half of them 30 and half 60 minutes (60 where block + pair + speed index is even).
A 90 s hover first, so the ground lock can do what it does in a mission; VIO velocity error 0.05 m/s. Search around the filter's own prediction. The map is used only with the result of the map check
(`india_mapcheck.check`, against the site's other date, never the camera's). No stable-ground archive exists there, so the second matcher may not rescue a weak match. Porbandar, Visakhapatnam and sealed sites are not opened.
The path is not steered by PX4: it follows the plan, whatever the filter says.

## Where to resume

Stopped 2026-12-24, 16:35 UTC: the five-hour usage figure was 73 %, over the 70 % limit for starting anything new. The window resets at 17:40 UTC.

- Part 2: 29 of the 139 new sites have a valid flight, 110 are left (about 7 two-hour batches). Run `swarm_loop.py --shard 0 --of 1 --workers 3 --lock --minutes 95` from `px4/` again; finished sites are skipped.
- So far in those 29: 0 hazardous. Misleading only at r169 (211 frames, error up to 16.1 m, at most 13.7 m while healthy), the known site whose ground photo is itself off (`results/mapcheck/PASS_MARKS.md`).
- Invalid flights: 9, all in batch 1, listed in `invalid.md`. Batch 2 had none.
- Parts 3 and 4: script committed (`sim/s0/long_flight.py`), never run.
- `sim/s0/test_lock.py` before flying: scorer, sites list and promotion rule match the lock; its last step needs exam imagery that is not in the container.
