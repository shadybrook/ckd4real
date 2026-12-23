Review of Chintan’s GNSS-denied navigation sessions as they stood when the usage limit stopped them (about 19:33 to 19:49 UTC, Dec 22, 2026). Read-only: no session was messaged, restarted or changed. Written Dec 22, 22:30 UTC. Same content as gnss/test-run-review.md in the project files.

## The short answer

No run produced a natural dangerous error. The one real safety hole is still **wrong matches that stay stuck for 30 to 60 seconds**: they fool the current system wherever good fixes are rare. The most promising fix for it (a filter that tracks several possible positions) was half built when the limit hit, and its code is not on GitHub yet.

**Do first when the limit resets:**

1. Push the two unfinished agents’ work to GitHub (minutes, prevents loss).
2. Finish the multi-position filter and close its one new weak spot, then score it on the locked exam.
3. Find out why PX4 is not following our fixes in the closed loop (S1), and make the S1 test able to fail.
4. Fix the swarm hang and fly the remaining 162 random sites.
5. Score sequence matching (small availability gain) on the locked exam.

The “two problems” from the morning note (after the 150-loop run) are **already fixed**: both were handled in round 1 on Dec 22, so they are not on this list.

## Sources read

| Source | What I read |
| --- | --- |
| Main session “GNSS-denied drone board design” | Its turn-end reports from 18:41 to 19:05 UTC, and the last tool output of its two running agents (to 19:35) |
| “S1 closed loop” session | Its own messages to 19:35 UTC, and its branch s1/closed-loop |
| “Swarm wave 1, shard 0 to 7” sessions | Shards 0 and 2 in full; all 8 shards’ pushed results on branches swarm/wave1-0 to -7 (38 site files) |
| GitHub shadybrook/ckd4real, branch gnss-denied | README (rounds 1 to 7), locked exam score files, commit log |

Not read: the main session’s turns before 18:41 UTC beyond its commit messages and README (the transcript is very long), and anything only on the stopped machines’ disks.

## What each run found

### The 150-loop exam (25 sites x 6 loops, finished Dec 21, 21:53 UTC)

- **Natural flight:** 0 dangerous outputs (HMI) in 51,925. As the credibility agent pointed out, outputs within a flight are not independent, so this shows fewer than 2 in 100 flights fail, not the 1-in-10,000 target.
- **The two problems it found** (fixed Dec 22, round 1):
  1. The 80 m ground patch did not fit the camera frame near 45 degree headings (70 to 73% of those frames lost). Fixed by a smaller-patch fallback: +2.4 points availability.
  2. west\_virginia gave 130 misleading outputs (error above the stated bound). Fixed by adaptive fix noise: 130 down to 1. Promoted after you amended the promotion rule.

### Rounds 2 to 7 (Dec 22, all on the locked exam)

Map certification, refusing uncertified maps, a second matcher, a realistic persistent attitude error (which corrected the earlier “0 hazards” claim), terrain releveling, then conflict memory and doubt. Current champion: fused+relevel+attitude+conflict+skeptic+mapcert+refuse+confirm80.

| Current champion, round 7 exam | Dev | Test |
| --- | --- | --- |
| Mean class availability | 31.0% | 38.0% |
| Natural HMI / MI | 0 / 0 | 0 / 0 |
| Injected HMI, single / 10 s / 30 s / 60 s | 0 / 21 / 410 / 1,127 | sum 1,120 |

- **Still open (pinned in the tests as known limits):** a wrong match that is the very first evidence the filter sees, and one that starts early and outweighs the good evidence 3 to 1.
- **Cost warning:** doubt passed the rule by 0.005 points; on test it costs 1.8 points, mostly white\_sands 56% to 44%. Safety fixes each may cost up to 1 point, so they add up.

### Swarm wave 1 (8 machines, random US sites)

Pushed results cover **38 of 200 sites, 152 flights, 49,182 outputs**. Shard 2 pushed only 1 site.

