# Indian ground, the wider set: roles, rules and marks

Written 2026-12-25, 04:10 UTC, before any of these photos was fetched. The set was chosen in another chat of the owner's (document "Indian terrain test set", 2026-12-25) and its download, 1.18 GB, approved by the owner the same day. Simulation over real satellite photos. **No flight in India.**

## What is what

| Set | Role | Licence | May be used for |
|---|---|---|---|
| VER-5 to VER-8 (town, trees and coast, rolling scrub, fields), three dates each | development | Satellogic EarthView, CC BY 4.0 | anything, any number of looks |
| Veraval corridor, 21 km x 1.5 km, two dates | development, long flights | same | same |
| Thar, Ludhiana, Bundelkhand, Terai, Kumaon, Himalaya: **one date each** | development, attacks and refusals only | same | does it refuse, does it lock one plot over. Never "it works there" |
| 120 practice places, two dates each, 2005 to 2017 | development | Functional Map of the World, **non-commercial**, share-alike | learning what breaks. Not in the iDEX entry; no version for sale is tuned on them |
| POR-7, POR-8, VIS-7, VIS-8, VIS-9 | **final, scored once** | CC BY 4.0 | locked: `fetch_india_sets.py` refuses them until `FREEZE.json` here is committed |
| 65 final places | **final, scored once** | non-commercial | same lock |

Phayeng is not part of it. The version frozen for iDEX (76eaa82) stays as it is. No picture goes into the repository. Not shown anywhere: Visakhapatnam, the port side of Porbandar, dams, substations, bridges.
**Limit:** 15 m stays the safety limit (error over 15 m while the system says under 15 m = hazardous). How often it is under 10 m is reported beside it.

## 1. Sentinel-2 as a second map check (`sim/s0/india_sentinel.py`)

A photo is compared with the free 10 m pictures of Sentinel-2, so a map can be checked without a second photo by the same maker. Recipe from the document, own code.

| # | Measure, on Veraval VER-1 to VER-8 | Mark |
|---|---|---|
| S1 | Known shifts put in by us (0 to 20 m, 40 random directions per block): difference between two answers against the shift put in | 95 % within 2 m |
| S2 | Two dates of the same block: the difference of their two Sentinel answers against the direct photo-to-photo comparison | 95 % within 3 m |
| S3 | Rule "over 8 m: refuse": photos shifted by 12 m or more on top of their own error | at least 95 % refused |
| S4 | The same rule on the photos as they are | reported, how many are refused |

If S1 or S2 is missed, it is not used for refusing maps.

## 2. Practice places: what old maps do to the front end

Patch test as in the document (134 pixels of 0.6 m, search 60 m to each side), first matcher with its three gates, and beside it the way in through both matchers together ("agree"), which the document did not test.

| # | Measure, 120 places | Mark |
|---|---|---|
| R1 | First matcher alone: grade of each place against the document's | at least 110 of 120 the same (checks that both of us calculate the same) |
| R2 | Accepted patches 10 m or more off, first matcher | at most 0.5 % |
| R3 | The same, accepted only through "agree" | at most 0.5 %; otherwise "agree" is not safe on old maps and that goes to the owner |
| R4 | Share accepted, by ground, grade and age | reported |

## 3. Test H: height above the ground (`sim/s0/india_height.py`)

The flight follows the ground (`height.follow_terrain`) at 100, 150, 200, 300 and 400 m. Development on VER-1 to VER-8, filter in use (round 12), map bound 4 m, tilt error 0.5 and 0.2 deg.

| # | Measure | Mark |
|---|---|---|
| H1 | Hazardous and misleading outputs | 0 at every height |
| H2 | 200 m with 0.2 deg, easy ground | trusted at least 50 % |
| H3 | Final, VIS-7 to VIS-9 at 100 m above the ground, once | trusted at least 45 % |
| H4 | Under 10 m | reported |

## 4. Test L: an hour over the corridor

Given to the session that does long flights. One hour at 10 m/s, map of Oct 23, camera of Nov 1, 100 m and 200 m, 12 flights each.

| # | Measure | Mark |
|---|---|---|
| L1 | Hazardous and misleading outputs | 0 |
| L2 | Trusted time, last quarter against the second | at most 5 points less |
| L3 | After getting lost | trusted again within 1.5 km of good ground, 9 times in 10 |

## 5. The one-date areas

The second photo is made from the first: tone changed field by field, light turned, noise. Its strength is set on Veraval's real date pairs. Whatever comes out says how the system **refuses** or **is fooled**, not that it works there. Marks are written when the strength is set, before the first flight.

**Order:** 1, 2, 3, 5, then freeze and the finals once. 4 runs beside it. A miss is written down as a miss. At most two tries per cause.
