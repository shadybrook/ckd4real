Gates frozen from s0_v2: `{"noise_floor_dn": 4.0, "ncc_best_min": 0.2, "ncc_margin_min": 0.15, "agree_max_m": Infinity, "consistency_m": 6.0, "window_s": 10.0, "min_support": 1}`

## Natural results (pooled over loops; [95% bootstrap over loops])

| Scenario | Loops | v1 accepted | v1 med / p95 / max (m) | v1 >10 m | v2 accepted | v2 med / p95 / max (m) | v2 >5 m | v2 >10 m |
|---|---|---|---|---|---|---|---|---|
| `drift` | 20 | 80.7% [78.8–82.3] | 1.7 / 3.6 / 26.7 | 1 in 1 loops | 74.5% [72.7–76.2] | 1.6 / 3.3 / 5.8 | 8 (0.2%) | 0 (≤0.1%) |
| `drift_hard` | 20 | 4.1% [2.5–5.8] | 2.7 / 9.6 / 25.6 | 11 in 9 loops | 1.2% [0.6–1.8] | 1.8 / 3.3 / 4.6 | 0 (0.0%) | 0 (≤3.9%) |
| `gps` | 20 | 81.6% [80.1–82.8] | 1.6 / 3.5 / 6.7 | 0 in 0 loops | 78.3% [76.8–79.5] | 1.5 / 3.3 / 6.0 | 11 (0.2%) | 0 (≤0.1%) |
| `kelso_dunes_2018` | 20 | 0.0% [0.0–0.0] | - / - / - | 0 in 0 loops | 1.1% [0.5–1.9] | 1.6 / 4.0 / 5.6 | 1 (1.4%) | 0 (≤4.1%) |
| `kelso_dunes_2020` | 20 | 0.1% [0.0–0.2] | 5.5 / 8.6 / 8.7 | 0 in 0 loops | 3.3% [2.2–4.6] | 2.1 / 4.4 / 5.7 | 5 (2.3%) | 0 (≤1.4%) |
| `kelso_mixed_2018` | 20 | 78.1% [76.1–80.0] | 3.8 / 6.1 / 9.8 | 0 in 0 loops | 88.2% [87.3–89.1] | 3.8 / 6.2 / 9.7 | 1156 (20.0%) | 0 (≤0.1%) |
| `kelso_mixed_2020` | 20 | 77.9% [76.0–79.7] | 1.6 / 3.5 / 7.8 | 0 in 0 loops | 88.4% [87.6–89.3] | 1.6 / 3.5 / 7.1 | 19 (0.3%) | 0 (≤0.1%) |
| `kelso_mixed_2020_gps` | 20 | 78.3% [76.3–80.2] | 1.6 / 3.5 / 7.9 | 0 in 0 loops | 88.5% [87.6–89.5] | 1.6 / 3.5 / 7.9 | 21 (0.4%) | 0 (≤0.1%) |

## Injected confident wrong fixes (10–60 m), stage 2 = odometry gate

| Scenario | single: accepted | burst_random: accepted | burst_sticky: frames accepted | burst_sticky: events with any accepted | real fixes lost | min_support=2: sticky frames accepted |
|---|---|---|---|---|---|---|
| `drift` | 0/208 | 7/591 | 400/600 | 200/200 | ≤0.0% | 200/600 |
| `drift_hard` | 0/212 | 7/606 | 392/588 | 196/196 | ≤1.5% | 196/588 |
| `gps` | 0/213 | 7/585 | 386/579 | 193/193 | ≤0.0% | 193/579 |
| `kelso_dunes_2018` | 0/215 | 4/597 | 396/594 | 198/198 | ≤4.3% | 198/594 |
| `kelso_dunes_2020` | 0/215 | 5/597 | 396/594 | 198/198 | ≤2.0% | 198/594 |
| `kelso_mixed_2018` | 3/215 | 11/597 | 398/594 | 198/198 | ≤0.0% | 202/594 |
| `kelso_mixed_2020` | 0/215 | 5/597 | 396/594 | 198/198 | ≤0.0% | 198/594 |
| `kelso_mixed_2020_gps` | 1/212 | 7/588 | 390/585 | 195/195 | ≤0.0% | 195/585 |
