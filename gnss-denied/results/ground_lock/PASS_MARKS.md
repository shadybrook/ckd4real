# Ground lock in the hover: pass marks

Written 2026-12-23, 11:40 UTC, before any code or result.

**What.** In a hover every camera image is matched against our own stored image from the start of the hover. While that match is trusted, its displacement replaces the VIO increments the filter gets. No map is involved, so a wrong map match cannot influence it. It refuses itself when the images do not match clearly; then VIO is used as before.

| # | Mark | Limit |
|---|---|---|
| 1 | Offline, 5 min hovers on every dev site that is on disk, true attitude: error of the measured displacement | 99.9 % of accepted frames under 1 m, none over 2 m |
| 2 | The same with the simulated attitude errors (0.5 deg roll and pitch, 2 deg heading, wandering) | at least 95 % of accepted frames under 2 m, none over 5 m |
| 3 | Blank or unrelated images, and ground without texture | no accepted frame over 5 m wrong |
| 4 | Closed loop, S1 flights with a VIO error of 0.2 m/s, confirming loop on, champion with and without the lock | 0 hazardous, 0 misleading, never over 15 m from the commanded point; hover healthy at least as often as without the lock, and over 90 % on average on sites with matches |
| 5 | Closed loop, creeps in the hover (`creep`, hold flights) | 0 hazardous; alarm not later than without the lock by more than 5 s |
| 6 | Closed loop, S1 flights at the 0.05 m/s of the spec | not worse than without the lock |
| 7 | Lock switched off | flights and filter bit-identical to today |

**Known limit, stated beforehand:** our simulated ground never moves. Shadows, crops in wind, water and traffic do. So a pass here shows that the method is right, not that it works outdoors; that needs real hover video.

The exam flights have no hover and no images, so the exam cannot judge this. If it passes, switching it on in the PX4 chain is reported to the owner like the confirming loop. Every variant tried is reported.
