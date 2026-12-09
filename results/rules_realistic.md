### rules_realistic

| setting | new | old | ctrl | 1st write | fid | fid seen | accepted | capture |
|---|---|---|---|---|---|---|---|---|
| plan: oracle orth rule lr 0.5, oracle gate [realistic] | 0.34 ± 0.05 | 1.00 | 0.00 | 0.35 | 0.80 | 0.86 | 1.00 | 0.02 |
| oracle orth rule lr 0.2, oracle gate [realistic] | 0.66 ± 0.05 | 1.00 | 0.00 | 0.64 | 0.80 | 0.86 | 1.00 | 0.03 |
| oracle orth rule lr 0.2, observed gate [realistic] | 0.67 ± 0.05 | 1.00 | 0.00 | 0.65 | 0.80 | 0.86 | 1.00 | 0.03 |
| local delta lr 0.1, observed gate [realistic] | 0.89 ± 0.03 | 0.96 | 0.00 | 0.88 | 0.86 | 0.89 | 1.00 | 0.08 |
| local delta lr 0.05, observed gate [realistic] | 0.23 ± 0.04 | 1.00 | 0.00 | 0.23 | 0.84 | 0.88 | 1.00 | 0.01 |
| local delta + replay 2, observed gate [realistic] | 0.74 ± 0.04 | 0.98 | 0.01 | 0.72 | 0.86 | 0.89 | 1.00 | 0.03 |
| local delta + replay 5, observed gate [realistic] | 0.50 ± 0.05 | 0.99 | 0.00 | 0.55 | 0.85 | 0.89 | 1.00 | 0.01 |
| hebbian, observed gate [realistic] | 0.57 ± 0.05 | 0.65 | 0.00 | 0.56 | 0.87 | 0.90 | 1.00 | 0.46 |
| local delta, always on (no gate) [realistic] | 1.00 ± 0.00 | 0.89 | 0.00 | 1.00 | 0.89 | 0.90 | 1.00 | 0.16 |

The same ladder through the realistic loop (noise, delay, blanking, residual artifact).

100 trials per setting, seed 2026.
