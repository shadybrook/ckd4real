# The filter is told that the odometry is lost

Written 2026-12-24 19:11 UTC, before any run of this change. Found in the owner's Duet chat (https://claude.ai/artifact/PnP3czHsDZCR9yw1s3vkH4): the filter always believes the odometry step. If the odometry freezes or carries on blindly and no match comes, it goes on claiming a position (there: 440 of 571 runs trusted at that moment became hazardous with round 12, 434 with round 17). Read in our code: true, `run_filter` has no input for it.

**The change.** A frame may carry `odo_lost`: the step into this frame is not valid. Without the mark nothing changes. With it (`lost.py`, `estimator.run_filter`):
- the step is replaced by the last speed (mean of 3 to 1 s before the loss), and the position's uncertainty grows as for a constant speed error of 3 m/s (1 sigma), the Duet chat's number;
- no match and no strip is used and the level is at least 15 m: **no trust without odometry**, however good the matches look, because nothing can check them then;
- all evidence that rests on the odometry path starts anew: witnesses, rival stories, copies, creep and memory test. Trust afterwards has to be earned with fresh ground. Strips (400 m of path) count again only after 400 m with odometry.

**Runs.** Replay, faults of 5, 10 and 30 s, one place per flight drawn by a fixed seed, odometry frozen or carrying on. Matches kept, none during the fault, or a wrong match (10 to 60 m off, as in the exam) for 30 s from the start of the fault. Matches more than 60 m from the filter's prediction are left out, as the matcher would not look there. Round 12 and round 17, each with and without the input.
Sets: 60 dev flights (building); one flight at each of the 163 random sites (seen in the Duet chat for this idea, so no proof); **sub-session A's 144 Veraval flights in gusts, never used for this: these judge.**

| # | Mark | Limit |
|---|---|---|
| N0 | No fault, all sets | every output identical to today's |
| N1 | Fault reported, matches kept or none | 0 hazardous |
| N2 | the same | 0 misleading |
| N3 | Level in every frame without odometry | at least 15 m |
| N4 | Fault plus wrong match | not more hazardous outputs than today |
| N5 | Matches kept, from 60 s after the fault on | at least 80 % of the trusted time without a fault |

Told beside them: the fault reported 1 s late; time until trust returns.
**Known limits.** It covers a tracker that knows it is lost. One that slips or halves the motion without noticing is not covered. How soon a real tracker reports is unknown. In the runs with today's filter the strips stay right during the fault, which flatters today's round 17. If all marks are met: flights in PX4 with their own marks. At most two tries.

**Order, for the record (19:12 UTC):** the replay tool was tried on two dev and two gust flights before this file was committed, and the first lines of its table were seen. The marks above were written before that and are unchanged.

## First try, 19:22 UTC: missed on the dev flights (N4 and N5)

dev: 60 flights. N0, identical without a fault: True. Runs not settled: 0

| System | Matches | Filter | Runs (trusted before) | Hazardous outputs (runs) | Misleading (runs) | Lowest level without odometry | Trusted, all | From 60 s after, share of no fault | Seconds until trusted, median |
|---|---|---|---|---|---|---|---|---|---|
| round 12 | kept | today | 360 (144) | 4 (2) | 26056 (142) | 10.1 m | 13.3 % | 14 % | 0 |
| round 12 | kept | told | 360 (144) | 0 (0) | 0 (0) | 15.0 m | 22.5 % | 76 % | 12 |
| round 12 | kept | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.0 m | 23.3 % | 78 % | 13 |
| round 12 | none | today | 360 (144) | 2513 (88) | 28716 (192) | 10.2 m | 15.6 % | 18 % | 0 |
| round 12 | none | told | 360 (144) | 0 (0) | 0 (0) | 15.0 m | 22.5 % | 76 % | 12 |
| round 12 | none | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.1 m | 23.3 % | 78 % | 13 |
| round 12 | wrong | today | 360 (144) | 100 (13) | 24709 (148) | 11.8 m | 11.8 % | 11 % | 43 |
| round 12 | wrong | told | 360 (144) | 976 (56) | 2580 (106) | 15.0 m | 13.2 % | 20 % | 18 |
| round 17 | kept | today | 360 (144) | 0 (0) | 16726 (155) | 9.2 m | 13.4 % | 13 % | 0 |
| round 17 | kept | told | 360 (144) | 0 (0) | 0 (0) | 15.0 m | 23.0 % | 76 % | 12 |
| round 17 | kept | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.0 m | 23.8 % | 78 % | 12 |
| round 17 | none | today | 360 (144) | 2568 (92) | 21811 (217) | 9.8 m | 16.1 % | 19 % | 0 |
| round 17 | none | told | 360 (144) | 0 (0) | 0 (0) | 15.0 m | 23.0 % | 76 % | 12 |
| round 17 | none | told 1 s late | 360 (144) | 0 (0) | 12 (12) | 15.0 m | 23.8 % | 78 % | 12 |
| round 17 | wrong | today | 360 (144) | 53 (11) | 17841 (143) | 11.8 m | 11.4 % | 5 % | 72 |
| round 17 | wrong | told | 360 (144) | 988 (56) | 2518 (106) | 15.0 m | 12.5 % | 10 % | 14 |

