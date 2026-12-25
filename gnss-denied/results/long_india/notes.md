# Test L: what failed, per flight

20 of 24 flights ended up, at some time, 60 m or more from the truth (10 of 12 at each height). The matcher searches 60 m, so from there it mostly cannot find the flight again. In each of these no fix had been used for 98 to 424 s before that: the matches were weak or rejected (reasons below), and the modelled motion estimate (1.5 % scale, 1.5 deg heading, 0.05 m/s, px4/chain.Vio) at 10 m/s drifts that far in a few minutes. The level stayed above the error (no misleading output without an injected failure).

At 200 m the level starts at about 14.5 m (6 x the 1.75 m that 0.5 deg of tilt makes at 200 m, plus 4 m map), so it is almost never under 15 m, also where matches are used.

```
100_00 trusted  9.5% worst 242 m, beyond 60 m 71.3% of frames | first at 12 min km 6.9; last used fix 126 s earlier at km 5.7; in the gap good 76%, [('suspect', 191), ('not_distinct', 46), ('weak_peak', 14)] | alarms at km 5.7
100_01 trusted 29.4% worst  50 m, beyond 60 m  0.0% of frames
100_02 trusted  8.8% worst 246 m, beyond 60 m 30.3% of frames | first at 42 min km 17.7; last used fix 210 s earlier at km 19.8; in the gap good 45%, [('suspect', 156), ('weak_peak', 133), ('not_distinct', 115)] | alarms at km 1.8,19.8
100_03 trusted 33.2% worst  54 m, beyond 60 m  0.0% of frames | alarms at km 1.4
100_04 trusted 10.6% worst 247 m, beyond 60 m 77.3% of frames | first at 14 min km 7.6; last used fix 164 s earlier at km 6.0; in the gap good 26%, [('weak_peak', 145), ('not_distinct', 95), ('suspect', 79)]
100_05 trusted  9.9% worst 389 m, beyond 60 m 70.5% of frames | first at 12 min km 14.5; last used fix 244 s earlier at km 16.9; in the gap good 10%, [('weak_peak', 378), ('not_distinct', 57), ('suspect', 48)]
100_06 trusted  5.6% worst 537 m, beyond 60 m 88.3% of frames | first at 7 min km 3.7; last used fix 98 s earlier at km 2.7; in the gap good 83%, [('innovation_gate', 117), ('not_distinct', 41), ('suspect', 21)] | alarms at km 2.7
100_07 trusted 45.4% worst  66 m, beyond 60 m  0.3% of frames | first at 18 min km 10.9; last used fix 330 s earlier at km 14.3; in the gap good 26%, [('weak_peak', 331), ('not_distinct', 163), ('unconfirmed', 110)] | alarms at km 18.0,0.2
100_08 trusted 14.8% worst 213 m, beyond 60 m 38.8% of frames | first at 15 min km 8.2; last used fix 416 s earlier at km 4.0; in the gap good 41%, [('weak_peak', 320), ('suspect', 236), ('not_distinct', 173)]
100_09 trusted  3.9% worst 383 m, beyond 60 m 81.5% of frames | first at 11 min km 15.0; last used fix 279 s earlier at km 17.8; in the gap good 8%, [('weak_peak', 397), ('not_distinct', 112), ('unconfirmed', 45)]
100_10 trusted  3.7% worst 652 m, beyond 60 m 89.3% of frames | first at 6 min km 3.3; last used fix 149 s earlier at km 1.8; in the gap good 29%, [('weak_peak', 129), ('not_distinct', 102), ('suspect', 38)]
100_11 trusted 16.0% worst 174 m, beyond 60 m 53.9% of frames | first at 28 min km 5.1; last used fix 322 s earlier at km 8.3; in the gap good 39%, [('not_distinct', 245), ('suspect', 224), ('weak_peak', 158)] | alarms at km 19.8
200_00 trusted  0.6% worst 157 m, beyond 60 m 23.9% of frames | first at 46 min km 15.4; last used fix 255 s earlier at km 17.9; in the gap good 44%, [('suspect', 216), ('weak_peak', 197), ('not_distinct', 90)]
200_01 trusted  0.0% worst 235 m, beyond 60 m 34.6% of frames | first at 28 min km 5.0; last used fix 256 s earlier at km 7.6; in the gap good 75%, [('suspect', 379), ('not_distinct', 78), ('weak_peak', 53)]
200_02 trusted  0.0% worst  47 m, beyond 60 m  0.0% of frames
200_03 trusted  0.0% worst 175 m, beyond 60 m 67.1% of frames | first at 20 min km 9.8; last used fix 276 s earlier at km 12.6; in the gap good 16%, [('weak_peak', 418), ('unconfirmed', 48), ('not_distinct', 43)]
200_04 trusted  0.0% worst 306 m, beyond 60 m 53.4% of frames | first at 21 min km 12.3; last used fix 151 s earlier at km 10.8; in the gap good 21%, [('weak_peak', 186), ('not_distinct', 55), ('unconfirmed', 48)]
200_05 trusted  0.0% worst  60 m, beyond 60 m  0.0% of frames
200_06 trusted  0.0% worst  95 m, beyond 60 m 21.3% of frames | first at 47 min km 14.5; last used fix 201 s earlier at km 16.5; in the gap good 13%, [('weak_peak', 337), ('unconfirmed', 48), ('not_distinct', 14)]
200_07 trusted  0.0% worst 487 m, beyond 60 m 75.0% of frames | first at 14 min km 13.0; last used fix 341 s earlier at km 16.4; in the gap good 26%, [('weak_peak', 387), ('suspect', 128), ('not_distinct', 122)]
200_08 trusted  0.0% worst 265 m, beyond 60 m 53.0% of frames | first at 28 min km 16.4; last used fix 424 s earlier at km 12.1; in the gap good 28%, [('weak_peak', 378), ('not_distinct', 226), ('suspect', 198)]
200_09 trusted  0.0% worst 287 m, beyond 60 m 85.8% of frames | first at 9 min km 16.6; last used fix 267 s earlier at km 19.2; in the gap good 40%, [('weak_peak', 216), ('suspect', 181), ('not_distinct', 105)]
200_10 trusted  0.0% worst 302 m, beyond 60 m 30.9% of frames | first at 17 min km 9.7; last used fix 386 s earlier at km 5.9; in the gap good 37%, [('weak_peak', 417), ('suspect', 195), ('not_distinct', 81)]
200_11 trusted  0.0% worst 347 m, beyond 60 m 71.2% of frames | first at 17 min km 11.3; last used fix 311 s earlier at km 14.4; in the gap good 13%, [('weak_peak', 427), ('not_distinct', 119), ('unconfirmed', 73)]
```
