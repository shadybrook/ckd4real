# Strips with the current champion: pass marks

Written 2026-12-24, 12:35 UTC, before any run with round 12 on the dev flights. Order: the owner's plan of 2026-12-24, change 2. Strips = `seq_*.py` exactly as fixed on 2026-12-23; nothing about them is changed or tuned here.

**Known beforehand.** With an older champion the locked rule rejected strips: jumps of 10 s 21 -> 33, of 30 s 410 -> 461 hazardous outputs. In the plan's replay of 652 random flights with round 12: available 38.0 -> 45.6 %, all attacks 17,885 -> 17,449, but 10 s 3 -> 13 and 30 s 1,425 -> 1,641.

**S0, the locked rule.** Dev flights, exam's own attack placement, all seven kinds, baseline round 12 without strips. The rule in `compare_gauntlet.py` decides: no kind of attack may rise. Beside it, for information: the mean over 6 placements.

**If S0 fails because short attacks rise,** first the cause is written down here from the logs. Then at most two changes, both fixed in this text now:
- **S1, strips help but do not vouch.** A strip fix corrects the position; it does not count towards becoming trusted. Trust still needs single matches as today.
- **S2, only if S1 fails:** a strip is used only while the filter is not trusted (help to get back, nothing else).

**Marks for S1 and S2** (both must hold on dev): the locked rule promotes, and available at least 2 points more than without strips. Then the 652 random flights, once: 0 hazardous and 0 misleading without attacks; 10 s and 30 s attacks not above the baseline by more than two standard errors per site; available at least 3 points more.
Only a change that meets all this is run once on the whole exam, test sites included. If neither does, strips stay out and the numbers are kept here.

## S0: rejected by the locked rule (12:39 UTC, `s0_dev.md`)

Available 29.44 -> 32.92 %, 0 / 0 without attacks, all attacks 2,996 -> 2,829 (mean of 6 placements 2,628 -> 2,421, -207 +- 69), 10 s 0 -> 0. But the 18 m creep rises from 395 to 412 at the exam's placement, and no kind may rise. (Its mean over 6 placements falls, 430 -> 368; the exam's placement counts.)

**Cause, from the logs of the attacks that got worse** (6 placements; 10 s 0 -> 12, 30 m creep 33 -> 135, almost all at `chandler` and `central_valley`). Every one starts before the filter was healthy, with no used match in the minute before.
1. *Strips lower the proof asked of single matches.* The filter asks for more independent patches after ground where nothing matched (`Skeptic`). A strip fix marked that ground as matching, and it also served as the earlier, independent witness (`confirmed`). So a wrong single match was believed after two patches (`chandler` loop 3, frame 318).
2. *Bookkeeping.* A strip fix sat in the columns of a single match, with the strip's averaged sensitivity to tilt. A wrong match injected on such a frame inherited it and got a lower level than it deserves (`badlands` loop 0).

**S1 as built** (fixed before its first run): a strip travels in its own channel and is looked at only when the frame has no usable single match, so an attack still replaces it. It does not count as matching ground, nor as a witness for a single match. While the system is not trusted a strip confirmed by an earlier one
moves the position, but the protection level stays at 15 m or above. While trusted it is used like any match. It still speaks against matches that contradict it. **S2**: as S1, but ignored while trusted.

## S1 on dev: missed (12:42 UTC, `s1_dev.md`)

Every kind of attack falls or stays (2,996 -> 2,383; mean of 6 placements 2,628 -> 2,210), 0 / 0 without attacks: the cause above was the right one, and the locked rule's conditions are met on dev. But available rises only from 29.44 to 30.80 %, **+1.4 points against my mark of 2: missed.** The mark is not moved.
S2 follows, as declared. The 652 random flights are run with both for information only: they are development data and do not rescue a missed mark.

## S2 on dev: missed. Strips stay out (12:48 UTC, `s2_dev.md`)

Available 29.44 -> 29.95 %, attacks 2,996 -> 2,514, 0 / 0. +0.5 points against 2: missed. **Neither form is adopted, and the exam is not run.** What was learned is used elsewhere: a strip in its own channel, which moves the position but never vouches for it, makes the system safer under every kind of attack.

