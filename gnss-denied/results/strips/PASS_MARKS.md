# Strips with the current champion: pass marks

Written 2026-12-24, 12:35 UTC, before any run with round 12 on the dev flights. Order: the owner's plan of 2026-12-24, change 2. Strips = `seq_*.py` exactly as fixed on 2026-12-23; nothing about them is changed or tuned here.

**Known beforehand.** With an older champion the locked rule rejected strips: jumps of 10 s 21 -> 33, of 30 s 410 -> 461 hazardous outputs. In the plan's replay of 652 random flights with round 12: available 38.0 -> 45.6 %, all attacks 17,885 -> 17,449, but 10 s 3 -> 13 and 30 s 1,425 -> 1,641.

**S0, the locked rule.** Dev flights, exam's own attack placement, all seven kinds, baseline round 12 without strips. The rule in `compare_gauntlet.py` decides: no kind of attack may rise. Beside it, for information: the mean over 6 placements.

**If S0 fails because short attacks rise,** first the cause is written down here from the logs. Then at most two changes, both fixed in this text now:
- **S1, strips help but do not vouch.** A strip fix corrects the position; it does not count towards becoming trusted. Trust still needs single matches as today.
- **S2, only if S1 fails:** a strip is used only while the filter is not trusted (help to get back, nothing else).

**Marks for S1 and S2** (both must hold on dev): the locked rule promotes, and available at least 2 points more than without strips. Then the 652 random flights, once: 0 hazardous and 0 misleading without attacks; 10 s and 30 s attacks not above the baseline by more than two standard errors per site; available at least 3 points more.
Only a change that meets all this is run once on the whole exam, test sites included. If neither does, strips stay out and the numbers are kept here.
