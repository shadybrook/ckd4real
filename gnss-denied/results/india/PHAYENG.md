# Phayeng: the one unseen proof, flown once

Scored 12:26 UTC, 2026-12-26. Rules and marks were written and committed before any picture was opened: [PHAYENG_MARKS.md](PHAYENG_MARKS.md). Nothing was tuned here, and no number was run again.

**What it is.** A simulated flight over real drone photos of a valley in Manipur, 100 m above the ground. Map: the drone photos of 7 February 2017 at 0.6 m a pixel. Camera view: the drone photos of 5 March 2017. Flight, odometry, compass and height sensor are simulated. **This is no flight in India.**
**Which version.** The one frozen for iDEX (commit 76eaa82) with one repair, the ray walk in valleys (`sim/s0/valley.py`), found on other ground before.

| Mark | Limit | Result | |
|---|---|---|---|
| Y1 hazardous outputs (over 15 m off while claiming under 15 m) | 0 | 0 of 19,264 outputs | met |
| Y2 misleading outputs (error over the stated level) | 0 | 0 | met |
| Y3 matches at a truly wrong place | at most 0.57 % | 0 of 13,120 | met |
| Y4 map check with a third date (26 March) | a verdict, bound larger than the true shift | bound 10.7 m, true shift 6.1 m, 6 of 6 tiles | met |

**The weak side: a position was trusted only 10.7 % of the time, and never under 10 m.** The February map lies 6.1 m off. The check saw that and allowed for 10.7 m, which leaves 4.3 m of the 15 m for everything else. The position itself was better than claimed: median error 5.7 m while trusted, at most 8.1 m, most of it the map's own shift.

- 24 flights, one lap each. 68 % of the pictures gave a match past the front end.
- Per place of 80 m: 0 of 83 wrong, so with 95 % certainty at most 3.5 % of such places are. That is all this small ground can say.
- Ground the third date covers: trusted 9.1 % of 7,720 outputs, 0 wrong matches of 3,722. Ground it does not: 11.8 % of 11,544, 0 of 9,398. No difference in safety.
- With the exam's attacks put on the same flights, hazardous outputs: 282 (creep 36 m), 26 (stuck 60 s), 14 (creep 18 m), 0 in the other four. No mark was set; slow creeps are the known weak point.
- The two dates are 26 days apart: this says nothing about seasons.

**What it suggests, not tried here.** The check measures the map's shift but only widens the bound; it does not move the map. Had the map been moved by the measured shift, 2.2 m would have been left instead of 6.1 m. That is to be developed on the practice areas, never on Phayeng, which is used up.

Photos: uploader "JM", OpenAerialMap, CC BY 4.0. Map check: `phayeng_check.json`.