**The 652 random flights, for information** (163 sites, `random_s1_s2.md`; not tuned, one run): S1 38.0 -> 42.8 % available (per site +4.9 +- 0.6 points, 1 site worse), attacks 17,885 -> 15,759 (per site -13.0 +- 2.5), 10 s attacks 3 -> 3, 0 / 0 without attacks.
S2 +2.3 points, attacks 16,148. The dev mark stays missed: 12 sites said +1.4 where 2 were asked. The random sites are 13 times as many places and say +4.9. Whether S1 may take the exam all the same is the owner's decision.

## S1 takes the locked exam once: owner's decision (2026-12-24, 13:11 UTC, "Run the strips exam"), written before any test-site data was built

S1 missed my own mark on dev (+1.4 points where 2 were asked). The owner lets it take the exam all the same. Scorer, exam flights and promotion rule are used as they are; `test_lock.py` before and after.

**How strips reach the scorer.** The exam's flights hold single matches only. The scorer hands each frame's `reason` text to the system, and that is the strip channel. The candidate (`sim/s0/nav_system_s1strips.py`) brings the strips itself: a table made beforehand from the same stored pictures (`sim/s0/strip_exam.py`), found by the flight's odometry. No truth goes into it.
Strips are built with the constants of 2026-12-23, nothing changed for the test sites. **New: on a map without a passed map check strips are refused, as single matches are** (4 of 13 test sites, 2 of 12 dev sites).

**Order.** (1) Rehearsal on dev: the builder must reproduce stored dev flights to the bit, and the candidate must give 30.80 %, 0 / 0, attacks 0 / 0 / 136 / 587 / 291 / 1,369 / 0 as in `s1_dev.md`. (2) Commit the candidate. (3) Build the 13 test sites without looking at any number but "frames outside strips identical to the exam's flights". (4) Score once. No second run, no change afterwards.

**Reading, fixed now.** The rule judges dev only, and the dev numbers are known: **it will say PROMOTE. The open question is the test split.**

| # | Test split, against round 12 (34.62 %, 0 / 0, attacks 0 / 0 / 134 / 321 / 300 / 1,296 / 0) | Mark |
|---|---|---|
| T1 | Hazardous and misleading without attack | 0 / 0. If not, S1 is not put into use whatever the rule says, and goes back to the owner |
| T2 | Attacks | no kind above round 12. If one is, it is reported and the owner decides |
| T3 | Available | more than 34.62 % |

Tried so far: about 28 variants of the strip matcher (dev, 2026-12-23), then S0, S1, S2 in the filter. Whatever comes out, the version frozen for the Indian test and iDEX (76eaa82, no strips) stays: strips have not flown over India, nor in the closed loop.

**Rehearsal on dev, passed (13:14 UTC).** Builder: ground check of `chandler` and four flights (`central_valley`, `chandler`, loops 0 and 3, 70 strips) identical files. Candidate (8b5b8cd) through the scorer's own functions: 30.80 %, 0 / 0, attacks 0 / 0 / 136 / 587 / 291 / 1,369 / 0 = 2,383, as in `s1_dev.md`; refusing strips on unchecked maps changes nothing on dev. The 13 test sites are being built with this code.

**Before scoring, one repair of the lookup (13:42 UTC).** All 25 sites fly the same six loops, so the table could not be found by odometry alone (its own check stopped the build). The key now also has the onboard sensitivities, which no attack changes: 150 keys for 150 flights. Filter, strips and constants are untouched; no result of a test site had been seen.
Dev rehearsal again, now with the full table: 30.80 %, 0 / 0, 2,383. Every frame of the 150 flights outside the strips is the exam's, to the bit. `test_lock.py` passes. Next: `python evaluate_gauntlet.py --system nav_system_s1strips --out results/gauntlet/score_s1strips.json`, once.

## Result: S1 passes the locked exam, all three test marks met (13:44 UTC, `results/gauntlet/score_s1strips.md`, scored once at 6ffdccc)

| | Round 12 | S1 | |
|---|---|---|---|
| **Test**, available | 34.62 % | **38.7 %** (+4.1) | T3 met |
| **Test**, hazardous / misleading without attack | 0 / 0 | 0 / 0 | T1 met |
| **Test**, attacks: single, stuck 10 / 30 / 60 s, creeps | 0 / 0 / 134 / 321 / 300 / 1,296 / 0 = 2,051 | 0 / 0 / 73 / 136 / 232 / 1,026 / 0 = **1,467** | T2 met, no kind higher |
| Dev, available | 29.44 % | 30.80 % (+1.36) | rule 4a: PROMOTE |
| Dev, attacks | 2,996 | 2,383 | no kind higher |

