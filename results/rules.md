### rules

| setting | new | old | ctrl | 1st write | fid | fid seen | accepted | capture |
|---|---|---|---|---|---|---|---|---|
| plan: oracle orth rule lr 0.5, oracle gate | 0.60 ± 0.05 | 1.00 | 0.00 | 0.60 | 0.88 | 0.97 | 1.00 | 0.04 |
| oracle orth rule lr 0.2, oracle gate | 0.95 ± 0.02 | 1.00 | 0.00 | 0.94 | 0.88 | 0.97 | 1.00 | 0.05 |
| oracle orth rule lr 0.2, observed gate | 0.95 ± 0.02 | 1.00 | 0.00 | 0.94 | 0.88 | 0.97 | 1.00 | 0.05 |
| local delta lr 0.1, observed gate | 0.99 ± 0.01 | 0.96 | 0.00 | 0.99 | 0.91 | 0.97 | 1.00 | 0.09 |
| local delta lr 0.05, observed gate | 0.71 ± 0.05 | 1.00 | 0.00 | 0.69 | 0.90 | 0.97 | 1.00 | 0.01 |
| local delta + replay 2, observed gate | 0.98 ± 0.01 | 0.98 | 0.01 | 0.97 | 0.91 | 0.97 | 1.00 | 0.05 |
| local delta + replay 5, observed gate | 0.94 ± 0.02 | 0.98 | 0.00 | 0.94 | 0.91 | 0.97 | 1.00 | 0.02 |
| hebbian, observed gate | 0.89 ± 0.03 | 0.63 | 0.00 | 0.90 | 0.91 | 0.97 | 1.00 | 0.74 |
| local delta, always on (no gate) | 0.99 ± 0.01 | 0.89 | 0.00 | 0.99 | 0.92 | 0.97 | 1.00 | 0.15 |

Ladder from the plan's oracle write rule to synapse-local plasticity, ideal loop.

100 trials per setting, seed 2026.
