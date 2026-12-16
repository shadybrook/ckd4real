# Firmware-in-the-loop simulation plan

Status: plan only, 9 December 2026. Nothing below has been run. Every tool capability named here is **ASSUMED** until its first step checks it. Every result this plan produces is **ESTIMATED**, because it comes from models. A simulated hover is not flight evidence, and no stage here replaces the propellers-off bring-up in [FAB_CHECKLIST.md](../prototype/FAB_CHECKLIST.md).

The goal is to load real flight-controller firmware onto a virtual STM32H743, connect it to models of the gyro, baro, flash, receiver, and ESC, and fly a simulated quad with it. The fidelity grows in stages. Each stage has an entry condition, a product, and pass criteria. A stage that fails stays at that stage. Its criteria are not loosened to let it pass.

## What the board fixes for the firmware

VERIFIED from the step 3 netlist of `cad/Quad-FC-RevB.kicad_sch` ([board readback](../prototype/board-readback/README.md)). The firmware target and every simulated peripheral must use exactly this map.

| Function | MCU pins | Peripheral and notes |
| --- | --- | --- |
| Gyro, ICM-42688-P (U2) | PA5 SCK, PA6 MISO, PA7 MOSI, PC4 CS, PC5 INT1 | SPI1, on its own bus. INT2/FSYNC is tied to ground. |
| Baro, BMP390 (U3) | PB8 SCL, PB9 SDA | I2C1. CSB is tied high, so the part runs in I2C mode. SDO is low, so the address is 0x76. |
| Blackbox flash, W25Q128JV (U4) | PB12 CS, PB13 SCK, PB14 MISO, PB15 MOSI | SPI2. WP and HOLD are tied to VDD, so quad mode is off. |
| Motors M1 to M4 | PC6, PC7, PC8, PC9 | TIM3 or TIM8 channels 1 to 4, through 33 Ω today and 470 Ω after step 5. |
| ESC telemetry | PD2 | UART5 RX, J2 pin 6. |
| CRSF receiver | PD8 TX, PD9 RX | USART3, J3. |
| GNSS and compass | PC10 TX, PC11 RX, PB10 SCL, PB11 SDA | UART4, since USART3 is on the receiver pins, and I2C2. |
| Spare UART | PD5 TX, PD6 RX | USART2. |
| USB | PA11 DM, PA12 DP, PA9 VBUS sense through Q2 | OTG FS. |
| Battery and current ADC | PC0 `VMON_ADC`, PC1 `IMON_ADC` | ADC. These connect straight to the pads until the step 4 sense switch lands. |
| Status | PE2 buzzer, PE3 LED, PD12 spare TIM4 | |
| Clock and boot | PH0 and PH1 to the 8 MHz Y1 crystal, NRST, BOOT0 through R18 | |

### The four pin-type warnings as firmware rules

ERC reports four warnings, and each one becomes a firmware rule. The simulation checks each rule, so firmware that breaks one fails the run even if the strap itself is electrically fine.

1. **U2 pin 9, INT2/FSYNC, is tied to ground.** The firmware must not enable FSYNC or the external clock input. In the gyro model, writing that configuration returns frozen or tagged samples, and the run fails.
2. **U3 pin 5, SDO, is tied low.** The baro answers only at 0x76. The model ignores 0x77, so a driver that probes only 0x77 reports the baro missing, and the run fails.
3. **U4 pin 3, WP, is tied to VDD.** Writes are not protected by hardware. The firmware must not rely on WP for write protection, and must not issue quad-mode commands that would use the pin as IO2.
4. **U4 pin 7, HOLD/RESET, is tied to VDD.** A quad-enable or quad-IO command is a fault in the flash model. The firmware must stay in single-bit SPI mode.

## Choice of firmware and simulator