**S1 is the exam's champion (round 13, `nav_system_s1strips.py`) by the locked rule.** My own dev mark of +2 points stays missed; the test split gives +4.1, the 652 random flights +4.9 per site.
What it does not mean: `nav_system.py` (round 12) stays what the Indian test, the iDEX entry and the closed loop use. Strips have not run live, and have not flown over India. Known fault, to be repaired in the loop: the second strip shares four fifths of its ground with the first (`results/recovery/PASS_MARKS.md`).

## A gap in the attack test, found after the exam (13:59 UTC), and the check for it

The exam's attacks replace the single match of a frame. A strip adds up the pictures of 400 m, and those pictures stay the natural ones even where the single match is attacked. A real false picture would mislead the strip as well. So a part of the fall in attack hazards (test 2,051 -> 1,467) may come from how the attack is made, not from the strips. This was not said before the exam; it should have been.

Check on the dev flights (`sim/s0/strip_attack.py`, no test site), same attacks, two harder versions:
- **dropped:** a strip that contains any attacked picture is not issued.
- **fooled:** a strip whose attacked pictures are half or more points at the false place, moved along with odometry; one is issued every 40 m after the attack as long as that holds and the frame has no usable single match. Strips with fewer attacked pictures are not issued.

Reading, fixed before the run: if with **fooled** strips any kind of attack is above round 12 (0 / 0 / 150 / 795 / 395 / 1,656 / 0 = 2,996), strips are not put into use anywhere until that is repaired, and the owner is told that the exam's attack numbers for rounds 13 and 14 flatter them. Otherwise the numbers of the harder versions are quoted beside the exam's from now on. Trusted time without attack is not touched by any of this.

**Result (14:03 UTC, `attack_reach.md`): the exam's attack numbers flatter the strips.** Dev, hazardous under attack:

| | exam | dropped | fooled | Above round 12 when fooled |
|---|---|---|---|---|
| Round 12 | 2,996 | | | |
| S1 | 2,383 | 2,601 | 2,857 | stuck 30 s (179 / 150), stuck 60 s (816 / 795), 18 m creep (484 / 395) |
| S1 + witnesses | 1,690 | 1,879 | 2,025 | 18 m creep (438 / 395) |

By the reading above: **strips (rounds 13, 14) are not put into use anywhere until this is repaired.** The exam's verdict stands as the rule gave it, but its attack numbers for the two rounds are quoted only together with these. Even with fooled strips round 14 lies 32 % below round 12 in sum. The extra hazards are at `chandler` (502 -> 751). Trusted time without attack is not affected.
The closed-loop flights of `results/live14` go on: they are a test, round 14 stays off by default.

## S3, the repair: strips do not prolong trust either (marks 14:04 UTC, before its first run)

**Cause.** While the system is trusted, a strip lowers the uncertainty like a single match and counts as an accepted match for the rival check. After an attack that made the system trusted at a false place, a fooled strip keeps it trusted there.
**S3.** S1, but a strip heard while the system is trusted does not lower the level: it goes on growing as if the strip had not been, and the strip is remembered, not accepted. Everything else is S1. First of at most two tries for this cause.

| # | Dev, S3 + witnesses | Mark |
|---|---|---|
| F1 | Attacks with **fooled** strips | no kind above round 12 (0 / 0 / 150 / 795 / 395 / 1,656 / 0) |
| F2 | Attacks as in the exam, and **dropped** | no kind above round 12 |
| F3 | Without attack | 0 / 0, available at least 30.0 % (round 12: 29.44, round 14: 30.80) |

If all are met: the 652 random flights once, available at least 3 points above round 12 (S1: +4.9), 0 / 0. Then the locked exam once, and only then may strips be put into use.

**S3 on dev: F1, F2, F3 met at the first try (14:06 UTC, `attack_reach_s3.md`).** Fooled strips: 0 / 0 / 85 / 385 / 371 / 1,069 / 0 = 1,910, no kind above round 12. Exam's form 1,690, dropped 1,879. Available 30.24 %, 0 / 0. The price is 0.56 points of trusted time against S1.

