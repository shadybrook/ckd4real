# Realism stress run: pass marks (committed before any flight is scored)

Owner's brief, 2026-12-23. A stress report on dev and wave-pool sites; the locked exam, its rule and the sealed sites are untouched. Ranges and seeds: `sim/s0/realism.py`.

| Measure | Pass mark |
|---|---|
| Natural hazardous outputs (error > 15 m while PL < 15 m) | 0 under every factor |
| Natural misleading outputs (error > PL) | 0, or each one explained |
| Featureless ground and fog (R4) | 0 fixes accepted, 0 hazardous outputs. Healthy for a while on dead reckoning is allowed; how far is logged |
| Wrong fixes past the front end (> 10 m from a perfect match), recovery time, availability and 95% error against the clean twin, injected stuck-match hazards | reported, no mark |

Clean twin = the same flight (loop seed) without the factor. Loop seeds: paired flights 1000-20903 as in wave 1; new ones from 100000. Realism seed 20261223.
The champion at this commit has the 4 m minimum map bound.
