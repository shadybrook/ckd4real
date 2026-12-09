### adaptive

Realistic loop, 64 electrodes, local delta rule. Adaptive writes pair 2 at a time, probe, and stop after two consecutive passes at the 95%-precision threshold from the verify experiment (at most 40 pairings).

| dead electrodes | procedure | new | old | mean pairings |
|---|---|---|---|---|
| 0% | fixed 20 pairings | 0.90 ± 0.03 | 0.96 | 20.0 |
| 0% | fixed 40 pairings | 0.99 ± 0.01 | 0.90 | 40.0 |
| 0% | stop when electrode-average probe passes | 0.97 ± 0.02 | 0.94 | 25.9 |
| 0% | stop when 2-unit probe passes | 0.96 ± 0.02 | 0.93 | 28.7 |
| 25% | fixed 20 pairings | 0.50 ± 0.05 | 0.94 | 20.0 |
| 25% | fixed 40 pairings | 0.73 ± 0.04 | 0.89 | 40.0 |
| 25% | stop when electrode-average probe passes | 0.55 ± 0.05 | 0.92 | 25.8 |
| 25% | stop when 2-unit probe passes | 0.67 ± 0.05 | 0.90 | 32.1 |

100 trials per setting, seed 2026.
