# BC45 stage 1: part study (11 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


Status: **done, except for one requirement change that needs the owner's decision** (section 6).

Every claim below comes from a datasheet or source file I read today, or is marked **ASSUME**.

| Script | What it does |
|---|---|
| `study/check_pinmap_fc.py` | Pin-map gate |
| `model/esc_thermal.py` | Motor-controller heat model |
| `model/power_budget.py` | Power budget |

## 1. Flight processor pin map (STM32G473CEU6, 48 pins)

The full map is in `study/pinmap_fc.json`. `study/check_pinmap_fc.py` checks it against KiCad's own
pin list for the package. Every pin must exist, be used once, and offer the function it is given.
Result: **PASS, 42 of 42 I/O pins assigned, none spare.**

The map is copied from Betaflight's `BETAFPVG473_V3`, an all-in-one that already flies. There are
five changes:

| Pin | Betaflight's board | BC45 | Why |
|---|---|---|---|
| PA13 | PINIO1 (VTX power) | SWDIO | Keep the debug port for recovery |
| PC4 | LED1 | VTX power switch (`RTC6705_POWER_PIN`) | Betaflight's pit mode switches the whole VTX off (`vtxRTC6705SetPitMode`) |
| PA1 | Gyro clock input | RTC6705 SPICLK | The BMI270 has no clock input |
| PC10 | UART4 TX | RTC6705 SPILE (chip select) | The on-board VTX replaces the external-VTX UART |
| PC11 | UART4 RX | RTC6705 SPIDATA | Same |

**What's left for you to use:**
- UART1 and UART2, for a GPS or anything else
- LED strip, beeper and one status LED
- The I²C bus, which carries the BMP581 barometer

**Consequence:** no pin is left for the amplifier's power-detector output. It goes to a test pad
for bench calibration.

## 2. Motor controllers (AM32 on AT32F421K8U7)

BC45 copies the pinout of AM32's existing **`SEQURE_4IN1_F421`** target (`Inc/targets.h`,
hardware groups `AT_B` and `AT_045`). Stock AM32 firmware then runs on it, with no custom build.

| AT32F421 pin | Function | Source |
|---|---|---|
| PB4 | DShot input (TMR3 CH1) | `HARDWARE_GROUP_AT_B` |
| PA10 / PA9 / PA8 | High-side inputs, phases A / B / C | `AT_B` |
| PB1 / PB0 / PA7 | Low-side inputs, phases A / B / C | `AT_B` |
| PA0 / PA4 / PA5 | Back-EMF sense, phases A / B / C (comparator inverting input) | `AT_045`, `at32f421_cmp.h` |
| PA1 | Virtual neutral (comparator non-inverting input) | Decoded from `0x400000E5`: INPSEL = 01 = PA1 |
| PA6 | Battery voltage divider | `SEQURE_4IN1_F421` |
| PA2 | Current (no per-ESC shunt; 10 kΩ to ground, reads 0 A) | `SEQURE_4IN1_F421` |
| PA3 | 10 kΩ NTC: AM32 cuts power when the board is too hot | `USE_NTC` in `SEQURE_4IN1_F421` |
| PA13 / PA14 | SWD programming pads | Needed for the first flash |

**Gate driver: FD6288Q (Fortior datasheet V1.6) or the JSM6288Q equivalent.**

- **Inputs:** outputs follow the inputs ("输出与输入同相"), so AM32 needs no `USE_INVERTED_*`
  setting. VIH is 2.7 V minimum, so 3.3 V logic drives it.
- **Supply:** VCC is 5–20 V recommended, 25 V absolute maximum, with undervoltage lockout at
  4.2–5.0 V.
  - 4S full charge is 16.8 V, but braking spikes reach about 30 V.
  - So VCC comes from the battery through 10 Ω, clamped by an 18 V Zener with a 10 µF capacitor.
    This also keeps the transistor gates under their +20 V limit.
