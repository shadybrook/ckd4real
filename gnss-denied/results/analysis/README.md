# What the old logs say about where to improve

Written 2026-12-24, 13:33 UTC. Diagnosis only: nothing here is a candidate, nothing was tuned. Flights: one at each of the 163 random development sites with a certified map (`loss_budget.py`, 52,596 frames, round 12), and the 12 dev sites of the exam (`score_r12_coast.json`, `weak_matches.py`). No test site, no Indian site.

**Where trusted time goes (163 sites, 39.3 % available)**

| Share of all frames | Cause while the position is not trusted |
|---|---|
| 23.1 % | no accepted match for 160 m or more |
| 17.2 % | matches used, protection level still at 15 m or more |
| 11.0 % | right matches there, more proof still asked |
| 4.9 % | matches only now and then |
| 4.6 % | right matches there, refused as suspect |

**How much a repair could bring at most** (each alone; they do not add up; the first two use the truth)

| Repair | Available | |
|---|---|---|
| A gate that never throws a right match away | 50.5 % (+11.2) | in 26.6 % of all frames the matcher finds the right place and the gate refuses it |
| Map error bound of 2 m everywhere instead of at least 4 m | 48.4 % (+9.1) | unsafe as it stands: at 4 of 49 sites with lidar the certificate promised too much |
| No extra proof after barren ground | 40.9 % (+1.6) | not worth the risk |
| Take-off point known to 3 m | 40.3 % (+1.0) | not worth much |

Zero hazardous outputs in all of these, without attacks.

**Where attacks get through (dev):** 2,571 of 2,996 hazards (86 %) at four sites, `chandler`, `kelso_dunes`, `badlands`, `central_valley`, all with 0 to 12 % available. The system has hardly a match of its own there and nothing contradicts the false one.
- *Checked and dropped:* refusing matches on ground that the archive photos call unusable. All 222 wrong natural matches lie on such ground, but 64 % of the false matches of the attacks lie on good ground (`chandler` 100 %): the fields look alike in the archive and have changed on the day.
- *Worth building:* the matches the gate throws away. At those four sites 31 to 56 % of them lie within 6 m of the truth and 0.26 to 0.51 % within 6 m of a given wrong place (163 random sites: 48 % and 0.36 %). As a source of position they failed before (`estimator_mht.py`, weak wrong runs got through). As a witness that can only take trust away they cannot do that: `results/witness/PASS_MARKS.md`.
