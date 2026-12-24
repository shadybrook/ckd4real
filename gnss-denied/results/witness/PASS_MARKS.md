# Weak matches as witnesses: pass marks

Written 2026-12-24, 13:33 UTC, before any code or run. First cause of loop round 1, first of at most two tries. Why: `results/analysis/README.md`.

**V1.** Matches the gate throws away are kept as votes for a place (match minus odometry). A *rival story* is a weak match that agrees within 6 m with at least three earlier ones of the last 40 s, spread over at least 80 m of flight, and has more votes than the filter's own position. While there is one, the protection level reaches at least from the filter's position to the rival's, plus 6 m, minus what the odometry may have drifted since (3 % of the distance flown, S1's odometry). It ends when weak matches side with the filter in the same way.
Position, used matches and alarms of the filter are untouched, the level is never lower. So no hazardous or misleading output can be added. All constants are the filter's own (6 m, 40 s, 80 m) or S1's.

| # | Mark | Limit |
|---|---|---|
| V-1 | Dev, attacks (round 12: 2,996) | at most 2,400 |
| V-2 | Dev, available (29.44 %) | at least 28.94 % |
| V-3 | 652 random flights, once, if V-1 and V-2 are met | cost per site at most 1.0 point; attacks lower |
| V-4 | Level never lower, position the same | every frame |

**Known limit.** In the exam a false match takes the place of every match while it lasts, so weak matches speak only before and after it.