- **Dead time:** 200 ns built in.
- **Package:** the JSM6288Q datasheet on LCSC is a scanned image, so I could not read it as
  text. It is sold as the FD6288Q equivalent (62,188 in stock, $0.48). The genuine FD6288Q
  (4,396 in stock, $2.54) is the fallback. The package must be checked against the FD6288Q pin
  table before layout.

## 3. ELRS receiver (ESP32-C3 + SX1281)

BC45 uses the ExpressLRS layout **`RX/Generic C3 2400.json`**: no amplifier, 13 dBm fixed. In
ExpressLRS Configurator you pick **Generic ESP32C3 2.4Ghz RX**
(`Unified_ESP32C3_2400_RX`). That name came from a summary of the targets list, so confirm it in
the Configurator.

| C3 GPIO | Signal |
|---|---|
| 1 | SX1281 DIO1 |
| 2 | SX1281 RESET |
| 3 | SX1281 BUSY |
| 4 | SX1281 MOSI |
| 5 | SX1281 MISO |
| 6 | SX1281 SCK |
| 7 | SX1281 NSS |
| 8 | RGB LED, GRB addressable; strapping pin, 10 kΩ pull-up |
| 9 | Boot button pad (strapping pin) |
| 20 | Serial RX, from FC PB10 |
| 21 | Serial TX, to FC PB11 |

Updates go over Wi-Fi, or through Betaflight's passthrough on UART3.

## 4. Analog VTX (RTC6705 + SE5004L)

**RTC6705** (RichWave datasheet V0.2):
- 3.3 V (3.1–3.5 V), about 100 mA at 13 dBm. It gets its own switched 3.3 V regulator.
- 8 MHz crystal.
- SPI mode when SPI_SE = 1. The 3-wire SPI is LSB first, which matches Betaflight's
  `USE_VTX_RTC6705_SOFTSPI`, the same setup as the `MLTYPHF4` target.
- 5725–5865 MHz. Built-in amplifier: **+13 dBm with PAOUT1 and PAOUT2 joined**, +2 dBm from
  PAOUT1 alone.
- Video input: 75 Ω, 1 Vpp.
- Audio pins not used.
- **JLC stock: 0, pre-order about 11 days, minimum 9 pieces, about $0.99.**

**Amplifier: SE5004L-R** (Skyworks datasheet rev 1.9). 995 in stock at $4.20; the Tokmas clone
has 2,998 at $3.41.

| Property | Value |
|---|---|
| Gain | 32 dB typical |
| 1 dB compression point | 34 dBm typical |
| Supply | 3.0–5.5 V |
| Current | 300 mA idle, 600 mA at 26 dBm |
| VREF (enable) | 2.80–2.90 V, about 10 mA |
| Maximum RF input | +6 dBm |
| Second harmonic | −45 dBm/MHz |
| Power detector | 0.325 V with no RF, 1.0 V at 27 dBm |

**Signal chain:** RTC6705 (PAOUT1 + PAOUT2) → π attenuator → DC block → SE5004L → DC block →
U.FL.

**Attenuator:** 13 + 32 − 23 dBm (200 mW) = **22 dB**. The amplifier then sees −9 dBm, well under
its +6 dBm limit.
- Betaflight's two RTC6705 levels are MIN and MAX.
- If MIN behaves like the datasheet's +2 dBm mode, the antenna gets about 12 dBm (16 mW).
- **That is not proven.** The output must be measured on the bench, and the three 0402 attenuator
  resistors are the tuning knob.

**VREF:** needs a 2.85 V regulator with ±1.5 % accuracy, because a 2.8 V ±2 % part can drop below
2.8 V. I'll choose one by stock in stage 2.

**Pit mode** switches off the whole VTX through PC4, so the board stays cool on the bench.

## 5. Power budget and heat (`model/power_budget.py`, `model/esc_thermal.py`)

**Power budget**, from the 5 V supply. The 3.3 V regulators are fed from 5 V.

| Mode | 5 V current | Heat in the board |
|---|---|---|
| Pit (VTX off) | 0.38 A | 1.4 W |
| VTX 25 mW | 0.80 A | 3.8 W |
| VTX 200 mW | 0.93 A | 4.3 W |

