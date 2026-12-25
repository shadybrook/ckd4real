# The final on locked Indian ground: what is scored, and the marks

Written 2026-12-25, 12:56 UTC. None of these photos has been fetched. Fetched only after `FREEZE.json` is committed here and in `results/india_real/`. **One run. No change afterwards, and none of this ground is used for tuning, now or later.**

**Ground.** POR-7 (fields), POR-8 (town) near Porbandar; VIS-7 (hills, half trees), VIS-8 (lower hills), VIS-9 (forest hills) near Visakhapatnam: Satellogic EarthView, CC BY 4.0, three dates each. And 65 places from Functional Map of the World (non-commercial, kept out of iDEX).
Other blocks near the same two towns were used in the first Indian test of Dec 24; these five were not.

**Two versions, scored in the same run,** so that no choice is made after seeing the result:
- **A, in use:** `nav_system.py` with the second way shut (as in every Indian test so far).
- **B, candidate:** the same with the second way open where the map does not repeat (`results/second_door/PASS_MARKS.md`, second try). Flown only if its hard level passes on development ground (K4).

**Rules fixed now.** 100 m above ground, everything at once (`india_real.py`, levels day and hard, draws from the program's own seeds). Pairs of dates whose photos lie more than 4 m apart are left out before flying, by the direct comparison (`india_real.measured`), as on development ground; how many is reported. Heights: `india_height.py` at 100 m, no weather, as test H.

| # | Measure | Mark |
|---|---|---|
| P1 | Day, A and B: hazardous; misleading; trusted while the loss is reported | 0; 0; 0 |
| P2 | Day, A and B: accepted matches over 10 m off | at most 0.1 %; for B also of the second way alone |
| P3 | Day: trusted time of B against A | at least 1.2 times |
| P4 | Hard, B: hazardous; misleading; accepted matches over 10 m off | 0; 0; at most 0.5 % |
| P5 (= H3) | VIS-7 to VIS-9, test H at 100 m, tilt error 0.2 deg, version A | trusted at least 45 % |
| P6 | 65 places, the two photos leaning less than 0.5 m per metre of height: all accepted matches, first matcher and "agree" without any rule, 10 m or more off | at most 0.1 % |
| P7 (= K7) | 65 places, photos at most 12 months apart: taken only by the second way with the rule, 10 m or more off | at most 0.2 % |

Told beside them: each block, never trusted, under 10 m, recovery after losses, the kinds of ground and the grades easy, medium, difficult of the 65 places (grade = share of patches the first matcher accepts: 60 % and more, 25 % and more, less).

**What I expect:** P5 is at risk (forest hills). Trusted time at day about as on fields at Veraval; in forest less.
**What it cannot show:** a real flight, a real camera, a season gap (October to December only), moving things.

**Seen on development ground before writing this** (`places_practice_rule.md`): 120 practice places, photos at most 12 months apart: 0 of 3,038 accepted matches wrong, 0 of 452 of the second way with the rule. All 82 wrong ones (24 first matcher, 58 "agree") lie at places whose photos lean 0.5 or more against each other. A rule by lean would be better than one by age; it is not tested here as a rule, P6 tests its ground.