- **Firmware: Betaflight.** It matches the selected bench profile in [the rev-b README](../../../imports/rev-b-upload-2026-12-09/README.md): 1 kHz PID loop and bidirectional DShot300, with a separate 4 kHz benchmark. Build the STM32H743 target with a custom configuration that carries the pin map above. PX4 is the fallback only if Betaflight can't run on the simulator.
- **Virtual MCU: Renode** (Antmicro). Renode is **ASSUMED** to ship a platform description for the STM32H743. QEMU's mainline STM32 boards stop at the F4 series. If Renode's H743 description is missing or too incomplete to boot, the first fallback is to adapt a Cortex-M7 description with the H743 memory map. Second, run the closed loop on the firmware's own host simulation build (Betaflight SITL) and record that the virtual MCU stage did not pass.
- **Peripheral models:** Renode Python or C# peripherals for the ICM-42688-P, BMP390, CRSF receiver, and DShot ESC. They load the W25Q128 from a generic SPI NOR model if one fits its JEDEC ID and command set. Otherwise a small model covers it.
- **Flight dynamics:** a 6-degree-of-freedom rigid-body quad in Python, stepped in lockstep with Renode's virtual time. It extends the single-axis plant in `rev-b/model/control.py` to three axes, with the same motor lag, delay, quantization, vibration, and disturbance terms. Mass, inertia, motor constants, and propeller data stay **ASSUMED-MODEL** until the real frame and motors are measured.
- **Reference: Betaflight SITL** on the host, flying the same dynamics model with the same seed. It provides the trace that stage 1 is compared against.

## Stage 0: reference run on the host

Entry: none. This stage only needs the firmware source and the dynamics model.

1. Build Betaflight SITL at a pinned commit. Record the commit hash and the compiler version.
2. Connect it to the 6-DOF model through SITL's simulator interface. Feed CRSF-equivalent RC input from a scripted stick file.
3. Fly the fixed profiles below with seed `20261209`. Save every trace as CSV with a SHA-256 manifest, the same way the ngspice campaigns do.

Profiles: arm and hover for 60 s, roll, pitch, and yaw step responses, a throttle punch, a 5 s receiver loss, and a gust disturbance. Every profile runs at 1 kHz with DShot300. The 4 kHz benchmark runs once on hover and steps.

Pass criteria:
- Every profile reaches its stop time, and the traces contain no non-finite values.
- Hover holds altitude within ±0.25 m and attitude within ±2° for the last 50 s.
- A rerun with the same seed gives byte-identical traces.
- Failsafe triggers on the receiver loss and drops the motors to the configured failsafe level.

Product: `evidence/phase2/firmware-sim/stage0/`, holding the traces, the manifest, and the firmware and model versions.

## Stage 1: functional simulation on a virtual H743

Entry: stage 0 passed. The board does not need to change, because this stage abstracts the electronics: rails are ideal, pins switch instantly, and analog values are constants or scripted.

### 1a. Boot the virtual MCU

1. Confirm that Renode loads an STM32H743 platform, its RCC, flash, SRAM, timers, DMA, SPI, I2C, USART, ADC, and GPIO. Record which of these are models, stubs, or missing. Missing timer or DMA support for DShot is a stop that must be reported. Don't paper over it.
2. Write a board description, `sim/renode/quad-fc-revb.repl`, that pins U2, U3, U4, the receiver, and the ESC model onto the buses and pins in the table above.
3. Generate the Betaflight target configuration from the same pin table. Read back the generated configuration and compare it to the table line by line before building.

### 1b. Flash the firmware

The upload to the board is simulated at two levels.

1. **Image load.** Build the H743 firmware ELF and HEX at a pinned commit. Load the image into the modeled internal flash at `0x08000000` through Renode's loader. This is the equivalent of an SWD flash. Hold BOOT0 low, as R18 does, and confirm that the MCU fetches its stack pointer and reset vector from the image.
2. **Field update path.** After the image boots, model the user's own update path: a Betaflight configurator session over USB or the spare UART. Renode's USB OTG model is **ASSUMED** to be incomplete, so this step uses a virtual serial port for MSP. It covers CLI settings, a flash erase and blackbox write, and a reboot with the settings kept. The STM32 system bootloader (BOOT0 high, DFU) is out of scope for stage 1 and is listed as not simulated.