| # | Result on dev | |
|---|---|---|
| N0 | identical in all 60 flights | met |
| N1, N2 | 0 hazardous and 0 misleading in 1,440 told runs; today 5,085 and 93,309 in the same runs | met |
| N3 | 15.0 m | met |
| N4 | fault plus wrong match: 976 hazardous instead of 100 (round 12), 988 instead of 53 (round 17) | **missed** |
| N5 | 76 % (mark 80 %) | **missed** |

Reported 1 s late, there are 30 misleading outputs in 1,440 runs, one in each of 30 runs, none hazardous.

**Why N4 fails.** This try forgets everything at the loss. A wrong match that starts with the fault is then the first evidence of all, and nothing speaks against it once the odometry is back.
**What it threw away.** At the first moment of the loss the position is still known well. A match that suddenly lies 10 to 60 m off is recognisable right then, and can be remembered as a suspect.

**The gust flights stay unseen:** their replay was stopped before it had printed anything, so that they can still judge. The random flights were not run.

**Idea for the second and last try (marks N0 to N5 stay; to be written out here before its first run):** go on weighing matches during the loss, without ever trusting them; keep suspects beyond the loss; start anew only when no match has fitted for so long that the odometry's gap can no longer be bridged.

## Second and last try, written 22:49 UTC before its first run

**Where the first try lost trust (dev, matches kept, round 12):** after 5 s it is back nearly everywhere; after 30 s never again at garden_city, kelso_mixed and west_texas (0 of 1,946 moments). It ignored the matches during the loss, flew on by a guessed speed and left the 60 m in which the matcher looks.

**The change: during a loss matches steer the position, but count as proof of nothing.**
- *Level.* Grows as if there were no matches at all: position error (1 sigma) = v T after T seconds, v = 3 m/s + 0.5 m/s for every second (a turn or a push nobody measured; 0.5 m/s2 is 3 deg of tilt). At least 15 m. It stays that wide after the loss, until matches over fresh ground with odometry have been confirmed by the filter's usual rules.
- *Steering.* Only if the system was trusted when the loss began. A side calculation keeps the error of the steered position: the filter's own at the beginning, plus v times the time since the last match. A match within the usual gate moves the position; if that error is over 5 m, a second match within 10 s has to agree. Heading, scale and attitude are left alone.
- *Stories.* Rival stories live on through the loss. A match that jumps away, or contradicts the accepted story while the gap is still bridged (v times the time since the last match under 6 m), becomes a suspect and stays one after the loss. The accepted story is dropped when the gap is longer; its count of ground stays. No story takes over during a loss.
- Everything else as in the first try: strips off for 400 m, copies, creep and memory test start anew, confirmation starts anew.

**Marks N0 to N5 as they stand.** Order: dev; if all are met there, once the 144 gust flights (two of them were in the smoke test of the first try) and the 163 random flights. One missed: closed, and the owner decides whether the first or second form is worth having all the same.
**Known limits beforehand:** a wrong match that begins late in a long loss, when the gate has become wide, can steer the position and then be confirmed; reported 1 s late, a frozen odometry makes the right matches of that second look like suspects.

