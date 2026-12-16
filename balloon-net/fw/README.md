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
│   ├── power.c           GNSS duty cycle, LoRa night listening, STOP2: the night power budget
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
│   └── stm32wl/          L1 board: board.h on STM32CubeWL (radio, UARTs, ADC, flash log), main()
│       ├── cube/         CubeMX-layout set-up code + l1.ioc
│       ├── libc_min/     the few libc/libm functions the image needs
│       └── l1_flash.ld   linker script
├── third_party/          ST HAL, CMSIS, SubGHz_Phy (fetched by tools/fetch_cube.sh, git-ignored)
├── tests/
│   ├── test_unit.c       60 checks: SHA/HMAC vectors, NMEA, fence points, telemetry, commands, estimator...
│   └── test_flight.c     closed loop: the real app flies the simulated balloon for days
├── tools/
│   ├── gen_fence.py      sim/geo.py India polygon → src/fence_india.h
│   ├── fetch_cube.sh     fetch ST's sources at pinned commits
│   └── provision.py      per-balloon id + HMAC key page
└── Makefile
```

## Build and test

```bash
make -C fw test
```

`make test` needs a C compiler, and nothing else. It builds with `-Wall -Wextra -Werror` and UBSan, plus AddressSanitizer where it works. Apple clang 16's ASan aborts at start-up on macOS 27, so the Makefile probes for it first. Then it runs:

- **Unit tests:** 60 checks, plus 7 for the board's tiny libc (`test_libc_min`).
- **Tier H flight, twice:** once with power saving off for comparison, then on. Up to 96 h from Mumbai on a steady westerly wind:
  - float in about 2 h;
  - more than 90 % of float time inside 16–21 km, never below FL510;
  - cut-down by the offshore geofence over the Bay of Bengal;
  - the sand estimate within 20 g of the truth;
  - night power cut by more than 60 % against the run without power saving, and under 16 mW, with steering unchanged.
  - It also writes `fw/build/flight_tier_h.csv` (altitude, sand true and estimated, state, every 10 min).
- **Tier S flight**, 30 h: Iridium reports every 15/30 min, and a `SET_BAND` command queued from the ground mid-flight and applied.

Current result:

```
Tier H, power saving off: night 60.2 mW (MCU 5.0, GNSS 39.6, RX 15.2, TX 0.4)
Tier H, power saving on:  night 11.6 mW (MCU 0.8, GNSS 6.5, RX 3.8, TX 0.6), STOP2 39 % of idle
Tier H: float after 2.2 h, max 19735 m, 100 % of float time in 16-21 km, lowest 18557 m after float,
        0.0 h below FL510, ended geofence_sea at 41.8 h; sand 80 g true vs 98 g est; valve open 388 s
