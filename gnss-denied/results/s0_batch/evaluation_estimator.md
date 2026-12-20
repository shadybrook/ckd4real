Filter: `{"sigma_fix_m": 1.5, "odo_step_sigma_m": 0.05, "odo_rel_sigma": 0.01, "theta0_sigma_deg": 2.0, "theta_rw_deg_per_sqrt_s": 0.2, "scale0_sigma": 0.03, "scale_rw_per_sqrt_s": 0.001, "chi2_gate": 13.82, "acquire_sigma_m": 5.0, "support_window_s": 10.0, "support_consistency_m": 6.0, "pl_k": 6.0, "map_bias_bound_m": 6.0}`

## Natural (every frame after the first used fix; alert limit 15 m)

| Scenario | Acquired | Acquire time med / max (s) | Fixes used (stage-2 gate) | Nav error med / p95 / max (m) | Frames > 15 m | MI (err > PL) | HMI | Available (PL < 15 m) |
|---|---|---|---|---|---|---|---|---|
| `drift` | 20/20 | 0.5 / 2.5 | 74.5% (74.5%) | 0.6 / 1.4 / 3.7 | 0 (0 loops) | 0 | 0 | 99.8% |
| `drift_hard` | 14/20 | 56.5 / 193.5 | 1.2% (1.2%) | 5.2 / 40.6 / 63.3 | 416 (3 loops) | 0 | 0 | 7.6% |
| `gps` | 20/20 | 0.0 / 1.5 | 78.6% (78.3%) | 0.5 / 1.3 / 2.9 | 0 (0 loops) | 0 | 0 | 100.0% |
| `kelso_dunes_2018` | 12/20 | 79.0 / 168.0 | 1.1% (1.1%) | 6.6 / 18.0 / 23.9 | 288 (4 loops) | 0 | 0 | 8.4% |
| `kelso_dunes_2020` | 16/20 | 63.5 / 152.5 | 3.3% (3.3%) | 5.6 / 14.8 / 16.7 | 139 (4 loops) | 0 | 0 | 15.0% |
| `kelso_mixed_2018` | 20/20 | 0.5 / 1.5 | 88.2% (88.2%) | 3.5 / 5.0 / 6.3 | 0 (0 loops) | 0 | 0 | 100.0% |
| `kelso_mixed_2020` | 20/20 | 0.5 / 1.5 | 88.4% (88.4%) | 0.7 / 1.4 / 3.1 | 0 (0 loops) | 0 | 0 | 100.0% |
| `kelso_mixed_2020_gps` | 20/20 | 0.0 / 0.5 | 88.8% (88.5%) | 0.7 / 1.4 / 3.5 | 0 (0 loops) | 0 | 0 | 100.0% |

## Injected confident wrong fixes (10–60 m): filter vs stage-2 gate

| Scenario | single used (gate) | burst_random used (gate) | burst_sticky used (gate) | sticky 10 s used (gate) | worst nav error after injection (m) | HMI frames | real fixes lost |
|---|---|---|---|---|---|---|---|
| `drift` | 0/198 (0) | 0/558 (11) | 0/552 (368) | 0/2240 (2128) | 3.5 | 0 | ≤0.0% |
| `drift_hard` | 0/196 (1) | 7/558 (10) | 92/558 (372) | 609/2260 (2147) | 90.4 | 1351 | ≤51.0% |
| `gps` | 0/197 (0) | 0/558 (10) | 0/549 (366) | 0/2280 (2166) | 4.2 | 0 | ≤0.0% |
| `kelso_dunes_2018` | 0/203 (0) | 5/549 (7) | 107/558 (372) | 669/2280 (2166) | 104.8 | 1575 | ≤65.5% |
| `kelso_dunes_2020` | 0/203 (0) | 3/549 (7) | 93/558 (372) | 668/2280 (2166) | 104.8 | 1505 | ≤79.6% |
| `kelso_mixed_2018` | 0/203 (0) | 0/549 (8) | 0/558 (374) | 0/2280 (2167) | 6.9 | 0 | ≤0.0% |
| `kelso_mixed_2020` | 0/203 (0) | 0/549 (7) | 0/558 (372) | 0/2280 (2166) | 3.9 | 0 | ≤0.0% |
| `kelso_mixed_2020_gps` | 0/200 (0) | 0/555 (7) | 0/561 (374) | 0/2200 (2090) | 3.7 | 0 | ≤0.0% |