### Dev, 22:53 UTC: N0 to N5 met

dev: 60 flights. N0, identical without a fault: True. Runs not settled: 0

| System | Matches | Filter | Runs (trusted before) | Hazardous outputs (runs) | Misleading (runs) | Lowest level without odometry | Trusted, all | From 60 s after, share of no fault | Seconds until trusted, median |
|---|---|---|---|---|---|---|---|---|---|
| round 12 | kept | today | 360 (144) | 4 (2) | 26056 (142) | 10.1 m | 13.3 % | 14 % | 0 |
| round 12 | kept | told | 360 (144) | 0 (0) | 0 (0) | 15.6 m | 25.4 % | 90 % | 12 |
| round 12 | kept | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.6 m | 24.7 % | 83 % | 12 |
| round 12 | none | today | 360 (144) | 2513 (88) | 28716 (192) | 10.2 m | 15.6 % | 18 % | 0 |
| round 12 | none | told | 360 (144) | 0 (0) | 0 (0) | 15.6 m | 22.6 % | 76 % | 12 |
| round 12 | none | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.7 m | 23.3 % | 78 % | 13 |
| round 12 | wrong | today | 360 (144) | 100 (13) | 24709 (148) | 11.8 m | 11.8 % | 11 % | 43 |
| round 12 | wrong | told | 360 (144) | 26 (2) | 282 (12) | 22.8 m | 18.8 % | 71 % | 38 |
| round 17 | kept | today | 360 (144) | 0 (0) | 16726 (155) | 9.2 m | 13.4 % | 13 % | 0 |
| round 17 | kept | told | 360 (144) | 0 (0) | 0 (0) | 15.5 m | 25.9 % | 89 % | 12 |
| round 17 | kept | told 1 s late | 360 (144) | 0 (0) | 6 (6) | 15.4 m | 25.1 % | 82 % | 12 |
| round 17 | none | today | 360 (144) | 2568 (92) | 21811 (217) | 9.8 m | 16.1 % | 19 % | 0 |
| round 17 | none | told | 360 (144) | 0 (0) | 0 (0) | 15.5 m | 23.0 % | 76 % | 12 |
| round 17 | none | told 1 s late | 360 (144) | 0 (0) | 12 (12) | 15.5 m | 23.8 % | 78 % | 12 |
| round 17 | wrong | today | 360 (144) | 53 (11) | 17841 (143) | 11.8 m | 11.4 % | 5 % | 72 |
| round 17 | wrong | told | 360 (144) | 26 (2) | 188 (8) | 22.8 m | 12.8 % | 23 % | 84 |

The code is the one committed before the run (ff4cdb9), run once. Now the gust flights and the random flights, once each.

### Gust flights and random flights, once each, 23:25 UTC: N4 missed on the gust flights. Closed

gusts: 144 flights. N0, identical without a fault: True. Runs not settled: 0

| System | Matches | Filter | Runs (trusted before) | Hazardous outputs (runs) | Misleading (runs) | Lowest level without odometry | Trusted, all | From 60 s after, share of no fault | Seconds until trusted, median |
|---|---|---|---|---|---|---|---|---|---|
| round 12 | kept | today | 864 (252) | 735 (34) | 51418 (326) | 8.8 m | 13.6 % | 48 % | 0 |
| round 12 | kept | told | 864 (252) | 0 (0) | 0 (0) | 15.1 m | 17.1 % | 83 % | 32 |
| round 12 | kept | told 1 s late | 864 (252) | 0 (0) | 9 (9) | 15.0 m | 17.1 % | 83 % | 33 |
| round 12 | none | today | 864 (252) | 3859 (150) | 58809 (421) | 9.1 m | 13.4 % | 43 % | 0 |
| round 12 | none | told | 864 (252) | 0 (0) | 0 (0) | 15.1 m | 16.8 % | 82 % | 34 |
| round 12 | none | told 1 s late | 864 (252) | 0 (0) | 12 (12) | 15.1 m | 16.9 % | 83 % | 34 |
| round 12 | wrong | today | 864 (252) | 144 (12) | 47396 (269) | 10.2 m | 11.1 % | 37 % | 82 |
| round 12 | wrong | told | 864 (252) | 180 (14) | 552 (18) | 17.2 m | 14.8 % | 72 % | 56 |
| round 17 | kept | today | 864 (246) | 721 (33) | 49687 (317) | 8.8 m | 12.7 % | 40 % | 0 |
| round 17 | kept | told | 864 (246) | 0 (0) | 0 (0) | 15.1 m | 17.0 % | 83 % | 32 |
| round 17 | kept | told 1 s late | 864 (246) | 0 (0) | 9 (9) | 15.0 m | 17.0 % | 83 % | 33 |
| round 17 | none | today | 864 (246) | 3748 (145) | 58634 (420) | 9.1 m | 12.7 % | 37 % | 0 |
| round 17 | none | told | 864 (246) | 0 (0) | 0 (0) | 15.1 m | 16.7 % | 82 % | 33 |
| round 17 | none | told 1 s late | 864 (246) | 0 (0) | 12 (12) | 15.1 m | 16.8 % | 83 % | 34 |
| round 17 | wrong | today | 864 (246) | 49 (7) | 46255 (260) | 10.2 m | 9.6 % | 24 % | 130 |
| round 17 | wrong | told | 864 (246) | 180 (14) | 430 (18) | 17.2 m | 12.4 % | 51 % | 120 |

