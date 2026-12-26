# Can the map photo alone tell, before the flight, where the ground will do? Marks

Written 22:13 UTC, 2026-12-25, before any calculation. No new flight, no new picture: the stored flights hold for every camera picture where it was taken and whether the match was accepted.

**Why:** the owner asked for a map of the ground on which the software works. Trusted time in India runs from 0 % (Muktsar, Kedarnath) to 50 % (Ludhiana), and the difficulty we had guessed beforehand was wrong. If the photo tells it, routes can be laid over good ground and a plan can say honestly where the software will not work. It changes nothing in the software that flies.

**What is looked at:** the piece of the map photo under each camera picture (128 m square, 1 m, grey). From it a few numbers: how strong the detail is at 1 to 4, 4 to 16 and 16 to 64 m, how much of it is edges, how much the piece resembles its surroundings (`repeats.py`). A straight weighting of these (logistic) gives the expected share of accepted matches.
**Set on:** the seven Veraval blocks, calm level, real pairs of dates; which numbers to use is chosen by leaving out one block at a time. At most six choices, all reported.
**Judged once on ground never used for this:** (a) the 13 wide areas, 52 flights, second photo made; (b) real dates: Phalodi 36 flights, and the five final blocks POR-7, POR-8, VIS-7, VIS-8, VIS-9, day level. Reading their stored flights tunes nothing that flies; they stay closed for tuning.

| # | Measure | Mark |
|---|---|---|
| M1 | Telling accepted from not accepted pictures (area under the curve; 0.5 is guessing), (a) and (b) each | at least 0.70 |
| M2 | Order of the 13 areas: expected against real share of accepted pictures, rank correlation | at least 0.60 |
| M3 | Ground called good (expected at least 50 %) against ground called bad (under 25 %), real dates (b) | accepted at least twice as often |
| M4 | Expected against real share over all of (b) | within 15 points |

At most two tries; a second one gets no new ground, so it would be reported as a second look and prove less.
**Not shown even if all are met:** other seasons, other satellites, other heights; that a flight over good ground is safe (that is the filter's task).

## Set on Veraval, 22:37 UTC, before the judging

Table: `learn.md`. Six choices, all in it. Taken: detail at three sizes, edges, likeness (`model.json`), area under the curve with the block left out 0.77 on average. Nearly all of it comes from the edges: sharp, lasting lines such as roads, walls, field borders. The town block VER-5 is the exception, 0.52: nearly everything is accepted there, so there is nothing to tell apart.
**Changed because of a fault of mine:** the 52 and 36 flights named above under (a) and (b) had led partly over smeared picture edges (`results/india_wide/PASS_MARKS.md`, end). They are judged on the flights flown again with whole squares, which do not exist yet at this moment. Seen of the old ones: the accepted share per area and flight. Nothing else changes.

## Judged once, 00:13 UTC, 2026-12-26 (`judged.md`): one of four marks met

| # | Result | |
|---|---|---|
| M1 | area under the curve (a) 0.702, (b) 0.738 | met, (a) barely |
| M2 | rank correlation over the 13 areas 0.52 | **missed** (0.60) |
| M3 | real dates: 90 % accepted on ground called good, 53 % on ground called bad: 1.7 times | **missed** (twice) |
| M4 | real dates: expected 52.7 %, accepted 79.1 %: 26 points off | **missed** (15) |

**What it means:** the map photo alone does not tell well enough where the software will work. No route may be planned on it, and it does not go into the map of tested ground as "predicted".
- **The dangerous mistake is Hanle** (cold desert): 77 % expected, 4 % accepted. The matcher puts only 30 % of the pictures there within 5 m of the true place (Kumaon 98 %), so it is right to refuse; the photo has edges all the same, and edges carry nearly the whole model. Why they do not help the matcher there has not been looked into.
- Elsewhere on real dates it is too cautious: Phalodi square 2 24 to 32 % expected, 65 to 88 % accepted. Set on Veraval, where the photos of a pair lie 9 to 32 days apart; the Phalodi photos were taken within an hour. One map photo cannot know that, so I would not expect the share itself (M4) to come out right on other pairs of dates.
- Fields at POR-7 were seen as worse than the rest, but still at three times their real share (47 for 16 %).
- **No second try now:** there is no fresh ground for it, and a better number on the same ground would prove little. What would help is not a finer model of one photo, but two photos of different dates of the same ground, compared before the flight. That is the pair test we already have (`india_wide.py pairs`), and it needs a second real photo for every area.
