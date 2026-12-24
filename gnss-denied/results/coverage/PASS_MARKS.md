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
