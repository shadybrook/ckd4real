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