| Result | Value |
| --- | --- |
| Natural HMI / MI | **0 / 0** |
| Fixes that passed the front end and were really more than 10 m wrong | **0 of 24,073** |
| Worst error while healthy | 8.3 m (site r017), under the 15 m limit |
| Availability | 41.5% overall; 5 sites uncertified (0%), 6 more certified sites near 0% |
| Injected HMI, single / 10 s / 30 s / 60 s | 0 / 0 / 704 / 1,707 |

- **Where the hole is:** certified sites with under 35% availability gave 30 injected hazards per flight, against 8 per flight on better sites. About 75% of all injected hazards come from sparse ground.
- **New natural evidence:** with the exam’s 150 flights, about 300 flights now have zero natural failures, which bounds the per-flight failure rate below about 1% (rule of three). Still far from the 1e-4 target.
- **Bug:** swarm.py hangs after the first site, with every worker idle (seen on shards 0 and 2). Both shards worked around it by running one site per process (--limit 1). The other shards may have hit it too. Each shard only pushed at intervals, so flights done after the last push are on the stopped machines only.

### S1 closed loop (PX4 steering by our fixes)

- Built and committed (81254e2): conversions, an online filter that matches the exam bit for bit on 360 dev flights, and the one-frame chain, with tests. The loop closed on the first try.
- **Where it stopped:** all 4 pilot flights passed the 15 m hold check, **but so did the no-fix control**. So the test as set up cannot show our fixes steer the drone. PX4 also stayed 4 to 6 m away from our filter’s position, so it is either rejecting our fixes at its 3-sigma gate or giving them very little weight. It was about to read PX4’s EKF innovation log when the limit hit.
- **Leads from the project’s own PX4 notes:** PX4 uses max(eph, EKF2\_AGP0\_NOISE) as the fix sigma; over MAVLink it stamps fixes by arrival time, so our delay must be in EKF2\_AGP0\_DELAY. The required setup is EKF2\_AGP0\_MODE=1 with VIO velocity always fused. Any of these could explain the 4 to 6 m offset.

### The two method agents (stopped mid-work, dev only)

**Multi-position filter (“multi-hypothesis”, agent in gd-mht):**

- Dev, same flights: injected hazards 244 vs the champion’s 1,558, availability 40.9% vs 31.0%, natural 0 / 0.
- Held-out extra runs: 90 s wrong runs 160 vs 4,250; attitude-error variants 0 / 0 natural; a second seed 74 vs 1,912 (the agent itself called this drop suspicious).
- **New weak spot:** because it listens to weak matches, weak wrong runs that the champion ignores get through: 578 hazards (margin 0.04, 60 s) and 750 (margin 0.10, 60 s), and 237 when every second frame is wrong.
- Worst healthy error in one variant: 12.0 m, a near miss against the 15 m limit.
- Committed only in its local worktree (“work in progress, dev only”), not pushed.

**Sequence matching on sparse ground (agent in gd-seq):**

- Dev availability 31.0% up to 35.2%, injected hazards about the same (mean over 6 placements 1,638 vs 1,686, plus or minus 30), no sequence fix over 10 m (worst 7.4 m).
- An archive check found 46% of dune ground matches confidently in the wrong place, and blocks it.
- Changes not pushed.

### Other results from the main session’s agents

- **PX4 defaults are unsafe for us:** after rejecting a fix for 7 s, PX4 can jump onto it. Only dead-reckoning mode with odometry never followed a stuck 40 m wrong fix.
- **Market:** best public evidence is about 10 m typical and 26 m at 95% (Inertial Labs with Vantor). No vendor found publishing an error bound with a stated risk. Our 1 to 3 m is simulation only.
- **Credibility:** score per flight and per worst site, add faults that last to the end of the flight and slow drifts, and anchor everything to real flights.
- **Open decision for you:** the repository is public, including the results that describe its weak spots.

## Fixes ranked by impact

