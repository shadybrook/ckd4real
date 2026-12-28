# The first complete missions, flown 2026-12-28

PX4 v1.18 in its own simulator, real satellite photos of India. No GNSS receiver at all in ways A and B. The drone stands 10 m beside the plan's take-off point and is told the plan's. It takes off, confirms its position, flies out, surveys a box of 400 x 200 m on three lines at 100 m and 4 m/s, comes home, descends, and PX4 lands it. Program: `mission/fly.py`, plan files: `mission/plans/`. **Trial flights, one draw per place; the judged set with fresh draws comes later** (`PLAN_AND_MARKS.md`).

**Not in these flights:** haze, light, vibration, delay (clear air, wind up to 5 m/s only); motion sensing is a model of its errors (scale and heading errors, constant 0.05 m/s), not computed from pictures; under 30 m above ground the camera is switched off, so the last part of the landing is flown on motion sensing; no attack.

## VER-5 (our easiest Indian ground), map 23 October, ground 1 November 2022, seed 1

| Mission | Flies on | Outcome | Farthest from the route, m | Landed off the point, m | Turns right | Area seen | Our position trusted | Hazardous / misleading | Largest error of PX4, m | At touch-down: sideways, down, tilt |
|---|---|---|---|---|---|---|---|---|---|---|
| VER-5_s1 | A, motion sensing only | landed | 25.3 | 26.9 | 6 of 6 | 100 % | 90 % | 0 / 0 | 27.5 | 0.33 m/s, 0.31 m/s, 2.1 deg |
| VER-5_s1 | B, with map matching | landed | 4.0 | 2.0 | 6 of 6 | 100 % | 85 % | 0 / 0 | 12.2 | 0.35 m/s, 0.45 m/s, 4.6 deg |
| VER-5_s1 | D, GNSS | landed | 9.8 | 0.0 | 6 of 6 | 100 % | 90 % | 0 / 0 | 0.9 | 0.03 m/s, 0.35 m/s, 2.8 deg |

- **The software helps:** on motion sensing alone the drone ended 27 m from where it believed to be; with map matching it stayed within 4.0 m of the route and landed 2.0 m from the point.
- "Our position trusted" in A and D is our software looking on; PX4 did not hear it there.
- D's 9.8 m is the way from where it stood to the route. It knows its place from the first second. From the next flight on it goes to the plan's point first.
- Trust came 120 s after take-off, on the second side of the confirming loop. Until then the position was reported as not trusted, rightly: PX4 was 10 to 12 m off.
- The log (`B.log.jsonl`) holds every leg, commanded turn, and each change of trust with its reason.
