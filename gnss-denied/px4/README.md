# PX4 integration

Flight stack for this project since 2026-12-22: **PX4 v1.18.0** (`935addf`), in its built-in simulator SIH. It runs headless on
a 4-core machine without a graphics card; `setup.sh` fetches and builds it in about 5 minutes. PX4 itself is not copied here.

| File | Role |
|---|---|
| `setup.sh` | Pinned clone, minimal submodules, build |
| `sih.py` | Start PX4, read the simulator's true position, send fixes and VIO velocity |
| `agp_backdoor.py` | The experiment below |

## How our fixes get in (read in the v1.18.0 source)

- `GLOBAL_POSITION_SENSOR` (MAVLink 296) or `/fmu/in/aux_global_position` (DDS) -> topic `aux_global_position` -> EKF2.
- PX4 uses `max(eph, EKF2_AGP0_NOISE)` as sigma and a 3-sigma gate. Altitude is not fused.
- There is **no protection-level input**. PX4 will not know our fix is unhealthy, so unhealthy fixes must not be sent.
- Over MAVLink PX4 stamps a fix with its **arrival** time, so our processing delay must be in `EKF2_AGP0_DELAY`. DDS carries the real
  time stamp; prefer it for flight.

## The back door (tested, `agp_backdoor.py`)

If PX4 rejects a fix for 7 s, it may reset its position **onto that very fix**: the flaw our own filter had until round 7. Hover, GNSS
switched off, good fixes for 15 s, then a wrong match stuck 40 m away for 40 s. One run each:

| `EKF2_AGP0_MODE` | VIO velocity | PX4 error, good fixes (median / max) | Stuck wrong match |
|---|---|---|---|
| 0 Automatic (**default**) | off | 1.5 / 1.9 m | jumps onto it after 8 s |
| 0 Automatic (**default**) | on | 0.1 / 0.1 m | jumps onto it after 8 s |
| 1 Dead-reckoning | off | 3.7 / 20.0 m | jumps onto it after 1 s |
| **1 Dead-reckoning** | **on** | 0.1 / 0.2 m | **never followed** in 40 s |

**Required set-up:** `EKF2_AGP0_MODE=1`, VIO velocity always fused (`EKF2_EV_CTRL=4`), and our software withholds every fix while it is not
healthy. If VIO stops, PX4's protection is gone too, so VIO loss must stop our fixes and trigger the failsafe.
The VIO velocity here is ideal (0.1 m/s white noise, no bias), so the 0.1 m errors say nothing about accuracy; only the jumping does.
