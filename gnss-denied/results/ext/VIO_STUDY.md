# How much does a real VIO wander? What is measured, written before the first run

2026-12-24, 08:21 UTC. Why: the anchors (attack check of the filter) can only be as strict as VIO's heading and scale are steady over the 10 to 60 s for which they fly on without fixes. S1 assumes 1.5 deg and 1.5 %, half of the variance constant, half wandering with 120 s; the filter assumes less (0.11 deg and 0.1 % per square root of a second). Both are assumptions.

**Data.** Leaving the City (Schleiss et al., ECCV 2026, CC BY 4.0), development flight `2022-06-10-10-42-22`. First the slice 167000 to 185000 (6 min, 290 to 410 m above ground, 38 to 45 m/s), pictures at 10 Hz. If the pilot runs, the rest of the same flight. No test flight.
**VIO.** OpenVINS (github.com/rpng/open_vins, 6948812, GPL-3.0, run as a separate program, no code taken over), one camera, the dataset's calibration and IMU noise values, started from the true state as with GNSS before it is lost, default settings of its own outdoor configurations. The IMU's delta values are used, because the raw ones alias the engine's vibration.
Settings are changed only if the filter does not run at all, and every change is listed here.

Start: attitude, velocity and the constant IMU biases (gyro up to 0.4 deg/s) as an INS with GNSS knows them, the biases from the 60 s before the start, never from later. Compared in a local true-north frame at the start point, because the flight's attitude is to true north and the map grid is turned 1.5 deg there.

**Measured.** Truth: INS (5 cm, heading 0.15 deg). For every window of 10 s, VIO's displacement over the true displacement, as a complex number in the plane: its angle is the heading error, its length the scale error.
From these two series: the spread of the change over 10, 30, 60 and 120 s, against what S1 and the filter assume for the same time; and what is left after heading and scale, as a velocity error.

**What follows from it.** If the change over 60 s is clearly below the filter's own assumption, the anchors can keep their strictness and the alarms at 10 m/s are an artefact of S1's model. If it is above, the assumption of the filter is wrong and has to be widened, with the price measured on 2026-12-23. In between: no change.
**Limits, known beforehand.** This IMU is better than a small drone's, the vehicle flies faster and higher (the ground passes as fast as for us at 100 m and 9 to 15 m/s), and it is one flight: windows next to each other are not independent. The result says what a good VIO can do, not what ours will do.

## Changes and runs

1. 08:27 UTC, pilot, default settings: the camera never took part (0 features in 3,599 pictures), because OpenVINS drops features further away than 60 m and the ground is at 300 m. What came out was the IMU alone: 1.0 deg and 0.9 m/s off after 2 minutes, 9.8 % of the distance after 6. Not a VIO result. Change: `fi_max_dist` 60 -> 3000 m. The evaluation now refuses runs in which the camera took part in fewer than 95 % of the pictures.
2. 08:30 UTC, pilot with the camera: end error 0.77 % of the distance, but the position jumps by up to 22 m from one picture to the next while attitude and velocity stay steady. Cause: OpenVINS keeps its start-up limit of 50 features for the whole flight when it is started from a known state (`set_num_features` is only called by its own initialisation), so about 40 were tracked instead of 200. Change: `init_max_features` 50 -> 200. Now 191 tracked. The detection threshold was checked by the number of tracked features only, not against the truth (30, 20, 15, 10: no difference), and stays at 30.
   Added before the next run: besides VIO's positions, as planned, the same evaluation for its velocity summed up over time, because PX4 and our filter can use either.
3. 08:33 UTC, pilot with all features (360 s, 15.2 km, one stretch): change over 60 s from positions 1.88 deg and 2.20 %, from the summed velocity 0.58 deg and 0.92 %; the filter assumes 0.85 deg and 0.77 %, S1 0.94 and 0.94. The position output still jumps (up to 6 deg over 10 s), the velocity output does not. End error 1.5 and 1.1 % of the distance.
4. 09:01 to 09:06 UTC, stretches 131000 and 203000: the first attempt stopped before the VIO started, because my formula for the start attitude does not hold near a half turn (these stretches fly the other way). Replaced by one that holds for every attitude; the pilot's start state is the same to the last digit. No setting of the VIO was changed. End error of the summed velocity 0.32 and 1.75 % of the distance (positions 0.06 and 1.50 %).

## Result, first question (09:06 UTC)

Change over 60 s, three stretches pooled (18 min, 48.5 km; per stretch 167000 / 131000 / 203000 in brackets):

