# Loop board: what costs us most

Made by `sim/s0/loop.py collect` from every stored practice flight of the version in use. Simulated flights over real satellite photos. 42 flights are kept as regressions.

| All sets together, time without a trusted position | Share |
|---|---|
| no match: gates | 50.7 % |
| right match refused by the filter | 20.4 % |
| drifted out of the search window | 11.7 % |
| motion sensing lost | 9.4 % |
| no match: fog under 1 km | 4.3 % |
| matched and used, not yet sure enough | 3.0 % |
| no match: patch_outside_image | 0.3 % |
| no picture | 0.0 % |

## India, ordinary day

68 flights, 199 min. Trusted **30.0 %**. Failures: hazardous 0, misleading 0, matches over 10 m off that passed the front end 0.

| Not trusted because | Share of all time |
|---|---|
| no match: gates | 51.0 % |
| right match refused by the filter | 14.0 % |
| motion sensing lost | 2.7 % |
| matched and used, not yet sure enough | 2.3 % |

## India, hard weather

68 flights, 279 min. Trusted **4.7 %**. Failures: hazardous 0, misleading 0, matches over 10 m off that passed the front end 0.

| Not trusted because | Share of all time |
|---|---|
| no match: gates | 38.0 % |
| drifted out of the search window | 23.1 % |
| motion sensing lost | 14.1 % |
| right match refused by the filter | 10.7 % |
| no match: fog under 1 km | 8.5 % |
| matched and used, not yet sure enough | 0.8 % |
| no picture | 0.1 % |

## 13 areas of India

88 flights, 275 min. Trusted **47.4 %**. Failures: hazardous 0, misleading 0, matches over 10 m off that passed the front end 0.

| Not trusted because | Share of all time |
|---|---|
| no match: gates | 26.0 % |
| right match refused by the filter | 19.9 % |
| matched and used, not yet sure enough | 3.6 % |
| motion sensing lost | 2.5 % |
| no match: patch_outside_image | 0.5 % |
