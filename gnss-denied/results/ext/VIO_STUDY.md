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

## Second question, added 08:33 UTC before it was run: does OUR filter raise false alarms with this VIO?

`sim/s0/ext/vio_alarms.py`: the true path and VIO's path are divided by k = median height above ground / 100 m, so that everything looks as from 100 m (errors in degrees and percent stay as they are; the speed becomes 7 to 13 m/s). On them the champion (round 12) as it is, a right match in every frame (2 Hz) with the noise and the attitude errors of the height study, 20 noise seeds per stretch.
Compared on the same path: VIO's positions, VIO's summed velocity, S1's simulated odometry (20 seeds) and perfect odometry with the exam's white noise. Three stretches of the development flight: 167000, 131000 and 203000, 18,000 pictures each, 18 min together.
Reading: false alarms per hour. If the real VIO gives clearly fewer than S1's model (under a third), the open item "fast long legs" is mostly an artefact of the model. If it gives as many or more, it is real and the anchors need another way. The 20 seeds share one VIO run per stretch, so the real sample is three stretches, not 60 flights.

**Pilot stretch (167000), second question:** false alarms per hour with VIO's positions 18.0, with its summed velocity 3.0, with S1's model 3.0, without VIO error 0 (2 h each, 20 noise seeds on ONE VIO run). A first run of the script was wrong (VIO's path was read with the wrong clock and stood still; 0 % available) and was thrown away. The verdict waits for the other two stretches.
