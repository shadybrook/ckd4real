# Closed-loop flights that are invalid (part 2)

A flight with a frame gap over 2.5 s, or an error outcome, is invalid. It is moved to `results/closed_loop/random_sites_lock/invalid/` and the site is flown again.

| batch | workers | site | largest gap, s (simulator time) | outcome |
|---|---|---|---|---|
| 1 | 4 | r001 | 127.0 | flown |
| 1 | 4 | r011 | 48.9 | flown |
| 1 | 4 | r032 | 126.4 | stopped: over 100 m from the commanded point |
| 1 | 4 | r093 | 56.6 | stopped: over 100 m from the commanded point |
| 1 | 4 | r115 | 48.4 | flown |
| 1 | 4 | r119 | 56.6 | flown |
| 1 | 4 | r142 | 126.0 | stopped: over 100 m from the commanded point |
| 1 | 4 | r153 | 126.6 | stopped: over 100 m from the commanded point |
| 1 | 4 | r170 | 48.4 | flown |
| 4 | 3 | r003 | 465.2 | flown |
| 4 | 3 | r028 | 302.0 | flown |
| 4 | 3 | r047 | 9.9 | flown |
| 4 | 3 | r052 | 464.2 | stopped: over 100 m from the commanded point |
| 4 | 3 | r063 | 126.6 | flown |
| 4 | 3 | r079 | 302.6 | error: ValueError: camera is below the highest terrain; S0 assumes it flies above it |
| 4 | 3 | r081 | 301.8 | stopped: over 100 m from the commanded point |
| 4 | 3 | r092 | 9.3 | flown |
| 4 | 3 | r131 | 111.8 | stopped: over 100 m from the commanded point |
| 4 | 3 | r133 | 112.2 | stopped: over 100 m from the commanded point |
| 4 | 3 | r136 | 464.1 | stopped: over 100 m from the commanded point |
| 4 | 3 | r174 | 80.6 | flown |
| 4 | 3 | r181 | 126.6 | flown |
| 4 | 3 | r190 | 126.6 | flown |

## Cause (2026-12-25, 00:40 UTC)

Batch 4 gave 0 valid flights of 14. A separate process that only sleeps saw no pause during it, so the earlier idea that the whole machine paused is not supported. In batch 4 the filter's median processing time per frame was about 0.10 s, against about 0.065 s in the batches with few or no invalid flights: the machine was slower. The likely mechanism, not reproduced: PX4 at 4x speed sends messages faster than the flight script can handle them, so it stops taking frames for a while. No invalid flight had a hazardous or misleading output. From batch 5 on: 2 workers.