| Rank | Fix | Why this rank | Rough size |
| --- | --- | --- | --- |
| 1 | **Push gd-mht and gd-seq work to GitHub** | The best safety result so far lives only on a stopped machine | Minutes |
| 2 | **Finish the multi-position filter**: close the weak-match hole (cap how much weak evidence can move it, or require weak matches to agree with a strong one), recheck the second seed, then score on the locked exam | Attacks the only real hazard (stuck matches) and gains about 10 points availability | Half a day |
| 3 | **Diagnose PX4 fusion in S1** from the innovation log; check EKF2\_AGP0\_NOISE, EKF2\_AGP0\_DELAY and the gate; then make the no-fix control fail (longer flight, or real VIO drift) | Until then S1 can’t pass or fail meaningfully | A few hours |
| 4 | **Fix the swarm hang** (one process per site, or a fresh pool per site) and fly the remaining 162 wave-1 sites | More independent flights are the only way toward the 1e-4 claim | Fix is small; flying costs usage |
| 5 | **Score sequence matching** on the locked exam | About 4 points availability, safety neutral | An hour or two |
| 6 | The two pinned limits (first-evidence wrong match, early 3-to-1 match) | Recheck after rank 2: the multi-position filter may already cover them | After rank 2 |

**Usage note:** the sessions’ own message says the 5-hour limit resets at 11:30 PM UTC, which is 5:00 AM IST on Dec 23. The 8-machine swarm plus the closed-loop session used the allowance fast, so I’d run ranks 1 to 3 before restarting all 8 shards.

## Open questions

- How many flights did each shard finish after its last push? Only the stopped machines know.
- Why did the multi-position filter’s second seed drop from 1,912 to 74 hazards? The agent didn’t get to check.
- Did the main session hit any safety stop? Its records show one, with no detail.

## Review rounds

- **Round 1 (checked every finding against the records):** the morning note’s “two problems” turned out to be already fixed in round 1, so I moved them out of the fix list. I took the champion’s numbers from the README’s round 7 table, not the round 7 score file, which belongs to the previous champion.
- **Round 2 (looked for missed runs):** added shard 2’s hang (not only shard 0’s), the sequence matching agent, the swarm’s measured wrong-fix count (0 of 24,073), the split of injected hazards by sparse ground, the PX4 notes that point at the S1 offset, and the fact that both agents’ work is unpushed.
- **Round 3 (weak spots):** marked the two agents’ numbers as read from their tool output, not from files I could open, and listed the open questions above. This round found nothing new, so I stopped.

## Next experiments

Each one says what result would confirm the idea or rule it out, so the next round can start from here and feed its own result back into this list.

1. **Weak-evidence cap on the multi-position filter.** Rerun its weak wrong runs (margin 0.04 and 0.10, 60 s) with weak matches allowed to move a hypothesis only when a strong match agrees within 3 m.
   - *Confirms:* weak-run hazards fall below the champion’s level (the champion gives 0 here because it ignores weak matches) while dev availability stays above 38%.
   - *Rules out:* availability falls back to about 31%, meaning the gain came from the weak matches themselves. Then the filter needs another way to use them.
2. **Second-seed check on the multi-position filter.** Fly 3 more dev seeds and compare its injected hazards with the champion’s on each.
   - *Confirms:* it beats the champion by a similar factor (about 5x or more) on every seed.
   - *Rules out:* the factor swings widely between seeds, which would point to a lucky seed or a bug in how injections are placed.
3. **PX4 fusion probe in S1.** Read the EKF2 innovation log on one pilot flight, then repeat it with EKF2\_AGP0\_NOISE set to our own sigma and EKF2\_AGP0\_DELAY set to the measured processing delay.
   - *Confirms:* rejected fixes drop and PX4’s position moves to within 1 m of our filter’s.
   - *Rules out:* the offset stays at 4 to 6 m, which would point to a frame or time mismatch in the conversions instead.
4. **A no-fix control that fails.** Fly the S1 control with realistic VIO drift (3% scale, 2 degree heading) for the full 5 minutes.
   - *Confirms:* the control breaks the 15 m hold while the run with fixes keeps it, so S1 finally measures our system.
   - *Rules out:* both still pass, so the flight is too short or too gentle and needs a longer route.
5. **Swarm hang and the sparse-ground hazard.** Run swarm.py one site per process on the 162 unflown sites, and split the results by availability band.
   - *Confirms:* about 300 more flights with 0 natural failures, and sparse sites keep giving about 3x the injected hazards per flight. That makes sparse-ground stuck matches the standing target for every later round.
   - *Rules out:* a natural failure appears, which goes straight to the top of this list.
