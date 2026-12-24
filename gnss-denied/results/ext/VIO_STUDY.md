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