Pass criteria for 1a and 1b:
- The image hash read back from modeled flash matches the built file.
- The firmware reaches its main scheduler within 2 s of virtual time after reset.
- The CLI `status` command reports the gyro, baro, and flash as detected. The gyro WHO_AM_I read returns 0x47, the baro chip ID returns 0x60, and the flash JEDEC ID returns EF 40 18.
- Settings written over MSP survive a modeled reboot.
- None of the four strap rules is violated during boot or detection.

### 1c. Connect sensors and motors

1. **Gyro model:** it produces 6-axis samples from the dynamics model's body rates and specific force, at the configured output data rate. It adds the noise, bias, and vibration terms from the dynamics model, and raises INT1 on PC5 when data is ready. It rejects SPI clocks above the datasheet maximum.
2. **Baro model:** it produces pressure and temperature from the model's altitude, with conversion times that follow the selected oversampling. Reads before a conversion completes return the previous value.
3. **Receiver model:** it sends CRSF frames on USART3 at the protocol's rate from the scripted stick file. It stops on command to produce the receiver-loss case.
4. **ESC model:** it captures the four timer outputs, decodes DShot300 frames, and checks the CRC. It rejects a frame whose bit timing is outside its tolerance. Each motor command goes into the motor model in the dynamics. For bidirectional DShot, the model answers with eRPM telemetry on the same pin, as the protocol requires. If Renode can't turn the pin around in time, telemetry is fed through a side channel and recorded as such.
5. **ADC:** `VMON_ADC` and `IMON_ADC` read scripted constants that stand for a 4S pack and hover current.

### 1d. Close the loop

1. Step Renode and the dynamics model in lockstep at 1 µs of virtual time or finer around motor edges, with a coarser step allowed between events. The coupling layer records any sample it had to drop or repeat. Any such record fails the run.
2. Fly the stage 0 profiles with the same seed and stick file.

Pass criteria for 1c and 1d:
- Every DShot frame decodes with a valid CRC. Bit periods stay within ±5 % of 3.33 µs for DShot300.
- The PID loop runs at 1 kHz. The 99.9th-percentile loop period stays within ±5 % of 1 ms.
- Hover and the step responses follow the stage 0 trace. Attitude RMS difference stays within 1°. Step rise time and overshoot stay within 10 % of stage 0.
- The receiver loss triggers failsafe, with the same timing stage 0 recorded, to within one PID cycle.
- No motor frame commands spin while disarmed or during reset.
- Reruns are byte-identical.

Product: `evidence/phase2/firmware-sim/stage1/`, holding the board description, the generated target configuration, the firmware hash, traces, and a manifest.

## Stage 2: the actual netlist and electrical timing

Entry: stage 1 passed, step 4 (the west-side sense repack) passed its gate, and step 5 (motor corridor with 470 Ω and TMUX1511) passed its gate, merged as in step 6. Stage 2 work that doesn't need the merged board can start after step 4. That covers the sense-switch and ADC part. Motor timing waits for step 5.

### 2a. Generate the board description from the netlist

1. Export the netlist from the merged schematic with `kicad-cli`. Generate the Renode board description and the firmware pin configuration from it, not from the hand-written table.
2. Compare the generated files to the stage 1 files. Any changed pin, bus, or strap must be explained by the repack. Anything unexplained is a stop.
3. Check the four strap rules again against the merged netlist. If the repack changed a strap, its rule changes too, and that change is recorded.

### 2b. Supply and reset timing

Connect the saved ngspice traces to the virtual MCU instead of ideal rails. Rerun ngspice only where these traces don't cover a case.

