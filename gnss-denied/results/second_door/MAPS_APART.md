# Wrong matches of the second way: its fault, or do the photos lie apart?

Written 2026-12-26, 07:35 UTC, before the first run. Asked for by the research log (06:43 UTC). Program: `maps_apart.py`.

**Known before:** 11 matches of the second way are 10.0 to 10.4 m off in eight seconds over Phalodi, and the first way measures the same there. But that is the matchers' own word. Here the shift between the two photos is measured by another method, the phase correlation of the map check, in windows of 125 m around every place with an accepted match, in the stored flights.

| # | Measure | Mark |
|---|---|---|
| P1 | Control, second photo made from the first, so no shift: windows measured under 1 m | at least 95 % |
| P2 | At the 11 places: the photos lie apart as the match says, within 3 m | at least 10 of 11 |
| P3 | Matches of the second way alone over 10 m off once the measured shift is taken out, Phalodi and Veraval together | at most 0.1 % |
| P4 | Matches over 10 m off, either way, where the two photos agree within 2 m | none |

- Real photos only for P2 to P4: Phalodi (same day) and Veraval (9 to 32 days apart). The finals stay closed. The corridor's flights lie with sub-session B: four of its eight were 65 to 244 m off, wrong places without doubt; those remain the method's own.
- Reported: how often the photos lie more than 4 m apart (the bound the map check promises for a whole map).
- **Whatever comes out, D9 and L5 stay missed.** This only says where the fault lies. If P3 or P4 is missed, the owner is told that the way itself errs more than asked.

## Result, 07:45 UTC, first run: P3 and P4 met, **P1 and P2 missed; what I had said about Phalodi was wrong**

| Photos | Matches | Window | Measured | Photos apart, median / 95 % / largest | under 1 m / over 4 m | Over 10 m off, all / second way alone | the same, shift taken out |
|---|---|---|---|---|---|---|---|
| made from the first (control) | 12,922, second way 2,258 | 125 m | 89.3 % | 0.53 / 1.65 / 3.5 m | 80.9 / 0.0 % | 0 / 0 | 0 / 0 |
| the same | | 250 m | 92.3 % | 0.58 / 1.61 / 2.9 m | 82.4 / 0.0 % | 0 / 0 | 0 / 0 |
| Phalodi, real | 12,406, second way 1,285 | 125 m | 96.5 % | 1.06 / 4.27 / 8.7 m | 46.0 / 6.0 % | 11 / 11 | 1 / 1 |
| the same | | 250 m | 99.8 % | 0.99 / 3.21 / 5.8 m | 51.3 / 4.6 % | 11 / 11 | 0 / 0 |
| Veraval, real | 13,873, second way 3,967 | 125 m | 67.3 % | 1.95 / 4.04 / 7.3 m | 11.8 / 6.0 % | 3 / 3 | 3 / 3 |
| the same | | 250 m | 90.8 % | 1.78 / 3.98 / 5.9 m | 13.7 / 4.9 % | 3 / 3 | 3 / 3 |

- **P1 missed: 80.9 % under 1 m** (95 % asked). The measure is good to about 1.7 m, not 1 m; the made photos have changed tones and shifted light, which it takes for a small shift.
- **P2 missed: 0 of 11 within 3 m.** The photos lie 4.2 to 5.5 m apart there, not 9 to 10 m as I had written; 5.8 to 6.3 m remained unexplained.
- **P3 met: 4 of 5,252, 0.076 %** (0.1 % asked), three of them at Veraval, 10.0 to 10.5 m off, where the shift could not be measured. **P4 met:** none where the photos agree within 2 m, with the same three not measurable.

### Looked for afterwards: where the other 6 m come from (`flight_errors.py`, the flight flown again, equal to the stored one to the last bit)

| Mean of the 11 places, m | east | north |
|---|---|---|
| Match minus truth | -3.3 | -9.6 |
| Photos apart | -1.5 | -4.1 |
| Errors given to the simulated drone: heading 5.3 deg off while banked 25 to 28 deg, tilt, height | -0.4 | -6.1 |
| Left | -1.4 | +0.5 |

**So the right place was found:** without the drone's errors both matchers put the picture 4 m off, as the photos are. The 10 m are two errors that happen to add up, neither of them the second way's. Over the whole flight 0.86 m are left in the median, 3.6 m in 95 %.
- **Counting:** "over 10 m off" in the Indian flights measures match, map and attitude together. The replays of real flights already take the attitude out (`score_replay.perfect_match`). New marks for wrong places should do the same; old counts stay as they are.
- **Not answered:** the corridor's four matches 65 to 244 m off. Those are wrong places.
- D9 and L5 stay missed. The way stays in use.
