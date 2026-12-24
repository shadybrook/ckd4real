# Why trust is lost on real pictures

2026-12-24 17:52 UTC. Diagnosis only: development stretch of the German flight (718 real pictures from about 430 m, June 2022, official photo of 2021), real VIO, the flight's own attitude, search window near the truth. `sim/s0/ext/why_lost.py`. No version is chosen from it.

**The matcher finds the place. What comes after it throws right answers away.**

| Step | Pictures | Share |
|---|---|---|
| Best place on the map is right (within 34 m) | 683 of 718 | 95 % |
| Accepted by the gates | 415, all right | 58 % |
| Used by the filter (told its real attitude sensor, lengths scaled with height) | 255 | 36 % |
| Trusted | | 28 % |

1. **The gates refuse 303 pictures, and in 268 of them (88 %) the best place was right.** The peak is weak or not clear enough. It happens over open meadows with roads and hedges (km 3 to 6 and 11), not over forest, which matches well. Not shown yet: why. Suspicion: most of such a patch is even grass, which looks different every year and drowns the few edges.
2. **The filter holds back 158 accepted matches, all of them right, 111 of them as "suspect" in one stretch of 5 km.** Traced step by step (17:53 UTC):
   - km 5.5 to 7.1: no usable match. The odometry drifts, the filter is 44 m off and believes 16 m (1 sigma), so the first right matches fail its gate and count as a rival story.
   - From then on a match that agrees with the rival is refused "however wide the gate has become", until the rival has three times the ground of the old story. The old one keeps its 10 patches for ever, so 30 are needed, about 8 km at this height.
   - So right matches (0.2 to 9 m off) are refused from km 7.2 to 10.5, while the filter's own position runs from 44 to 128 m off (165 m by km 11.8) and its own uncertainty grows to 90 m. The next match is used at km 12.5.
   - **Cause: the old story never ages, even when the odometry can no longer tell the two apart.** The memory test (`sim/s0/memory.py`) already has the right rule for that; the filter underneath does not.
3. Less ground for a new story does not help by itself (21.4 %), nor does a wider allowance for agreement (29.2 %, and more suspects: 133). With perfect odometry trusted time would be 47.6 instead of 28.0 %: real drift is 2.8 % of the distance here.

**Corrected 17:53 UTC:** the first version of this page, a few minutes older, named the fixed 20 m allowance as the cause of point 2. Its own table spoke against that.

**Limits:** one flight, one season, 430 m instead of our 100 m, a survey-grade attitude sensor, and a window held near the truth: a system that has lost its way does not have that. "Right by chance" is about 3 % for such a window.

## Output


718 pictures, 16.5 km. Accepted 415, right (within 34 m) 415, median error 2.9 m, 95 % 7.4 m
Refused 303 {'weak_peak': 220, 'not_distinct': 83}: the best place was right in 268 (88 %), median error of these 4.0 m; by chance 3 %

| Filter | Trusted | Hazardous / misleading | Best level, m | Accepted matches: used / suspect / unconfirmed |
|---|---|---|---|---|
| as it is | 0.0 % | 0 / 0 | 22.0 | 8 / 163 / 240 |
| told its real attitude sensor | 4.9 % | 0 / 0 | 10.4 | 22 / 163 / 226 |
| lengths scaled with height | 0.0 % | 0 / 0 | 22.0 | 254 / 111 / 48 |
| both | 28.0 % | 0 / 0 | 13.4 | 255 / 111 / 47 |
| both, new story needs only equal ground | 21.4 % | 0 / 0 | 13.4 | 211 / 173 / 30 |
| both, agreement twice as wide | 29.2 % | 0 / 0 | 13.4 | 258 / 133 / 22 |
| both, perfect odometry | 47.6 % | 0 / 0 | 13.2 | 392 / 0 / 22 |
| both, S1's simulated odometry | 10.9 % | 0 / 0 | 13.6 | 119 / 202 / 89 |

With both: 158 accepted matches held back, 158 of them right.

| Two right matches, distance apart | Median difference, odometry taken off | Over the filter's limit of 20 m |
|---|---|---|
| 270 to 600 m | 11.1 m (2.8 % of the distance) | 4 % |
| 600 to 1000 m | 21.3 m (2.8 % of the distance) | 55 % |
| 1000 to 1900 m | 37.2 m (2.8 % of the distance) | 78 % |