1. **BEC cold start:** from `evidence/phase2/sim-review/bec-rating/` at the locked 3 A source, which has a 4 ms rise and ports at about 6 ms. Map the core rail to the H743's power-on and brown-out thresholds. Hold reset until the core rail crosses the threshold.
2. **650 µs and 200 µs dips:** from the accessory-power traces. The core must stay above 3.185 V, so the MCU must not reset. The receiver and GNSS port traces drive the receiver model's power. A port dip that the receiver can't ride through becomes a receiver loss in the simulation.
3. **Port short:** the TPS2553 current limit removes receiver power. The firmware must fail safe and must not command motors outside failsafe.

### 2c. Switch chips

1. **ADG7421F sense switch:** its model connects the battery and current pads to the ADC pins with 23 Ω maximum on-resistance. It opens when the input goes more than 0.1 V beyond either rail, and drives `SENSE_FAULT_N` low. Use the divider values locked in [LOCKED_RATINGS.md](../prototype/LOCKED_RATINGS.md). The ADC pins read the voltage the sense-front-end traces predict, not a constant.
2. **TMUX1511 motor isolation:** its model connects `Mx_CPU` to `Mx_ISOLATED` only while `DSHOT_LINK_EN` is high and the switch is powered. Unpowered, it blocks the motor lines with 2 µA maximum leakage at 3.6 V. Each motor edge passes through 4.5 Ω, the 470 Ω series resistor, and the declared ESC lead capacitance of 150 pF or less. The edge shapes come from the saved motor-series traces. The ESC model decodes those shaped edges.

### 2d. Gyro and baro timing

1. **Gyro power-up:** IMU_3V3 rises through the 4.7 Ω and 4.7 µF filter, modeled with 3.4 µF effective capacitance. The gyro answers SPI only after the datasheet start-up time. Firmware that probes earlier must retry, or the run fails. The datasheet values are entered with their source page.
2. **Gyro data path:** use the configured output data rate and the datasheet group delay. INT1 timing follows the data-ready behaviour. SPI clock and CS timing are checked against the datasheet limits, and the IMU SPI trace length is taken from `board-geometry.json` once step 6 writes it.
3. **Baro:** conversion times come from the BMP390 datasheet for the chosen oversampling and filter. I2C runs at the configured speed with the board's pull-ups.

Pass criteria for stage 2:
- The generated pin configuration matches the firmware build exactly, and every strap rule holds.
- Cold start: the MCU leaves reset only after the core rail is in its window. It detects all sensors on the first boot, and no DShot frame passes before `DSHOT_LINK_EN` is asserted.
- Both dips: no MCU reset, and attitude doesn't depart from the stage 1 trace by more than 1°. A receiver dropout, where the port traces predict one, ends in failsafe and a clean recovery.
- Port short: failsafe within the stage 0 timing, and no motor command outside failsafe.
- Sense: battery voltage reads within 1 % of the traced value. Current reads within 2 %. A sense fault is flagged within one ADC sample period.
- Motor isolation: during reset, while `DSHOT_LINK_EN` is low, and while unpowered, the ESC model sees no edge above its threshold. With the switch on and 470 Ω into 150 pF, every frame decodes, and pulse widths stay within 10 %, matching the locked rating.
- The closed-loop profiles still meet the stage 1 criteria with all of this connected.
- Halving the coupling step moves no hover or step metric by more than 1 %.

Product: `evidence/phase2/firmware-sim/stage2/`, holding the generated files, the ngspice trace hashes it used, the firmware hash, traces, and a manifest.

## What this does not cover

- RF range, antenna matching, EMI, or USB signal integrity.
- Thermal behaviour. The AP7361C via field is still step 9.
- Real ESC firmware behaviour beyond DShot decoding and eRPM telemetry.
- Flight safety. The first powered run is still propellers-off on a built board.

## Order of work, once released

1. Stage 0 on the host. It doesn't depend on the board.
2. Stage 1a: Renode's H743 coverage report. This decides whether stage 1 is possible at all.
3. Stages 1b to 1d.
4. Stage 2, sense and ADC parts, after step 4 passes.
5. Stage 2, motor timing and full netlist, after steps 5 and 6 pass.

No stage orders hardware, edits the frozen 512-draw hash, or relaxes a locked rating.
