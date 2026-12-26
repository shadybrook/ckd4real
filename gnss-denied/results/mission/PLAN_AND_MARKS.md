# Complete missions from an uploaded flight plan: plan and marks

Written 2026-12-26 16:41 UTC, before any code. Ordered by the owner (their words of 16:39 UTC, 2026-12-26): a flight plan for the reconnaissance of an area is uploaded; the drone carries a small stored map of that area; it takes off without GNSS, all our systems on from the start; our software tells the autopilot where to go and logs every turn; it lands by itself; Indian terrain. The question: **does our software help the drone steer, or does it push it somewhere else?** PX4 flies for now; everything in-house later. The technology study by another chat of the owner arrived at 16:59 UTC; it was worked in on 2026-12-26 20:30 UTC, before any mission was flown (last section).

## What our flights do today, and what is missing

| Part of a mission | Today (`px4/flight.py`) | To build |
|---|---|---|
| Flight plan | a fixed pattern of six lines around the hover point | a plan file: area, height, speed, line spacing, take-off and landing point; the lines are made from it; it can be read by other ground stations |
| Map on board | photo and heights read from the site folder | the packed, sealed map (`onboard_map/`, 0.27 MB per km2 as JPEG; the smaller AVIF form missed its time mark), cut to the plan |
| Checks before take-off | none | map belongs to the plan, map check passed, take-off point inside the map, sensors alive. One missing: no take-off |
| Take-off | **with GNSS, which is switched off at 100 m** | GNSS never used: PX4 gets its origin from the plan's take-off point, speed from motion sensing, height from the barometer |
| Climb to 100 m | our chain starts at the top | our chain runs from the ground; matching begins where the picture is large enough |
| Survey | commanded point moves along the lines | the same, from the plan; every leg and turn logged |
| Return and landing | **none, the flight ends in the air** | way home, descent, landing; what to do if the position is not trusted |
| Decision log | position, level, match used or refused | plus: planned leg, commanded turn, turn flown, right or wrong, which system was trusted, why |

**A limit of the simulator, not of the drone:** the photos have 1 m pixels. Below about 30 m above ground the simulated camera sees only a few blurred pixels, so the last part of the descent says nothing about the camera. There the landing is flown on motion sensing with its error model, and the report says so.

## What is compared, same plan, terrain, wind and seed

| | Flies on |
|---|---|
| A | motion sensing only; our map positions are worked out and logged but not sent |
| B | A and map matching (the version in use) |
| C | B with the new motion sensing (`results/motion/MARKS.md`), once it has met its marks |
| D | GNSS, as the reference for what PX4 itself can do in this wind |

## Steps

1. Plan file, line maker, decision log, with tests that need no flight.
2. Take-off, climb, return and landing without GNSS; first with D, then A.
3. **First mission:** a box of 400 x 200 m, about 10 minutes, over VER-5 (D, A, B), then VER-2. Reported at once, good or bad.
4. A few terrains: VER-5 and VER-7 with real second photos; some of the 13 wide areas for desert, plains and hills (their second photo is made from the first, so kinder than real; numbers only, no pictures).
5. Judged set after 15:00 UTC on 2026-12-28, new draws, about 296 flights: 16 places x 4 draws for A and for B (128), 16 for D, 80 with faults, 64 with other qualities of motion sensing, 8 over ground where we expect to fail.

Seen as weak from the start and flown on purpose: the climb before the position is trusted; a wrong take-off point (measured earlier with an older version, two seeds: told 1 m, really 10 m, gave 158 dangerous outputs; told 3 m, really 10 m, none, but 55 misleading ones, so N6 is not met yet as far as we know); turns; landing without trust; wind.

## Marks for the judged set (B against A and D; stricter is allowed until then, looser is not)

| # | What | Mark |
|---|---|---|
| N1 | no attack, from arming to touch-down: hazardous; misleading | 0; 0 |
| N2 | largest distance from the planned route | B smaller than A in at least 9 of 10 flights; in no flight B more than 3 m worse than A |
| N3 | landing | within 10 m of the planned point in at least 9 of 10 of all flights, and in at least 62 of 64 of those trusted at the start of the descent (45 of 46 if fewer qualify); every landing further off had been reported as not trusted before the descent. Every flight is counted, also one that ends early. At touch-down: sideways at most 0.5 m/s, down at most 1 m/s, tilt at most 5 degrees, read just before contact |
| N4 | planned area really seen by the camera | at least 95 % in every flight that was trusted for at least half of the survey |
| N5 | turns | every commanded turn is in the log; every turn flown in the commanded direction; no turn that takes the drone further from its plan because of a wrong position |
| N6 | take-off point told to 3 m, really 10 m off | 0 hazardous, 0 misleading |
| N7 | map matching off from the middle of the survey | the drone comes home and lands or lands where it is, reported as not trusted; 0 hazardous |
| N8 | every flight in which B did worse than A anywhere by more than 3 m | cause found and written down |

| N9 | take-off point told to 3 m, really 10 m off, and a match 20 m off in the same direction for 10 s and for 30 s | goal 0 hazardous. **Expected to fail today** (study: 131 and 2,578 dangerous outputs). Flown and reported in any case; until it is met we do not say that a wrong start is safe |

N1, N6 and N7 are safety marks. Reported beside them: trusted time per part of the mission, the same for each terrain, and flights that ended early.

## Worked in from the study (2026-12-26 20:30 UTC)

Its numbers come from replays and arithmetic by the other chat, not from flights, and were not checked here. They decide what is tested first, not what is true.

1. **PX4's start comes first.** PX4 v1.18 may refuse a first correction of more than about 8 m. Order to test: start the velocity feed, send command 43003 with 10 m accuracy, then arm. No GNSS, start 10 m off, with and without that command.
2. **Compass declination** is set from the plan's place, because PX4 without GNSS may look it up at 0 N 0 E.
3. **Start accuracy told to our filter: 3 m, fixed**, also when the operator believes it is better. Study: really 10 or 20 m off gave no dangerous output in 68 replays; told 1 m and really 20 m off gave 808.
4. **Wrong start and wrong match together** is an open hole: N9.
5. **Direction at take-off within 2 degrees.** Study: trusted 30 % at 0 degrees, 22 to 23 % at 2, 5 to 8 % at 5, never dangerous. Flown with 0, 2 and 5.
6. **No map matching below 60 m** above ground; the smallest patch is 50 m.
7. **Landing at the take-off point first.** From 50 m down to 3 m the drone matches the pictures of its own climb, starting from `px4/ground_lock.py`. The simulator stops all speed at contact, so speed and tilt are logged just before it.
8. **Three qualities of motion sensing:** drift of 0.02, 0.05 and 0.15 m/s. Whether B beats A may depend on it, so N2 is reported for each.
9. **Constant height above the ground below**, not above the highest ground as today.
10. **The log also holds** PX4's own position, its flight mode, and each of our positions it took or refused.
11. **The landing camera** is tried on the real Ohio photos. Phayeng is used up and is not flown.
12. Until the weekly reset only the start test and the first small mission.
