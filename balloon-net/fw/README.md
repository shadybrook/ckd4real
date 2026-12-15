# Flight firmware for the L1 board (STM32WLE5 / Wio-E5)

The code that flies the balloon:
- holds an altitude band with the valve and the sand doser;
- estimates the sand left with no load cell;
- runs the LoRa mesh;
- reports over Iridium on shepherds;
- takes signed commands;
- cuts the flight down at the geofence.

It is a C port of the controller in `sim/balloon.py`, the estimator in `sim/sand_estimate.py` and the fence in `sim/geo.py`, so what the fleet sim predicts is what the board does.

```
fw/
├── src/                  portable core: no HAL calls, C11, soft-float, no malloc
│   ├── flight.c          the app: states, schedules, termination, command handling
│   ├── control.c         bang-bang band holder (sim's controller), safe floor, reserve, avoid bands
│   ├── sand.c            200-particle sand-left estimator (counts + dose response + daily ceiling)
│   ├── actuators.c       doser (pulse-counted, jam reverse) and valve (hall-closed, retries), non-blocking
│   ├── geofence.c        India polygon + 150 km border / 250 km offshore rule (fence_india.h is generated)
│   ├── gnss.c            NMEA GGA/RMC parser, vertical speed, airborne-mode commands (ATGM336H, u-blox M10)
│   ├── mesh.c            LoRa flood relay: TTL, duplicate cache, 1 % airtime budget, neighbour table
│   ├── iridium.c         RockBLOCK 9603 SBD session: SBDWB, SBDIX with retries, SBDRB for commands
│   ├── telemetry.c       50-byte report and signed command format (docs/COMMS.md)
│   ├── sha256.c          SHA-256 / HMAC-SHA256 for command MACs
│   ├── atmos.c           GFS-mean atmosphere over India (density for the estimator)
│   ├── config.h          per-tier profiles: Tier L, L+, H (default), S
│   └── board.h           the hardware interface: everything the core needs from a board
├── hal/
│   ├── sim/              host board: balloon physics, doser, valve rotor, NMEA GNSS, RockBLOCK AT emulator
│   └── stm32wl/          L1 board on STM32CubeWL (HAL + SubGHz_Phy): pin map, radio, flash log
├── tests/
│   ├── test_unit.c       59 checks: SHA/HMAC vectors, NMEA, fence points, telemetry, commands, estimator...
│   └── test_flight.c     closed loop: the real app flies the simulated balloon for days
├── tools/gen_fence.py    sim/geo.py India polygon → src/fence_india.h
└── Makefile
```

## Build and test

```bash
make -C fw test
```

`make test` needs a C compiler, and nothing else. It builds with `-Wall -Wextra -Werror` and AddressSanitizer + UBSan, then runs:

- **Unit tests:** 59 checks.
- **Tier H flight**, up to 96 h from Mumbai on a steady eastward wind:
  - float in about 2 h;
  - more than 90 % of float time inside 16–21 km, never below FL510;
  - cut-down by the offshore geofence over the Bay of Bengal;
  - the sand estimate within 20 g of the truth.
  - It also writes `fw/build/flight_tier_h.csv` (altitude, sand true and estimated, state, every 10 min).
- **Tier S flight**, 30 h: Iridium reports every 15/30 min, and a `SET_BAND` command queued from the ground mid-flight and applied.

Current result:

```
Tier H: float after 2.2 h, max 19744 m, 100 % of float time in 16-21 km, lowest 18595 m after float,
        0.0 h below FL510, ended geofence_sea at 41.8 h; sand 80 g true vs 99 g est; valve open 377 s
Tier S: float after 4.4 h, 100 % in band, 93 Iridium reports, band now 17000-18500 m
```

The compile check for the STM32WLE5 (Cortex-M4, no FPU, `-Os`):

```bash
make -C fw arm
```

The core is about 14 KB of flash and 5 KB of RAM; the sand particles are most of the RAM. The Wio-E5 has 256 KB / 64 KB. The Homebrew `arm-none-eabi-gcc` has no newlib, so this compiles the core freestanding (`-DFW_FREESTANDING`) and does not link.

## Putting it on the board

`hal/stm32wl/` is written against the STM32CubeWL HAL and SubGHz_Phy, but **not yet built or run on hardware**. To bring it up:

1. In STM32CubeMX, create a project for the STM32WLE5JC with SubGHz_Phy, USART1 (19200), USART2 (9600), ADC, IWDG, RTC and EXTI on PB9. The pin map is at the top of `board_stm32wl.c`.
2. Add `src/*.c`, `hal/stm32wl/*.c` and `-DFW_PROFILE=PROFILE_TIER_H` (or `_L`, `_LP`, `_S`).
3. Provision the last flash page with the balloon id and its 32-byte HMAC key.
4. Check the items marked `VERIFY`:
   - which STM32 pin drives the module's pin 23 (GNSS_EN_N);
   - ADC scaling against VREFINT;
   - the M10 UBX-ACK for airborne mode.
5. Bench test order:
   1. Valve self-test.
   2. Doser pocket count against grams weighed.
   3. Cut-down burn on a test line.
   4. RockBLOCK session in the open.
   5. LoRa range against a gateway.
   6. A night in the freezer at −40 °C.

## Safety behaviour

| trigger | action |
|---|---|
| 3 fixes in a row within 150 km of a land border | cut down (neck, then the payload line 2 min later if not falling) |
| 3 fixes more than 250 km offshore | cut down |
| no GNSS fix for 12 h | cut down |
| profile's day limit reached (7 days for Tier H) | cut down |
| no sand left and more than 1.5 km below the safe floor | cut down |
| signed `CUTDOWN` with the magic word | cut down |
| below the safe floor (FL510 for Tier H) | dose sand even from the reserve |
| valve fails its pre-flight self-test | do not launch (`ST_NOGO`) |

Commands must carry a valid 4-byte HMAC-SHA256 and a sequence number newer than the last accepted one. A replayed, tampered, mis-addressed or wrong-key command is ignored; `tests/test_unit.c` checks each case.