random: 163 flights. N0, identical without a fault: True. Runs not settled: 0

| System | Matches | Filter | Runs (trusted before) | Hazardous outputs (runs) | Misleading (runs) | Lowest level without odometry | Trusted, all | From 60 s after, share of no fault | Seconds until trusted, median |
|---|---|---|---|---|---|---|---|---|---|
| round 12 | kept | today | 978 (414) | 320 (30) | 78773 (508) | 7.7 m | 13.3 % | 14 % | 0 |
| round 12 | kept | told | 978 (414) | 0 (0) | 0 (0) | 15.0 m | 26.2 % | 89 % | 14 |
| round 12 | kept | told 1 s late | 978 (414) | 0 (0) | 24 (21) | 15.0 m | 25.3 % | 84 % | 14 |
| round 12 | none | today | 978 (414) | 7552 (286) | 87343 (635) | 7.7 m | 16.0 % | 20 % | 0 |
| round 12 | none | told | 978 (414) | 0 (0) | 0 (0) | 15.0 m | 23.8 % | 80 % | 14 |
| round 12 | none | told 1 s late | 978 (414) | 12 (12) | 63 (57) | 15.0 m | 24.7 % | 84 % | 14 |
| round 12 | wrong | today | 978 (414) | 273 (26) | 73768 (459) | 8.2 m | 11.4 % | 13 % | 58 |
| round 12 | wrong | told | 978 (414) | 26 (4) | 316 (14) | 15.0 m | 19.4 % | 73 % | 37 |
| round 17 | kept | today | 978 (438) | 55 (20) | 36710 (504) | 7.7 m | 13.1 % | 12 % | 0 |
| round 17 | kept | told | 978 (438) | 0 (0) | 0 (0) | 15.0 m | 26.8 % | 89 % | 13 |
| round 17 | kept | told 1 s late | 978 (438) | 0 (0) | 21 (18) | 15.0 m | 26.0 % | 85 % | 13 |
| round 17 | none | today | 978 (438) | 7705 (300) | 47676 (671) | 7.7 m | 16.2 % | 19 % | 0 |
| round 17 | none | told | 978 (438) | 0 (0) | 0 (0) | 15.0 m | 24.4 % | 80 % | 14 |
| round 17 | none | told 1 s late | 978 (438) | 12 (12) | 72 (66) | 15.0 m | 25.4 % | 84 % | 14 |
| round 17 | wrong | today | 978 (438) | 163 (21) | 42974 (458) | 8.2 m | 10.7 % | 6 % | 93 |
| round 17 | wrong | told | 978 (438) | 26 (4) | 204 (10) | 15.0 m | 12.6 % | 23 % | 82 |