Tier S: float after 4.5 h, 100 % in band, 93 Iridium reports, band now 17000-18500 m
```

## Power saving (`src/power.c`)

The night battery is what limits a balloon. The policy relaxes only in FLOAT.

| part | by day | at night |
|---|---|---|
| GNSS | continuous: the panels pay, and the controller and sand estimator are sharper with it | **one fix window every 2 min**: power on, take 3 fixes (hot start in 1–5 s, since V_BCKP stays powered), power off. Every 6 min on low battery. |
| LoRa receiver | continuous | **sniffing**: 50 ms listen / 290 ms sleep (15 %), with a 48-symbol preamble on every packet sent at night so sniffing receivers still catch it |
| MCU | Sleep (WFI), 100 ms ticks | **STOP2** with 1 s ticks whenever the GNSS is off and nothing is moving. The RTC keeps time and the radio IRQ wakes it. |

- **Always at full rate:** pre-flight, ascent, termination and descent, any geofence hit being confirmed, and the 10 min after a sand dose (the estimator measures its effect).
- **Once landed:** a recovery fix every 30 min.
- **Clock between windows:** the wall clock is the last GNSS time carried forward on the RTC.
- **One action per fix:** the controller and the geofence act once per new fix, so a fix is never counted twice.

The simulated board's currents are datasheet-typical and ASSUMED:
- MCU: 3.5 mA run, 1.5 mA Sleep, 2 µA STOP2;
- M10 GNSS: 12 mA;
- radio: 4.6 mA RX, 118 mA TX.

Measure the real board on a bench supply at bring-up. The night preamble costs airtime: a 57-byte packet takes 985 ms instead of 657 ms, and the 1 % budget accounts for it.

The compile check for the STM32WLE5 (Cortex-M4, no FPU, `-Os`):

```bash
make -C fw arm
```

The core is about 14 KB of flash and 5 KB of RAM; the sand particles are most of the RAM. The Wio-E5 has 256 KB / 64 KB. The Homebrew `arm-none-eabi-gcc` has no newlib, so this compiles the core freestanding (`-DFW_FREESTANDING`) and does not link.

## Building the board image

```bash
fw/tools/fetch_cube.sh          # once: ST's HAL, CMSIS and SubGHz_Phy, pinned commits, into fw/third_party (11 MB)
make -C fw stm32                # -> fw/build/stm32/l1.elf, l1.bin, l1.hex
make -C fw stm32 PROFILE=PROFILE_TIER_S    # or _L, _LP; default PROFILE_TIER_H
```

Current image (Tier H): **45.1 KB of 192 KB flash, 16.8 KB of 32 KB RAM** (including a 4 KB stack). The top 64 KB of flash holds the flight log and the provisioning page.

How it is put together:
- **No CubeMX install needed.** `hal/stm32wl/cube/` is the project in the layout CubeMX generates:
  - `mx_init.c` sets up the clock (MSI 48 MHz locked to the LSE), GPIO, both UARTs, ADC, IWDG, RTC and SUBGHZ;
  - `stm32wlxx_it.c` holds the interrupt handlers;
  - `radio_board_if.c` drives the Wio-E5's RF switch (PA4/PA5) and selects its high-power PA and TCXO;
  - `timer_if.c` is ST's RTC timer server, which the radio driver needs.
  - `cube/l1.ioc` is the matching CubeMX file, written by hand. Open it in STM32CubeMX to check the pins or to generate an STM32CubeIDE project. CubeMX may ask to migrate it.
- **No newlib needed.** Homebrew's `arm-none-eabi-gcc` has no C library, so `hal/stm32wl/libc_min/` supplies the string and float functions the firmware and ST's code call.
  - `make test` checks them against the host libm: worst relative error 2e-7.
  - The soft-float runtime comes from the compiler's own `libgcc`.
- **Linker script:** `hal/stm32wl/l1_flash.ld` is ST's STM32WLE5 script, with flash cut to 192 KB and a 4 KB stack.

## Putting it on the board

1. **Flash** `l1.hex` over SWD: STM32CubeProgrammer, or `openocd -f interface/stlink.cfg -f target/stm32wlx.cfg`, using the SWDIO/SWCLK pads (module pins 3 and 4).
2. **Provision** each balloon with its id and command key:
   ```bash
   python3 fw/tools/provision.py 0x0102
   ```
   - It writes `fw/build/provision/balloon_0102.hex`, a page at 0x0803F800. Flash it after `l1.hex`.
   - It also writes `balloon_0102.key`, which the ground station needs to sign commands. Never commit it.
   - An unprovisioned board reports `NOGO` and won't steer.
3. **Check on the bench:**
   - TX power into a dummy load. The RF switch (PA4/PA5) and the TCXO set-up follow RIOT's and Seeed's LoRa-E5 ports; the TCXO control voltage (1.7 V) is the one unconfirmed value.
   - The M10 answers the airborne-mode VALSET with UBX-ACK-ACK.
   - The ATGM336H's reply to `$PCAS11,5`. That sentence is not in the public CASIC v3.6 protocol, but Tier L floats inside the default model's limits anyway.
   - Settled from datasheets: GNSS_EN_N is PA0 (module pin 23). Battery, solar and temperature readings are scaled by the factory VREFINT calibration.
4. **Bench test, in this order:**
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
