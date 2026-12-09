### sequential

| setting | new | old | 1st write | fid | fid seen | accepted | capture |
|---|---|---|---|---|---|---|---|
| plan rule, 1 writes | 0.60 ± 0.05 | 1.00 | 0.60 | 0.88 | 0.97 | 1.00 | 0.04 |
| local+replay, 1 writes | 0.98 ± 0.01 | 0.98 | 0.97 | 0.91 | 0.97 | 1.00 | 0.05 |
| plan rule, 3 writes | 0.63 ± 0.03 | 1.00 | 0.64 | 0.88 | 0.97 | 1.00 | 0.04 |
| local+replay, 3 writes | 0.65 ± 0.02 | 0.92 | 0.33 | 0.91 | 0.97 | 1.00 | 0.04 |
| plan rule, 6 writes | 0.57 ± 0.02 | 0.99 | 0.40 | 0.88 | 0.97 | 1.00 | 0.03 |
| local+replay, 6 writes | 0.40 ± 0.02 | 0.86 | 0.05 | 0.91 | 0.97 | 1.00 | 0.04 |

Write several new memories one after another.

100 trials per setting, seed 2026.
