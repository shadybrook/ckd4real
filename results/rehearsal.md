### rehearsal

Realistic loop, 64 electrodes, 20 pairings per new memory, written one after another. Cells: mean recall of all written memories / first written / old memories.

| method | 1 writes | 3 writes | 6 writes | 10 writes |
|---|---|---|---|---|
| plan rule (oracle) | 0.34 / 0.35 / 1.00 | 0.31 / 0.24 / 1.00 | 0.28 / 0.21 / 0.99 | 0.27 / 0.14 / 0.91 |
| local, no protection | 0.89 / 0.88 / 0.96 | 0.67 / 0.46 / 0.82 | 0.47 / 0.12 / 0.66 | 0.36 / 0.04 / 0.53 |
| local + spontaneous replay 2 | 0.74 / 0.72 / 0.98 | 0.43 / 0.20 / 0.91 | 0.25 / 0.04 / 0.88 | 0.15 / 0.02 / 0.82 |
| local + device rehearsal 1 | 0.89 / 0.88 / 0.96 | 0.89 / 0.95 / 0.77 | 0.77 / 0.85 / 0.59 | 0.65 / 0.65 / 0.51 |
| local + device rehearsal 2 | 0.89 / 0.88 / 0.96 | 0.92 / 1.00 / 0.74 | 0.85 / 0.95 / 0.54 | 0.76 / 0.89 / 0.48 |
| local + rehearsal 2 + replay 2 | 0.74 / 0.72 / 0.98 | 0.85 / 0.97 / 0.87 | 0.79 / 0.95 / 0.77 | 0.57 / 0.80 / 0.72 |

Recall of each memory after 10 writes, oldest first:

| method | #1 | #2 | #3 | #4 | #5 | #6 | #7 | #8 | #9 | #10 |
|---|---|---|---|---|---|---|---|---|---|---|
| plan rule (oracle) | 0.09 | 0.15 | 0.20 | 0.21 | 0.25 | 0.21 | 0.32 | 0.35 | 0.44 | 0.35 |
| local, no protection | 0.03 | 0.05 | 0.10 | 0.12 | 0.22 | 0.39 | 0.47 | 0.53 | 0.77 | 0.89 |
| local + spontaneous replay 2 | 0.01 | 0.01 | 0.06 | 0.02 | 0.03 | 0.06 | 0.07 | 0.15 | 0.33 | 0.68 |
| local + device rehearsal 1 | 0.70 | 0.75 | 0.71 | 0.66 | 0.53 | 0.70 | 0.58 | 0.55 | 0.63 | 0.84 |
| local + device rehearsal 2 | 0.87 | 0.87 | 0.84 | 0.77 | 0.78 | 0.68 | 0.68 | 0.63 | 0.65 | 0.80 |
| local + rehearsal 2 + replay 2 | 0.85 | 0.89 | 0.75 | 0.56 | 0.60 | 0.45 | 0.43 | 0.39 | 0.40 | 0.55 |

100 trials per setting, seed 2026.