**The 3 A buck has plenty of margin.** The amplifier's 300 mA idle current is the biggest single
heat source on the board.

**Motor-controller heat**, at 4S. Board 32×32 mm, 30 °C ambient, junction limit 125 °C.

| Result | AON7934 ($0.23) | SiZ340DT ($0.83) |
|---|---|---|
| Resistance, high / low side, typical at 10 V | 8.3 / ≈6.0 mΩ | 7.9 / 4.2 mΩ |
| Loss per motor at 8 A cruise | 1.51 W | 1.25 W |
| Loss per motor at 20 A | 9.3 W | 8.0 W |
| Board temperature at cruise (VTX 200 mW) | 80 °C | 75 °C |
| 20 A for 3 s, starting from cruise: junction | 129 °C ✗ | **118 °C ✓** |
| 20 A for 10 s: junction | 158 °C ✗ | 142 °C ✗ |
| 25 A for 3 s: junction | 158 °C ✗ | 142 °C ✗ |
| **Highest continuous current, all four motors** | 11.5 A | **12.25 A** |
| 12 transistors cost | $2.76 | $9.96 |

**Assumptions behind these figures:**
- Air cooling in flight: 60 W/m²K. Still air on the bench: 15 W/m²K.
- Battery and motor wires conduct heat away: 12 °C/W.
- Junction to board under each package: 12 °C/W.
- Switching edges 25 ns; PWM at 24 kHz.

These figures need a thermocouple on a real board.

## 6. Finding that needs your decision

**The requirement "4 × 20 A continuous, 25 A for 10 s" fails the model** on a board of this size,
even with the better transistors.

All twelve transistors share about 2 cm² of board. At 20 A on all four motors the board takes in
about 35 W, and air cooling alone cannot carry that away.

Commercial "20 A" all-in-ones are built the same way, so their rating is in practice a short-burst
figure.

**Recommendation:**
- Use the **SiZ340DT** (+$7.20 a board).
- **Re-rate BC45 to 12 A continuous per motor, with 20 A bursts up to 3 s.** A 3-inch quad
  averages about 5–8 A per motor (ASSUME), so this covers normal flying.
- AM32's NTC temperature limit protects against longer punches.

## 7. Parts added in stage 1 (JLC, 11 Dec 2026)

| Function | Part | LCSC | Stock | Price |
|---|---|---|---|---|
| VTX amplifier | SE5004L-R | C210263 | 995 | $4.20 |
| VTX amplifier (second source) | SE5004L-R (Tokmas) | C55090141 | 2,998 | $3.41 |
| Half-bridge × 12 | SiZ340DT-T1-GE3 | C269268 | 4,027 | $0.83 |
| Half-bridge × 12 (fallback) | AON7934 | C485677 | 114,948 | $0.23 |
| Gate driver × 4 (second source) | FD6288Q | C328453 | 4,396 | $2.54 |

**Still to pick by stock in stage 2:**
- 2.85 V VREF regulator
- four 3.3 V regulators: FC, ESC MCUs, ELRS, switched VTX
- current-sense shunt (about 0.25 mΩ, 2512) and amplifier (gain 100)
- 5.8 GHz output filter, if JLC stocks one
- 8, 40 and 52 MHz crystals
- U.FL connectors
- the addressable RGB LED
- 10 kΩ NTC thermistors

## 8. Risks carried forward

1. **The RTC6705 is pre-order only.** If JLC cannot get it, the VTX section cannot be built.
   That is the gate that decides the order date.
2. **Board density.** There are more than 20 chips and about 200 small parts. The stage 4
   placement gate decides between 32 × 32 and 35 × 35 mm, both with 25.5 mm mounting holes.
   6 layers are a fallback.
3. **RF can't be proven by simulation.** VTX power, harmonics and ELRS range need bench
   equipment.
4. **Heat must be measured.** The model's assumptions need a thermocouple on a real board.