**S3 + witnesses on the 652 random flights: met (14:16 UTC, one run, `random_s3.md`).** Available 41.3 % (round 12: 38.0, S1: 42.8; mark: at least 41.0), 0 / 0 without attack. Attacks as in the exam 12,565, with fooled strips 12,819 (round 12: 17,885), no kind above round 12 in either.
**What is next for S3** (`nav_system_s3witness.py`): in the exam as it is, S3 and round 14 have the same attack numbers on dev, because the exam does not see the gap; S3 only has 0.56 points less. The locked rule would therefore keep round 14, the version with the fault. Whether attacks in the exam should reach the strips is a change of the exam and the owner's decision. S3's one exam run waits for it.

## The exam is toughened (owner's decision "Toughen the exam", 2026-12-24; written 14:22 UTC, before re-locking and before any score)

**Change** (`evaluate_gauntlet.py`): the exam now hands out the strips itself, from the locked table `exam_strips.npz`, and its attacks mislead them as in the form "fooled" above. Placement and size of all attacks, the 150 flights, the alert limit and the promotion rule are unchanged. `test_exam_strips.py`: identical to the check that found the gap, 174,468 attacked frames.
**Rehearsal on dev**, all three as known: round 12 29.44 %, 2,996; round 14 30.80 %, 2,025; S3 + witnesses 30.24 %, 1,910; 0 / 0 each.
**Order.** Commit, re-lock, `test_lock.py`, then one run each: round 12 (`nav_system`), round 14 (`nav_system_s1witness`), S3 (`nav_system_s3witness`).

**Reading, fixed now**

| # | Check | Mark |
|---|---|---|
| E0 | Round 12, which knows no strips | every number as in `score_r12_coast.json`. If not, the change did more than it should and nothing below counts |
| E1 | Round 14 against round 12 | expected on dev: REJECT (18 m creep 438 / 395). It then loses the title of round 13 / 14 |
| E2 | S3 against round 12, and against round 14 | the rule must say PROMOTE both times. Then S3 is the exam's champion |
| T1 | S3, test split, without attack | 0 / 0. If not, it is not put into use whatever the rule says |
| T2 | S3, test split, attacks | no kind above round 12 (0 / 0 / 134 / 321 / 300 / 1,296 / 0). If one is, the owner decides |
| T3 | S3, test split, available | above round 12 (34.62 %) |

The rule judges dev, where all numbers are known already; the test split is the real check. S3 was chosen on dev and the random flights only: 3 forms of strips tried (S1, S2, S3), no test-site number of S3 seen.

### Result (14:24 UTC, `results/gauntlet/score_stripexam_*.md`, each scored once at f96e2b3)

| | Round 12 | Round 14 (S1) | **S3 + witnesses** |
|---|---|---|---|
| Test, available | 34.62 % | 38.71 % | **36.73 %** |
| Test, attacks | 0 / 0 / 134 / 321 / 300 / 1,296 / 0 = 2,051 | 0 / 0 / 82 / 33 / 204 / 972 / 0 = 1,291 | 0 / 0 / 57 / 33 / 190 / 960 / 0 = **1,240** |
| Dev, available | 29.44 % | 30.80 % | 30.24 % |
| Dev, attacks | 0 / 0 / 150 / 795 / 395 / 1,656 / 0 = 2,996 | 0 / 0 / 106 / 411 / 438 / 1,070 / 0 = 2,025 | 0 / 0 / 85 / 385 / 371 / 1,069 / 0 = 1,910 |
| Hazardous / misleading without attack | 0 / 0 | 0 / 0 | 0 / 0 |

E0 met (round 12 identical in every number). E1 as expected: round 14 REJECT, it loses the title. E2 met: S3 PROMOTE over round 12 (4a) and over round 14 (4b). T1, T2, T3 met.
**S3 with witnesses (`nav_system_s3witness.py`) is the exam's champion, round 15.** The price against round 14 is 2.0 points of trusted time on the test sites.
On the test sites the old exam had flattered round 14 by little (1,230, now 1,291); the fault shows at dev sites with hardly a match of their own.
