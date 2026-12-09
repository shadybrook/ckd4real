### verify

400 writes of random strength (2-24 pairings, 30% wrong-pattern writes), realistic loop, 64 electrodes. Success rate 0.28.

| readout | AUC for predicting true recall | best threshold | accuracy at it | threshold for 95% precision | mean score: success / failure |
|---|---|---|---|---|---|
| electrode average, during write (v2 gate) | 0.69 | 0.93 | 0.72 | 0.95 | 0.90 / 0.88 |
| probe, electrode average | 0.98 | 0.95 | 0.93 | 0.97 | 0.97 / 0.71 |
| probe, 1 sorted unit(s) per electrode | 0.95 | 0.79 | 0.89 | 0.87 | 0.85 / 0.53 |
| probe, 2 sorted unit(s) per electrode | 0.97 | 0.78 | 0.93 | 0.87 | 0.86 / 0.54 |
| probe, 4 sorted unit(s) per electrode | 0.97 | 0.82 | 0.92 | 0.89 | 0.85 / 0.54 |
| probe, every neuron (oracle ceiling) | 0.99 | 0.89 | 0.97 | 0.90 | 0.94 / 0.61 |

Always answering the majority class would score 0.72.
