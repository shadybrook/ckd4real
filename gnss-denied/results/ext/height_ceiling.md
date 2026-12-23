# What the height alone does to availability

Simulated, no pictures. A perfect match in EVERY frame, white matching noise 0.35 m x k per axis (as measured at `amboy` at 100 m), attitude error of S1's spec (0.5 / 2 deg), S1's odometry (0.05 m/s included), map bound 4 m, survey of 8 legs of 3 km, 3 seeds; k = height / 100 m.

As planned: the champion, its two "independent ground" steps scaled with the patch. Agreement scaled too: also its 6 m within which two matches count as agreeing (`support_consistency_m`).

| Height above ground | Speed, frame every | Filter | Available | Fixes used | Protection level, median | Error, median / 95 % / worst | Hazardous | Misleading |
|---|---|---|---|---|---|---|---|---|
| 100 m | 10 m/s, 0.5 s | as planned | 90.7 % | 91 % | 9.9 m | 1.1 / 21.6 / 43.9 m | 0 | 0 |
| 200 m | 20 m/s, 1 s | as planned | 32.5 % | 51 % | 16.3 m | 2.6 / 42.1 / 98.7 m | 0 | 0 |
| 200 m | 20 m/s, 1 s | agreement scaled too | 46.8 % | 78 % | 15.1 m | 2.2 / 49.3 / 75.9 m | 0 | 0 |
| 300 m | 27 m/s, 1 s | as planned | 3.9 % | 51 % | 21.0 m | 3.9 / 46.8 / 77.3 m | 0 | 0 |
| 300 m | 27 m/s, 1 s | agreement scaled too | 9.0 % | 90 % | 18.7 m | 2.8 / 50.5 / 77.4 m | 0 | 0 |
| 466 m | 27 m/s, 1 s | as planned | 0.0 % | 13 % | 84.6 m | 15.5 / 134.1 / 200.3 m | 0 | 0 |
| 466 m | 27 m/s, 1 s | agreement scaled too | 0.0 % | 92 % | 25.2 m | 3.3 / 7.1 / 18.5 m | 0 | 0 |
| 466 m | 27 m/s, 3.5 s | as planned | 0.0 % | 2 % | 405.2 m | 65.6 / 142.5 / 162.6 m | 0 | 0 |
| 466 m | 27 m/s, 3.5 s | agreement scaled too | 0.0 % | 93 % | 28.8 m | 3.8 / 8.3 / 22.4 m | 0 | 0 |
| 800 m | 27 m/s, 3.5 s | as planned | 0.0 % | 0 % | 584.4 m | 78.5 / 156.1 / 204.3 m | 0 | 0 |
| 800 m | 27 m/s, 3.5 s | agreement scaled too | 0.0 % | 84 % | 44.1 m | 6.2 / 15.0 / 27.9 m | 0 | 0 |

How to read it. Nothing here is a matcher's fault: every match is right. At 466 m a tilt error of 0.5 deg moves a fix by 4.1 m per axis; the protection level is 6 sigma plus the map bound, so 15 m needs the tilt known to about 0.2 deg. A replay at that height can therefore show how good the matches are (A3, A6), but not that outputs are safe: with no available output, zero hazardous outputs are 'not shown' (A1). And with the filter as planned most right matches are refused, because two of them no longer agree within 6 m. Scaling that length is a replay setting (`over=dict(support_consistency_m=6 k)`), off unless asked for.