| # | Dev, 60 flights | Gusts, 144 flights | Random, 163 flights |
|---|---|---|---|
| N0 | identical | identical | identical |
| N1, N2 told, no wrong match | 0 / 0 | 0 / 0 | 0 / 0 |
| hazardous today in the same runs, round 12 / 17 | 2,517 / 2,568 | 4,594 / 4,469 | 7,872 / 7,760 |
| N3 lowest level | 15.5 m | 15.1 m | 15.0 m |
| N4 fault plus wrong match, hazardous told against today, round 12 | 26 / 100 | **180 / 144, missed** | 26 / 273 |
| N4, round 17 | 26 / 53 | **180 / 49, missed** | 26 / 163 |
| N5 from 60 s after | 90, 89 % | 83, 83 % | 89, 89 % |

**Verdict by the rule written beforehand: one mark missed, so not adopted; no third try. Whether this form is worth having all the same is the owner's decision.**
For it: without a wrong match at the same moment 14,983 hazardous outputs of round 12 become 0 in 4,404 runs, and later trust is won back (from 60 s after the fault 83 to 90 % instead of 13 to 48 %). It changes nothing as long as no loss is reported.
Against it: when the odometry fails for 5 or 10 s and a wrong match begins at the same moment and stays for 30 s, 14 of 864 runs in gusts were hazardous (180 outputs) instead of 12 (144); after a loss of 30 s none. Round 17 stands better today in this case (7 runs, 49 outputs).
Reported 1 s late, the random flights have 12 hazardous outputs in 12 of 1,956 runs (one each): the report has to come within a second, or that second is a gap.

## More evidence for the owner's decision, not a third try (written 2026-12-25, 03:01 UTC, before the run)

Sub-session A has flown 144 further gust flights over 24 random US sites (`swarm/wave3-weather` 7add6e6). The second try, unchanged (`nav_system_lost12.py`, `nav_system_lost17.py`), is replayed on them once with the same faults as before (`lost_score.py wave`). The verdict above stays: closed, N4 missed. What this can add: whether the disadvantage when a wrong match begins together with the fault in gusts (180 against 144 on Veraval) shows on other ground too. Reported as it comes out, both ways.

### Result, 2026-12-25, 03:25 UTC (`wave.json`): on this ground the disadvantage does not show

144 gust flights over 24 US sites, 864 runs per line of the table, both systems identical to today without a fault.

| | Told of the loss, hazardous outputs (runs) | Today | 
|---|---|---|
| No wrong match, round 12 and 17 | **0** in 3,456 runs, 0 misleading | 5,827 in 240 of 1,728 runs (round 12) |
| Wrong match beginning with the fault, round 12 | **30 (2)** | 191 (18) |
| the same, round 17 | **30 (2)** | 130 (16) |
| Reported 1 s late, round 12 | 6 (6) of 1,728 runs | - |

Trust from 60 s after the fault on, against the flight without a fault (round 12, no wrong match): 91 % instead of 49 %.
**For the decision:** the only case in which the input was worse than today is Veraval in gusts (180 against 144). On the 144 flights here it is 30 against 191, on dev 26 against 100, on the random flights 26 against 273. The mark stays missed.

## Decision of the owner, 2026-12-25, 04:25 UTC: "Yes, use the fix"

Given in the owner's Duet chat after the question whether this input should go into the version in use, told that it met five of six marks and that with a wrong match starting at the same moment the results are mixed. Put in 2026-12-25, 06:07 UTC: `nav_system.py` (round 12) and the live filter `px4/online.py`. The exam's champion (round 17) and the iDEX version (76eaa82) stay as they are.
**The missed mark stays beside it: N4.** Odometry lost and a wrong match beginning at the same moment: Veraval in gusts 180 hazardous outputs with the input, 144 without; other sites in gusts 30 against 191, dev 26 against 100.
**Checked after putting it in:** `px4/test_online.py`: 240 flights, of them 180 with a loss, 83,080 frames, live filter and batch filter bit-identical; 6,180 frames without odometry, 0 trusted. The search centre during a loss equals the filter's own position (2,428 frames, 0 m difference). `test_lock`, `test_estimator`, `test_anchors`, `test_drift`, `round17.py` pass. `lost.bridge` now works one frame at a time and leaves the odometry untouched until the first loss; before, it added up the steps anew (rounding only).
**Still to do:** flights in PX4 with their own marks; rounds 14 to 18 live refuse a reported loss (only the batch form of round 17 knows it).
