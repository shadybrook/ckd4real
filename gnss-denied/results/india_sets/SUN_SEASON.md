# Which map photo? What sun, viewing angle, season and age cost, on real Indian photo pairs

**Non-commercial pictures (Functional Map of the World). Nothing here goes into the iDEX entry.**

## Seen on the 120 practice places (`sun_practice.md`), without marks, just looking

Program: `sim/s0/india_sun.py`, no new matching. "Shadows apart" is the distance between the tips of the two shadows of a thing 1 m tall.

- The first matcher accepts 50 % of the patches where the shadows are less than 0.5 m per m apart, 30 % where they are more.
- Fitted together with viewing angle, season and age, the shadows count and the season does not: leaving the season out explains just as much (0.44).
- 47 pairs lie more than 90 days apart in the year: 32 % accepted, 0 of 2,267 at a wrong place.

This was found by looking, so it proves nothing yet.

## Prediction for the 65 final places, written 17:55 UTC, 2026-12-25, before they were looked at in this way

Their matches are known since 15:50 UTC (P6, P7); their sun, viewing angles and season were not joined to them. Used once, nothing is tuned on them.

| # | Prediction | Mark |
|---|---|---|
| Q1 | slope for "shadows apart", all four causes together | below 0, with the whole 95 % range below 0 |
| Q2 | mean share accepted, shadows less than 0.5 apart against more | at least 1.3 times |
| Q3 | share explained lost by leaving out the season | less than 0.02 |

If all three hold, the rule for a flight is: **of the map photos that pass the position check, take the one whose shadows fall most like today's, before the newest one or the one of the same season.** It would still need a test in flights.

**Limits:** the lowest sun in any of these photos is 36 deg, so nothing is said about low sun. Pairs differ in many things at once; a fit is not an experiment. Photos from space, not from a drone.
