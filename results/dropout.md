### dropout

| setting | new | old | ctrl | 1st write | fid | fid seen | accepted | capture |
|---|---|---|---|---|---|---|---|---|
| 0% of 64 electrodes dead | 0.60 ± 0.05 | 1.00 | 0.00 | 0.60 | 0.88 | 0.97 | 1.00 | 0.04 |
| 25% of 64 electrodes dead | 0.17 ± 0.04 | 1.00 | 0.00 | 0.19 | 0.84 | 0.96 | 1.00 | 0.01 |
| 50% of 64 electrodes dead | 0.05 ± 0.02 | 1.00 | 0.00 | 0.05 | 0.77 | 0.96 | 1.00 | 0.00 |
| 75% of 64 electrodes dead | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.61 | 0.95 | 0.96 | 0.00 |

Remove electrodes at random (both read and stimulate).

100 trials per setting, seed 2026.
