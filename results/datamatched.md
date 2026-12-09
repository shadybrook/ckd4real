### datamatched

| setting | new | old | ctrl | 1st write | fid | fid seen | accepted | capture |
|---|---|---|---|---|---|---|---|---|
| 64 elec, smooth weight 1.0 | 0.74 ± 0.04 | 0.98 | 0.01 | 0.72 | 0.86 | 0.89 | 1.00 | 0.03 |
| 64 elec, smooth weight 0.9 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.58 | 0.77 | 0.96 | 0.00 |
| 64 elec, smooth weight 0.7 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.36 | 0.63 | 0.79 | 0.00 |
| 64 elec, smooth weight 0.5 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.23 | 0.50 | 0.55 | 0.00 |
| 64 elec, smooth weight 0.3 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.12 | 0.33 | 0.24 | 0.00 |
| 256 elec, smooth weight 1.0 | 1.00 ± 0.00 | 0.97 | 0.00 | 1.00 | 0.92 | 0.89 | 1.00 | 0.05 |
| 256 elec, smooth weight 0.9 | 0.01 ± 0.01 | 1.00 | 0.00 | 0.01 | 0.69 | 0.76 | 0.99 | 0.00 |
| 256 elec, smooth weight 0.7 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.49 | 0.60 | 0.82 | 0.00 |
| 256 elec, smooth weight 0.5 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.38 | 0.46 | 0.44 | 0.00 |
| 256 elec, smooth weight 0.3 | 0.00 ± 0.00 | 1.00 | 0.00 | 0.00 | 0.31 | 0.33 | 0.09 | 0.00 |

Best recipe when memories are only as locally correlated as real MTL tuning.

    Neighbour (same-electrode) tuning correlation per weight: 1.0 -> 0.91 (the original
    simulation), 0.9 -> 0.60, 0.7 -> 0.34 (real category-selective pairs on one wire,
    about 0.30), 0.5 -> 0.16, 0.3 -> 0.05 (real pairs overall, about 0.04).

100 trials per setting, seed 2026.
