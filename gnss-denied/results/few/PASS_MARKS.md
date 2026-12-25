# Few matches, little trust: marks

Written 2026-12-25, 15:58 UTC, before the rule was run on any of the flights that decide.

**Why.** Twice today attacks did the most harm where few true matches come in: fog and drops (sub-session A), and the Himalaya area (70 % of all hazardous outputs of six areas, with 4 % of the pictures matched). Looked at on the development flights "day" (68, seven attacks, three placements each): 40 % of the hazardous outputs of the version in use and 43 % of those of round 17 come where fewer than 15 % of the true pictures of the last two minutes gave a match. Of the outputs trusted without an attack, under 1 % come there.

**What.** `sim/s0/few.py` on top of round 17: the level stays at 15 m or more unless at least a fifth of the pictures between 180 and 60 s ago gave a match that passes the gates. The last 60 s do not count, because an attack fills exactly those. Position and matches used do not change and the level is never lower, so the rule cannot make anything less safe; it can only cost trusted time.

**How it was chosen.** On VER-1 to VER-4 of level "day" (40 flights), 36 forms: three numbers on a grid. There the chosen one keeps 98 % of the trusted time and leaves 54 % of round 17's hazardous outputs under attack (79 % of round 12's). Numbers from the choice are not a result.

**It does not help** against an attack longer than about 60 s that begins on ground with many matches, and not against one that lasts longer than two minutes.

## Marks (flights not used for the choice)

| | Flights | Mark |
|---|---|---|
| F1 | Indian: "day" VER-5, 7, 8; the six one-date areas; the 13 wide areas; "hard" VER-5, 7, 8 | trusted time without attack at most 1.0 point under round 17, in each of the four groups |
| F2 | the same | hazardous outputs under the seven attacks: at least 25 % fewer than round 17 over all groups together |
| F3 | 652 random US flights (strips too are misled) | trusted at most 1.0 point under round 17; hazardous under attack at least 10 % fewer |
| F4 | exam dev flights (72), filter only | trusted at most 1.0 point under round 17 |
| F5 | weather flights of sub-session A over Veraval, fog 0.3 km and drops 30 % | hazardous under attack at least 25 % fewer than round 17 |

One run each. If a mark is missed there is one more try. Then the candidate waits for the first round of the loop (Dec 27); the locked exam once, and only if F1 to F5 are met. Not for the version in use, and not for iDEX.

## First try, 2026-12-25, 16:08 UTC: F1 missed

| Group | Flights | Trusted, round 17 -> with the rule | Hazardous under attack |
|---|---|---|---|
| day, VER-5, 7, 8 | 28 | 35.67 -> 35.41 % (-0.26) | 424 -> 383 |
| hard, VER-5, 7, 8 | 28 | 5.57 -> 5.48 % (-0.09) | 130 -> 95 |
| six one-date areas | 72 | 58.23 -> 56.63 % (**-1.60**) | 971 -> 618 |
| 13 wide areas | 88 | 21.40 -> 19.74 % (**-1.66**) | 1,748 -> 1,288 |

**F1 missed** (at most 1.0 point in each group). F2 met: 3,273 -> 2,384, 27.2 % fewer. The time goes where a flight comes from barren onto good ground: a few flights lose a lot (up to 35 points), because trust waits until the good ground is over a minute old.
F3 to F5 were **not** run with this form (stopped before their first table), so those flights stay unseen for the second and last try.

**No second try, 16:18 UTC.** After the judgement 24 forms of the same rule were looked at on these flights (`forms.md`). Of those that cost at most 1.0 point in every group, the best takes away 17 % of the hazardous outputs; the mark was 25 %. No form of this family meets both marks even on the flights it could be fitted to, so a second try would only be spent. The reason is in the matter itself: seen from the filter, a minute of good ground after barren ground and a minute of attack look the same. **The rule is not used.** What it could buy at the price of 1.6 points stays written here, should the owner want that trade. A repair needs another signal than the number of matches.
