# SITL rescue and geofence failures: diagnosis (11 Dec 2026)

## Symptom

Four scenarios failed with Betaflight's own harness (`src/test/sitl/sitl_harness.py`, pinned e1187fd): rescue, rescue_gps_loss, rescue_near_home and geofence_land. Logs are in `stock-harness/`. The four that don't need the quad to fly anywhere passed: baseline and the three RX-loss policies.

Two causes were ruled out:
- **CPU load.** geofence_land fails the same way on an idle machine.
- **Version mismatch.** The harness and the SITL binary come from the same clean checkout (e1187fd).

The firmware's own log (`sitl.log`) shows what happens:
- On the ground the model points north (yaw 0), but the firmware settles on a heading of **178°**.
- Takeoff in ANGLE mode is level.
- Within about 1 s of AUTOPILOT engaging, roll and pitch swing ±40°, the heading spins (80° → 294° → 198° …), and the quad hits the ground about 7 s later and disarms.

## Cause: the harness no longer matches the firmware it ships with

| # | Quantity | Firmware at e1187fd (source of truth) | Stock harness | Effect |
|---|---|---|---|---|
| rz | Attitude quaternion | `sitl_attitude.h`: q = Rz(−π/2) · M, so the plugin must send M = Rz(+π/2) · q_nwu | Pre-rotates by Rz(−π/2). Its comment still says the firmware "computes q = Rz(+90) · …" | Heading is read 180° off. The firmware's own comment predicts it: "Position hold then steers the wrong way, and the craft tilts away as soon as it leaves the ground" |
| yaw | Gyro yaw rate | `sitl_gyro.h`: yaw = −wz_FRD, with FRD wz positive clockwise | Sends −yaw_cw ("yaw CCW +") | Yaw feedback is inverted. The firmware comment (#16009): "the quad spins up after takeoff" |
| acc | Accelerometer | `sitl_gyro.h`, Gazebo bridge: keep X, negate Y and Z | Negates all three ("the SITL acc driver negates all three axes", the old behaviour) | Forward specific force is inverted, so the attitude estimate drifts in forward flight |
| hover | Hover throttle | SITL `target.h`, Gazebo bridge: `AP_HOVER_THROTTLE_DEFAULT 1530` (the Gazebo iris hovers at 1530 µs) | The harness model hovers at 0.30 thrust, about 1300 µs ("just above the FC hoverThrottle default (1275)") | The altitude feed-forward is about 230 µs high and the integrator saturates, so holds sit 1.0 m above target. That is outside the 0.5 m arrival tolerance (`position_nav.c`), so the rescue's climbing hold never completes and after about 45 s it lands in place |

The firmware's SITL bridge and target were updated in these four places; the harness at the same commit wasn't. **This is a test-harness bug.** It is not in the flight code Board C runs, and it has nothing to do with the board.

## Fix and evidence

`sim/sitl/bf_harness_fixed.py` loads Betaflight's harness unchanged and overrides the three module globals that build the packet, and appends `set ap_hover_throttle = 1275` to each scenario's configuration. Betaflight's files are not edited.

geofence_land with each set of fixes (runs in the session scratchpad; logs summarised here):

| Fixes | Result | Heading on the ground | In cruise |
|---|---|---|---|
| none (stock) | FAIL, tumbles and crashes | 178° | ±40° swings, spinning |
| rz | FAIL, tumbles and crashes | 358° (correct; the simulator has 2° magnetic declination) | still spinning: yaw feedback is inverted |
| rz + yaw | PASS | 358° | flies north at 4.9 m/s, but the firmware's pitch estimate drifts from 19° to −3°, which is wrong: the model needs about 20° of tilt to hold 5 m/s |
| rz + yaw + acc | PASS | 358° | flies north at 4.9–5.3 m/s, pitch steady at 19–21°, heading 0°; lands and disarms at the fence |

All three frame fixes are kept, because the firmware's headers specify all three.

With the three frame fixes, the full suite went from 4 passes to 8 of 12 (`three-fixes/summary.txt`). The four that still failed were the return-home cases: rescue, rescue_gps_loss, rescue_near_home and geofence_rth. Logging the flight-plan debug channel showed the rescue stuck in TARGETING step 0, the climbing hold, with no abort reason. Logging the altitude controller (`debug_mode = AUTOPILOT_ALTITUDE`) showed the current altitude a constant 100 cm above target while the throttle sat below the 1530 µs feed-forward. That is the hover mismatch above.

| rescue run | Result |
|---|---|
| three frame fixes | FAIL: the hold never completes, and it lands in place 123 m out |
| plus `hover` | PASS: returns home and lands 0.6 m from home, peak altitude 31.0 m, climb 0.94 m/s against a 1.0 m/s limit |

`summary.txt` holds the full-suite results with all four fixes.

## Still worth doing

Report the four mismatches upstream to Betaflight against `src/test/sitl/sitl_harness.py`. The owner decides whether to file it.
