# Velocity state for VIO errors: result (2026-12-23)

**Failed. Not a candidate.** 15 variants, none meets `PASS_MARKS.md`. The code is kept as `velocity_state.patch` (applies to commit 81dd29c); the champion is unchanged.
Data: 60 exam dev flights and 160 of the 655 random development flights on certified maps. Every natural flight in every table: 0 hazardous, 0 misleading.

## 1. Two velocity states in the filter (5 variants)

| Setting | dev, available % at 0 / 0.05 / 0.1 / 0.2 m/s | random, same | exam dev available | exam dev injected hazards |
|---|---|---|---|---|
| champion | 35.3 / 35.3 / 33.8 / 17.9 | 42.1 / 41.8 / 40.3 / 22.0 | 29.48 % | 3,057 |
| state 0.05 m/s | 34.6 / 34.6 / 34.2 / 29.3 | 40.4 / 40.2 / 40.0 / 31.0 | 29.01 % | 3,389 |
| state 0.1 m/s | 32.9 / 32.9 / 32.5 / 31.1 | 37.9 / 37.7 / 37.5 / 36.4 | 27.82 % | 5,303 (4,668 without the anchors' own allowance) |
| state 0.2 m/s | 30.4 / 30.4 / 30.1 / 29.6 | 33.9 / 33.7 / 33.6 / 33.3 | 26.07 % | 6,228 (6,190) |

It holds availability with a VIO error, but costs 2 to 8 points without one, and it absorbs creeps: a steady creep and a steady velocity error are the same thing to it.

## 2. Champion and velocity filter side by side, handover at an alarm (10 variants)

Hazardous outputs over all attacks, without a VIO error | with 0.1 m/s. Available: natural flights at 0.2 m/s.

| Rule | dev available | dev attacks | random available | random attacks |
|---|---|---|---|---|
| champion alone | 17.9 | 3,057 / 3,217 | 22.0 | 4,562 / 5,660 |
| at once, no proof of a learned error | 27.3 | 4,107 / 4,329 | 32.8 | 9,494 / 9,625 |
| at once, error already learned 60 s earlier (4 settings) | 17.9 to 18.3 | 3,057 to 3,136 / 3,217 to 3,264 | 22.0 | 4,562 / 5,660 |
| later, once the learned error is steady, no wait | 32.0 | 4,868 / 4,455 | 37.7 | 12,181 / 11,035 |
| same, 30 s after the alarm | 26.8 | 3,582 / 3,600 | 31.4 | 8,220 / 7,797 |
| same, 60 s (2 settings) | 19.1 to 21.2 | 3,115 to 3,122 / 3,256 to 3,304 | 23.5 to 26.0 | 5,589 to 5,644 / 5,874 to 6,234 |
| same, 90 s | 18.8 | 3,057 / 3,217 | 23.0 | 4,576 / 5,726 |

Safe rules gain nothing, useful rules let creeps through. No timing separates the two causes, because map fixes alone cannot.

## 3. VIO scale errors (mark 8)

Extra scale error of 2, 4, 6 % on top of the logged 1 %, one sign per flight. Real systems drift 2 to 6 % of distance (`../../../research/frontier-2026-12-23.md`).

| Setting | dev, available % at 0 / 2 / 4 / 6 % | random, same |
|---|---|---|
| champion | 35.3 / 35.3 / 33.9 / 28.3 | 42.1 / 40.8 / 37.4 / 32.8 |
| state 0.1 m/s | 32.9 / 32.9 / 31.6 / 25.7 | 37.9 / 37.0 / 33.8 / 29.7 |
| champion, scale prior 6 % instead of 3 % | 35.0 / 34.6 / 33.6 / 28.0 | 41.7 / 40.5 / 37.1 / 33.2 |

The champion stays honest at 6 % and loses 7 to 9 points; its scale state already covers this kind of error. What remains is a velocity error that does not depend on speed, which matters most in a hover.

## Conclusion

The velocity error has to be measured by something a wrong map match cannot influence. Next: a ground lock in the hover, `../ground_lock/PASS_MARKS.md`. Mark 9 (creeps of 0.1 and 0.2 m/s) was not run, because marks 2, 4 and 5 had already failed.