| | Heading | Scale |
|---|---|---|
| VIO, positions (the measure planned) | 1.35 deg (1.88 / 1.15 / 0.77) | 1.96 % (2.20 / 1.96 / 1.68) |
| VIO, velocity summed up (added after run 2) | 0.45 deg (0.58 / 0.31 / 0.41) | 1.20 % (0.92 / 1.59 / 0.98) |
| the filter assumes | 0.85 deg | 0.77 % |
| S1 simulates | 0.94 deg | 0.94 % |

**By the rule written beforehand: above the assumption, so the filter's assumption does not hold for this VIO**, in both columns for its positions, and in scale for its velocity. In heading the velocity is twice as steady as assumed.
Widening alone is not adopted here: its price was measured on 2026-12-23 (`results/anchors/PASS_MARKS.md`) and was refused.
What is new: sideways the filter allows 0.19 % of the distance per root second (0.11 deg) and lengthways 0.10 %; this VIO needs 0.10 % and 0.155 %. Added up it needs less (0.185 against 0.216), only the other way round. A candidate that allows more scale and less heading could therefore cost less than the six tried. It is an idea from three stretches of one flight, not tested; S1's model has the heading error the other way and would punish it.

## Second question, added 08:33 UTC before it was run: does OUR filter raise false alarms with this VIO?

`sim/s0/ext/vio_alarms.py`: the true path and VIO's path are divided by k = median height above ground / 100 m, so that everything looks as from 100 m (errors in degrees and percent stay as they are; the speed becomes 7 to 13 m/s). On them the champion (round 12) as it is, a right match in every frame (2 Hz) with the noise and the attitude errors of the height study, 20 noise seeds per stretch.
Compared on the same path: VIO's positions, VIO's summed velocity, S1's simulated odometry (20 seeds) and perfect odometry with the exam's white noise. Three stretches of the development flight: 167000, 131000 and 203000, 18,000 pictures each, 18 min together.
Reading: false alarms per hour. If the real VIO gives clearly fewer than S1's model (under a third), the open item "fast long legs" is mostly an artefact of the model. If it gives as many or more, it is real and the anchors need another way. The 20 seeds share one VIO run per stretch, so the real sample is three stretches, not 60 flights.

**Pilot stretch (167000), second question:** false alarms per hour with VIO's positions 18.0, with its summed velocity 3.0, with S1's model 3.0, without VIO error 0 (2 h each, 20 noise seeds on ONE VIO run). A first run of the script was wrong (VIO's path was read with the wrong clock and stood still; 0 % available) and was thrown away. The verdict waits for the other two stretches.

## Result, second question (09:06 UTC): it is real

| Stretch (speed at 100 m) | Odometry | False alarms per hour | Available | Worst error | Hazardous / misleading |
|---|---|---|---|---|---|
| 131000 (7 m/s) | VIO, velocity summed up | 4.5 (9 in 2.0 h) | 77.0 % | 33.6 m | 0 / 0 |
| 167000 (13 m/s) | VIO, velocity summed up | 3.0 (6 in 2.0 h) | 91.0 % | 36.9 m | 0 / 0 |
| 203000 (10 m/s) | VIO, velocity summed up | 0.5 (1 in 2.0 h) | 95.8 % | 38.3 m | 0 / 0 |
| all (10 m/s) | VIO, positions | 10.3 (62 in 6.0 h) | 66.6 % | 45.8 m | 0 / 0 |
| all (10 m/s) | VIO, velocity summed up | 2.7 (16 in 6.0 h) | 87.9 % | 38.3 m | 0 / 0 |
| all (10 m/s) | S1's model | 2.5 (15 in 6.0 h) | 91.2 % | 68.1 m | 0 / 0 |
| all (10 m/s) | no VIO error | 0.0 (0 in 6.0 h) | 97.5 % | 5.7 m | 0 / 0 |

Full table with the times of the alarms: `vio/alarms.md`. **By the rule written beforehand: as many as with S1's model (2.7 against 2.5 per hour), so "fast long legs" is a real problem and not an artefact, and the anchors need another way.** 0 hazardous and 0 misleading outputs.
- The 16 alarms are 3 events, one per stretch (at 66 to 89 s, 181 to 200 s and 180 s), with 9, 6 and 1 alarms over the 20 noise seeds. The rate per hour is therefore rough; that it happens in each of the three stretches is the solid part.
- The slowest stretch (7 m/s) is the worst. Speed alone does not explain it; its scale wanders most.
- VIO's positions give four times the alarms of its velocity (62 against 16), because they jump when the VIO corrects itself. Our simulated VIO never jumps, so no test of ours has shown this. **The filter must be fed with the summed velocity, never with VIO's position output.**
- The matches were simulated (always right). This says nothing yet about matching real pictures on a real map.
