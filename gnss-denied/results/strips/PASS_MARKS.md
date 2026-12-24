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
