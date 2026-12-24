# Old stories age: right matches refused as suspects

Written 2026-12-24 18:00 UTC, before any result. Development ground only. First of at most two tries for this cause. The locked exam, its scorer and the promotion rule are not touched.

**Cause.** On real pictures the filter refuses 111 right matches in one stretch of 5 km (`results/ext/why_lost.md`): after a gap without matches it takes the right place for a rival story, and the old story never ages. On our own 12 dev sites, without attack, it is the same: 211 matches refused as rivals, 179 of them right (149 at idaho_conifer), the old story's last match typically 69 s back.

**Rule** (`estimator.Conflict.tells_apart`, option `story_ages`, candidate `sim/s0/nav_system_age1.py` on round 17):
1. A match is refused as a suspect only while the odometry can tell its story from the old one. Test and limit are the memory test's (6.3, from S1's odometry spec, not tuned).
2. If it can not, the match goes through the filter's normal gates and may move the position.
3. The level then covers both places until the new story has as much independent ground as the old one (at most 10 patches).

**What could go wrong:** a wrong match that lasts long enough is let in earlier than today. A2, A3 and G4 look for that.

| # | Mark | Limit |
|---|---|---|
| G1 | German development stretch, told its real attitude sensor, lengths scaled with height: trusted time | at least 35 % (now 28.0 %) |
| G2 | the same: accepted matches refused as suspects | at most 11 (now 111) |
| G3 | the same: the filter's own position from km 7.5 on | never more than 60 m off (now 165 m); 0 hazardous, 0 misleading |
| G4 | the same with one wrong match held for 60 s or 120 s, 10 to 60 m times 3.38 off, 20 replays each | hazardous outputs not more than today |
| A1 | Dev without attack, against round 17 | 0 hazardous, 0 misleading, availability not lower |
| A2 | Dev, the exam's seven attacks, hazardous in sum | not more than round 17 |
| A3 | Dev, the six longer or farther bursts of `stuck_shapes.py`, hazardous in sum | not more than round 17 |
| A4 | 652 random flights: without attack; seven attacks | 0 / 0, availability not lower; not more hazardous than round 17 |

All met: one run of the locked exam. One missed: not adopted as it is; the second try needs a cause found first. The 652 flights were used before (third try of the start test), so A4 is development, not proof. The start is known to 25 m as in the exam.
