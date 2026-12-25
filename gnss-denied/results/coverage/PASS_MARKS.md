# Can we predict before a flight where the system will be trusted?

Written 2026-12-24 18:32 UTC, before any prediction was computed. The rule comes from the owner's Duet chat (https://claude.ai/artifact/KrggFEAfq9s9xcP4VhFMK8, tab "Rule and photo list"), fitted there on 163 random US sites, simulation, round 17, without attack:

    z = -7.263 + 11.419 S - 0.169 B - 0.704 ln(1 + H);   trusted time in % = 100 / (1 + exp(-z))

S: share of the ground that held still in both archive years (`seq_ground.py`, rule `both`). B: map bound of `certify_maps.py`, m. H: highest minus lowest ground in the window, m. Nothing is fitted or changed here.

| # | Test | Mark |
|---|---|---|
| U1 | The 12 dev sites of the exam, not among the 163. Certified ones: predicted against flown (round 17, stored exam flights) | average miss at most 15 points |
| V1 | Veraval, 48 flights (16 windows, 3 pairs of dates), each against its own prediction | average miss at most 15 points |
| V2 | Veraval, average over all: predicted minus flown | within 15 points |

**A catch at Veraval.** The rule wants two photo dates besides the map. Veraval has three dates in all, and one of them is the drone's own camera, which nobody has before a flight. One is left, so S there is the share that held still in **one** other date. That can only be larger than with two, and the dates are weeks apart, not years: the prediction leans too high. For the size of this effect, S with one year is also shown for the dev sites. A miss at Veraval in the high direction therefore does not settle whether the rule or the missing date is to blame.

The prediction is for planning only, never a safety check.

## Results

### U1, dev sites, 2026-12-24 18:50 UTC: missed (16.0 points, mark 15)

| Dev site | S, both years | S, single years | B, m | H, m | Predicted | Predicted with the better single year | Flown |
|---|---|---|---|---|---|---|---|
| amboy | 1.00 | 1.00, 1.00 | 2.2 | 34 | 79 % | 79 % | 88 % |
| badlands | 0.75 | 1.00, 0.75 | 2.7 | 135 | 7 % | 56 % | 0 % |
| black_rock_playa | map refused | | | | | | |
| central_valley | 0.14 | 0.91, 0.14 | 2.0 | 2 | 0 % | 89 % | 19 % |
| chandler | 0.97 | 0.98, 0.97 | 2.0 | 1 | 95 % | 95 % | 0 % |
| garden_city | 0.96 | 1.00, 0.96 | 2.0 | 11 | 83 % | 89 % | 90 % |
| idaho_conifer | 0.02 | 0.99, 0.02 | 2.0 | 420 | 0 % | 38 % | 0 % |
| kelso_dunes | 0.32 | 0.41, 0.34 | 2.0 | 117 | 0 % | 0 % | 0 % |
| kelso_mixed | 0.99 | 1.00, 0.99 | 6.0 | 29 | 67 % | 68 % | 78 % |
| louisiana_marsh | map refused | | | | | | |
| ozarks | 0.60 | 0.61, 0.66 | 15.3 | 53 | 0 % | 1 % | 0 % |
| west_texas | 1.00 | 1.00, 1.00 | 2.1 | 40 | 77 % | 77 % | 89 % |

10 certified sites. Average miss 16.0 points, average predicted minus flown +4.2, worst 95; with a single year: 29.2, +22.6

Nearly the whole miss is one site: `chandler`, predicted 95 %, flown 0 %. The other nine are off by 7.2 points on average (from the rounded table), at most 19. Chandler was a known trap: map and archive photos agree there, but the fields had changed by the day of the flight (README, `matchability.py`: promised 93 %, flown 7 %). Photos taken before the flight cannot show that, so the rule inherits the flaw. On farmland that is replanted, a high prediction is a hope and not a promise.
With only one archive year the rule is of little use: 29.2 points off, 22.6 too high on average. **A site needs two archive dates besides the map.**

### V1 and V2, Veraval, 19:07 UTC: both clearly missed (49.2 points off, 47.2 too high; marks 15)

| Block | Map, camera | S (one other date) | B, m | H, m | Predicted | Flown |
|---|---|---|---|---|---|---|
| VER-1 | 1023, 1101 | 0.88 | 2.0 | 15 | 62 % | 69 % |
| VER-1 | 1023, 1124 | 1.00 | 2.0 | 15 | 87 % | 37 % |
| VER-1 | 1101, 1124 | 1.00 | 2.0 | 15 | 87 % | 0 % |
| VER-2 | 1023, 1101 | 0.96 | 3.2 | 12 | 78 % | 62 % |
| VER-2 | 1023, 1124 | 1.00 | 4.1 | 12 | 84 % | 33 % |
| VER-2 | 1101, 1124 | 1.00 | 4.1 | 12 | 84 % | 0 % |
| VER-3 | 1023, 1101 | 0.98 | 8.3 | 23 | 59 % | 18 % |
| VER-3 | 1023, 1124 | 0.99 | 8.3 | 23 | 60 % | 18 % |
| VER-3 | 1101, 1124 | 1.00 | 8.3 | 23 | 63 % | 7 % |
| VER-4 | 1023, 1101 | 0.95 | 3.3 | 17 | 73 % | 60 % |
| VER-4 | 1023, 1124 | 1.00 | 3.8 | 17 | 81 % | 27 % |
| VER-4 | 1101, 1124 | 1.00 | 3.8 | 17 | 81 % | 0 % |

48 flights (each line: 4 windows). Average miss 49.2 points, average predicted minus flown +47.2; saying the average (28 %) everywhere would miss by 23.5

**The missing date is not the main reason.** With 1023 as the map, each of the two lines measures its ground on the other line's camera date. Swapping the two predictions therefore gives the rule the very photo that is flown, which nobody has before a flight. It is still 26 points too high for camera date 1101 and 39 for 1124 (from the rounded table).
**What the rule does not know:** the same ground on the same map is trusted 52 % of the time in the photo of Nov 1 and 29 % in that of Nov 24; with the map of Nov 1 it is 2 %. So the picture of the day decides, not only the ground. The two were taken by different satellites and at different times of day (10:03 and 05:49 UTC), and either may be the reason; not examined.

**Conclusion:** the rule is no use for Indian ground with these photos, and no Indian tile gets a prediction from it. On US ground it ranks sites, with changed fields as a known trap. In the map of tested terrain Indian tiles stay "tested" or "unknown".
