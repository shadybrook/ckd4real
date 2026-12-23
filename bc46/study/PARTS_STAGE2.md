# BC45 stage 2: parts and reference circuits (11 Dec 2026)

All stock figures come from JLC's parts-search API, read on 11 Dec 2026 from the jlcpcb.com
origin. "Ref" says where each circuit is copied from.

## Reference designs used

Values are copied from these designs, or cross-checked against them. None of their design files
are copied into BC45 (see the licence note).

| Block | Reference | Status of the reference | Licence |
|---|---|---|---|
| Flight processor pin map | Betaflight `BETAFPVG473_V3` | Flown commercial AIO | GPL-3 (config only) |
| RTC6705 circuit | fishpepper **tinyFINITY** (`tinyFINITY.kicad_pcb` nets) | Built and flown (2019 blog) | CERN-OHL v1.2 |
| RTC6705 + SE5004L chain | OpenDrone **OpenAIO-Whoop** `vtx.kicad_sch` | Status "planned", **not built** | CERN-OHL-S-2.0 |
| ELRS ESP32-C3 + SX1281 | OpenDrone **OpenRX-Lite-UFL** | Status "alpha", **sold** | CERN-OHL-S-2.0 |
| SX1281 RF front end | **Semtech SX1280/1 datasheet Rev 3.2 §15.1** (reference-design BOM) | Vendor reference | Datasheet |
| ESC pinout | AM32 `SEQURE_4IN1_F421` (`Inc/targets.h`) | Flown commercial 4-in-1 | GPL-3 (config only) |
| ESC power / sense | OpenDrone **OpenAIO** (AT32F421 + 0.2 mΩ shunt + INA186A3) | "In progress", not built | CERN-OHL-S-2.0 |

**Licence note:** the OpenDrone and tinyFINITY designs are CERN-OHL. BC45 regenerates every
footprint and symbol from datasheets with our own scripts, and uses those designs only to compare
values and topology. If any of their files is ever copied in, BC45 inherits their licence terms.

## VTX: RTC6705 (U, QFN-40 6×6)

Pin by pin, from tinyFINITY; OpenAIO-Whoop agrees except where noted.

| Pin | Name | Connection | Source |
|---|---|---|---|
| 1 | SPI_SE | 1 kΩ to 3V3_VTX (SPI mode) | tinyFINITY R32. OpenAIO leaves it floating on the internal pull-up |
| 3, 4 | S, BX | NC (internal pull-high; unused in SPI mode) | Both |
| 5 / 6 / 7 | SPIDATA / SPILE / SPICLK | FC PC11 / PC10 / PA1, each through 1 kΩ in series | OpenAIO R80–R82 |
| 8, 9, 22, 30, 31, 32, 39 | Supplies | 3V3_VTX; 100 nF + 100 pF near the chip, 4.7 µF + 10 µF bulk | Both |
| 10 | VT_Mod | Video in through 1.2 kΩ (OpenAIO) / 3.3 kΩ (tinyFINITY) from a 4.7 µF coupling capacitor; bias 510 kΩ to 3V3, 560 kΩ to GND | Both. BC45 uses 1.2 kΩ, the newer value; the bench sets deviation |
| 11 | RF_VT2 | NC (no audio) | OpenAIO |
| 13–16, 18–21 | Audio | NC | OpenAIO |
| 17 | AVDD_6.5 | 3.3 kΩ to 3V3 + 1 µF | tinyFINITY R3 / C7; OpenAIO R90 |
| 23 | REG1D8_1 | 470 nF to GND | Both |
| 24 / 25 | XTAL1 / XTAL2 | 8 MHz crystal, 20 pF load, 33 pF to GND on each side | tinyFINITY. OpenAIO uses a 10 pF crystal with 15 pF caps |
| 26 | REG1D8 | **470 nF to GND** | tinyFINITY C19. OpenAIO leaves it NC; the flown design decouples it |
| 27 / 29 | CP / VT | CP–100 kΩ–VT; VT–1 µF–GND; VT–47 kΩ–4.7 µF–GND | Both (loop filter) |
| 28, 33, 38 + pad | GND | GND | – |
| 34 + 35 | PAOUT2 + PAOUT1 | Tied together (+13 dBm). DC feed: 1.2 nH to a 10 Ω / 10 pF node on 3V3. Then 3.3 pF series → attenuator | tinyFINITY C8 / L1 / R6 / C9 |
| 40 | LDD2V5 | 51 Ω from 3V3 + 1 µF | Both |

**3V3_VTX:** AP2112K-3.3, with EN = FC PC4 (`RTC6705_POWER_PIN`).

**Attenuator:** 22 dB π pad, 56 Ω – 300 Ω – 56 Ω (0402). This tunes the VTX power and is set on
the bench.

## VTX amplifier: SE5004L-R (QFN-20 4×4)

| Pin | Connection |
|---|---|
| 3 RFin | Through 10 pF DC block from the attenuator |
| 5 VREF | TPS7A20285 (2.85 V), EN = PC4, 4.7 µF |
| 8, 9, 18, 19, 20 (VCC1–3) | V5, with 100 pF + 1 nF per pin and 10 µF bulk |
| 10 DET | 1 kΩ to a test pad (no ADC pin left) |
| 13 RFout | Walsin RFBPF1608060K98Q1C band-pass filter (5.15–5.95 GHz) → U.FL |
| 1, 2, 4, 11, 12, 14–17, 21 | GND |

**Supply choice:** OpenAIO-Whoop runs VCC from the 1S battery. BC45 uses V5, because 4S is above
the 5.5 V maximum.

## ELRS: ESP32-C3FH4 + SX1281 (from OpenRX-Lite-UFL, pins = ELRS `Generic C3 2400`)

**ESP32-C3:**

| Pin | Connection |
|---|---|
| 1 LNA_IN | Wi-Fi π network: 1.2 pF to GND, 2.5 nH series, 1.2 pF to GND. Then **Walsin RFANT3216120A5T** chip antenna (OpenRX's 2450AT18A100E has 0 stock); the π values are a starting point, tuned on the bench |
| 2, 3 VDD3P3 | 2.0 nH from 3V3_RF + 1 µF |
| 5 GPIO1 | DIO1 |
| 6 GPIO2 | SX RESET, 10 kΩ pull-up |
| 7 CHIP_EN | 10 kΩ pull-up / 1 µF |
| 8 GPIO3 | BUSY |
| 9 / 10 / 12 / 13 | MOSI / MISO / SCK / NSS |
| 14 GPIO8 | LED data + 10 kΩ pull-up |
| 15 GPIO9 | BOOT pad + 10 kΩ pull-up |
| 27 U0RXD | FC PB10 |
| 28 U0TXD | FC PB11 |
| 29 / 30 | 40 MHz crystal (CJ17-400001010B20, 10 pF) with 15 pF caps; 24 nH in series on XTAL_P |
| 11, 17, 18, 31, 32 | 3V3_RF |

**SX1281** (Semtech reference §15.1 values; TCXO variant §15.2):

| Pin | Connection |
|---|---|
| 1 VR_PA | 10 nF |
| 2, 12 VDD_IN / DCC_FB | 15 µH (MLZ2012M150WT000) to DCC_SW + 470 nF + 10 nF |
| 4 XTA | 1 nF from the 52 MHz TCXO OW7EL89CENUNFAYLC-52M (TCXO on 3V3_RF) |
| 11, 15 VBAT_IO / VBAT | 3V3_RF + 100 nF |
| 22 RFIO | Semtech §15.1: C0 0.8 pF shunt → L1 3.0 nH series → C1 1.2 pF shunt → L2 2.5 nH series, with C4 0.5 pF across L2 → C2 1.2 pF shunt → C3 100 pF series → U.FL. OpenRX's 2450FM07D0034T integrated filter has 0 stock at JLC and LCSC |

**RGB LED:** SK6805-EC15 (1.5 × 1.5 mm, WS2812 protocol). VDD 3.7–5.5 V, so it is fed from V5
through a 1N4148WS (about 4.3 V). Data input VIH = 0.7 × 4.3 = 3.0 V, which 3.3 V GPIO meets.

**3V3_RF:** TLV75533PDQNR (as OpenRX), from V5.

## Parts table (JLC, 11 Dec 2026)

| Function | MPN | LCSC | Stock | Price |
|---|---|---|---|---|
| FC MCU | STM32G473CEU6 | C1342773 | 936 | 9.77 |
| Gyro | BMI270 | C2836813 | 23,666 | 2.39 |
| Baro | BMP581 | C5362283 | 18,580 | 2.21 |
| OSD | AT7456E (HTSSOP-28) | C82351 | 15,172 | 3.73 |
| Flash | W25Q128JVSIQ (Basic) | C97521 | 72,726 | 2.15 |
| 5 V buck | LMR33630BDDAR | C544370 | 6,585 | 1.00 |
| 3.3 V LDO (FC, ESC, VTX) | AP2112K-3.3TRG1 | C51118 | 12,002 | 0.17 |
| 3.3 V LDO (RF) | TLV75533PDQNR | C2861882 | 3,293 | 0.35 |
| 2.85 V VREF LDO | TPS7A20285PDBVR (SOT-23-5) | C2866495 | **170** | 0.24 |
| Current amplifier | INA186A3IDCKR (gain 100, 40 V common mode) | C2058245 | 454 | 0.69 |
| Shunt | 0.25 mΩ 2512 3 W (HoLRS2512) | C5127850 | 6,767 | 0.17 |
| TVS | SMBJ18A (stand-off 18 V, clamp 29.2 V) | C78412 | 6,264 | 0.06 |
| Gate-driver clamp | BZT52C18S | C173446 | 12,110 | 0.02 |
| Bootstrap diode ×12 | B0540WS (40 V) | C438009 | 2,540 | 0.02 |
| LED feed diode | 1N4148WS (Basic) | C2128 | 4.9 M | 0.01 |
| NTC ×4 | NCP15XH103F03RC | C77131 | 295,744 | 0.02 |
| ESC MCU ×4 | AT32F421K8U7 (QFN-32 5×5) | C2965611 | 4,194 | 0.82 |
| Gate driver ×4 | **FD6288Q** (Fortior, VCC 5–20 V) | C328453 | 4,396 | 2.54 |
| Half-bridge ×12 | SiZ340DT-T1-GE3 | C269268 | 4,027 | 0.83 |
| VTX modulator | RTC6705 | C913074 | **0, pre-order** | 1.03 |
| VTX amplifier | SE5004L-R | C210263 | 995 | 4.20 |
| 5.8 GHz band-pass filter | RFBPF1608060K98Q1C | C2442150 | 7,592 | 0.06 |
| ELRS MCU | ESP32-C3FH4 | C2858491 | 9,485 | 2.19 |
| ELRS radio | SX1281IMLTRT | C2151551 | 11,054 | 3.49 |
| 52 MHz TCXO | OW7EL89CENUNFAYLC-52M | C22434896 | 9,058 | 0.92 |
| 40 MHz crystal | CJ17-400001010B20 (1612) | C2875272 | 10,850 | 0.30 |
| 8 MHz crystal ×2 | 3225 8M 20PF 10PPM | C5181477 | 63,777 | 0.14 |
| Wi-Fi antenna | RFANT3216120A5T | C127629 | 14,791 | 0.12 |
| RGB LED | SK6805-EC15 | C2890035 | 252,589 | 0.10 |
| U.FL ×2 | U.FL-R-SMT-1(80) | C88374 | 363,561 | 0.10 |
| USB-C | TYPE-C-31-M-12 | C165948 | 197,836 | 0.19 |
| USB ESD | TPUSBLC6-2SC6 | C558442 | 13,829 | 0.05 |
| RF L 3.0 nH | LQW15AN3N0B00D | C269824 | 27,122 | 0.05 |
| RF L 2.5 nH | LQW15AN2N5B00D | C237342 | 20,894 | 0.07 |
| RF L 2.0 nH | LQG15HS2N0S02D | C18216 | 83,388 | 0.02 |
| RF L 1.2 nH | LQG15HS1N2S02D | C77105 | 24,679 | 0.02 |
| RF L 24 nH | LQW15AN24NJ00D | C341784 | 8,759 | 0.04 |
| SX DC-DC L 15 µH | MLZ2012M150WT000 | C383402 | 28,038 | 0.08 |
| 0.5 / 0.8 / 1.2 / 3.3 / 6.2 / 10 / 15 / 100 pF C0G | GRM1555C1H… | C77179 / C76988 / C76955 / C76968 / C82154 / C76946 / C76950 / C77177 | ≥ 4,189 | – |

**Rejected** (stock 0 at JLC): 2450FM07D0034T, 2450AT18A100E, XL-1010RGBC-WS2812B and
WS2812B-2020.

**JSM6288Q rejected:** JLC lists VCC 8–20 V, which fails at 2S (6.0 V).

## Still to read before the schematic is final

- **AT7456E datasheet:** typical application (video in/out, clamp, crystal 27 MHz?).
- **SiZ340DT:** PowerPAIR 3×3 land pattern, page 9 or later of the datasheet.
- **Exposed-pad sizes:** RTC6705 (datasheet p11), SE5004L (p7), FD6288Q, SX1281, ESP32-C3 and
  AT32F421K8U7, to pick the matching KiCad footprints.
- **AP2112K EN polarity vs Betaflight (resolved):**
  - Betaflight drives `RTC6705_POWER_PIN` **active-low**: `rtc6705Enable` sets IOLo,
    `rtc6705Disable` and init set IOHi (`drivers/vtx_rtc6705.c` lines 107, 205, 212).
  - The regulator ENs are active-high, so BC45 inverts with a 2N7002. PC4 drives the gate, with
    100 kΩ to 3V3 on PC4 so the VTX is **off until Betaflight enables it**.
  - The drain is VTX_EN, with 10 kΩ to 3V3_FC, feeding AP2112K (3V3_VTX) EN and TPS7A20285 (VREF)
    EN.
  - TPS7A20285 IN = 3V3_VTX, as in OpenAIO-Whoop.

## Read after the first draft

### SiZ340DT PowerPAIR 3×3 land pattern

Source: Vishay doc 63294 "Recommended minimum pad", read as top view, with doc 67698 for the case
outline. Coordinates are mm from the package centre, y down.

| Pads | Position (x, y) | Size (w × h) |
|---|---|---|
| 1 2 3 4 (G1, D1, D1, D1) | x = −0.975, −0.325, +0.325, +0.975 at y = +1.386 | 0.45 × 0.45 |
| 8 7 6 5 (S2, S2, S2, G2) | x = −0.975, −0.325, +0.325, +0.975 at y = −1.386 | 0.45 × 0.45 |
| 9 (S1/D2, switch node, E1 paddle) | (+0.025, −0.434) | 2.45 × 1.036 |
| D1 paddle (E2), numbered "2" | (+0.025, +0.671) | 2.45 × 0.562 |

- Gaps: pad rows to paddles 0.209 mm; between the two paddles 0.306 mm.
- Vishay keep-out: 3.5 × 3.5 mm for traces not connecting to the part. This becomes the
  courtyard.
- Orientation check: the case-outline bottom view puts paddle 9 (E1 = 0.99) next to pins 5–8 and
  the E2 paddle (0.52, pin-1 mark) next to pins 1–4. The land pattern's 1.036 pad is the E1 side.

### AT7456E (HTSSOP-28, datasheet AT7456E-S402-V1.1, pages 5–6 and 10)

| Pin | Connection |
|---|---|
| 1, 2, 13–16, 27, 28 | NC (13 = SYNC_IN on TSSOP: left open) |
| 3 DVDD, 21 AVDD, 24 PVDD | 3V3_FC, 100 nF each (3.15–5.25 V; DVDD up to 60 mA) |
| 4 DGND, 20 AGND, 23 PGND | GND |
| 5 CLKIN / 6 XFB | 27 MHz crystal. The typical circuit (Fig. 2) shows no load capacitors |
| 7 CLKOUT, 12 LOS, 17 VSYNC, 18 HSYNC | NC (not used by Betaflight) |
| 8 CS / 9 SDIN / 10 SCLK / 11 SDOUT | PB12 / PB15 / PB13 / PB14 |
| 19 RESET | 10 kΩ to 3V3_FC |
| 22 VIN | 0.1 µF AC coupling from camera video, 75 Ω termination to GND at the input |
| 25 SAG | Tied to VOUT (datasheet: if not used, connect to VOUT) |
| 26 VOUT | Gain 2 driver, about 1.3 V black level. Feeds 75 Ω series + 75 Ω to GND (matched load: 1 Vpp) → RTC6705 video network (4.7 µF + 1.2 kΩ). Standing load 1.3 V / 150 Ω ≈ 9 mA, same as the datasheet's 150 Ω test load |
| EP | AGND |

### Pin tables confirmed from datasheets (11 Dec 2026)

| Part | Pins |
|---|---|
| AT32F421K8U7 (QFN-32 5×5, Artery DS v2.02 fig. 4 and table 5) | 1 VDD, 2 PF0, 3 PF1, 4 NRST, 5 VDDA, 6 PA0, 7 PA1, 8 PA2, 9 PA3, 10 PA4, 11 PA5, 12 PA6, 13 PA7, 14 PB0, 15 PB1, 16 PB2, 17 VDD, 18 PA8, 19 PA9, 20 PA10, 21 PA11, 22 PA12, 23 PA13, 24 PA14, 25 PA15, 26 PB3, 27 PB4, 28 PB5, 29 PB6, 30 PB7, 31 BOOT0, 32 PB8, 33 EP = VSS/VSSA |
| FD6288Q (QFN-24) | 1–3 LIN1–3, 4 VCC, 6 COM, 9/10/11 LO3/LO2/LO1, 12/15/18 VS3/VS2/VS1, 13/16/19 HO3/HO2/HO1, 14/17/20 VB3/VB2/VB1, 22–24 HIN1–3, 5/7/8/21 NC. EP not described in the datasheet; tied to COM. The typical circuit needs **external** bootstrap diodes |
| BMI270 (LGA-14, Bosch DS Rev 1.3 table 22) | 1 SDO, 2 ASDx, 3 ASCx, 4 INT1, 5 VDDIO, 6 GNDIO, 7 GND, 8 VDD, 9 INT2, 10 OCSB, 11 OSDO, 12 CSB, 13 SCx, 14 SDx. 4-wire SPI: 2, 3, 10, 11 DNC; 100 nF on pins 5 and 8 |
| INA186A3 (SC-70-6 DCK, TI SBOS318) | 1 REF, 2 GND, 3 VS, 4 IN+, 5 IN−, 6 OUT. IN± absolute maximum 42 V. REF tied to GND (unidirectional) |
| TPS7A20285 (SOT-23-5 DBV) | 1 IN, 2 GND, 3 EN (500 kΩ internal pull-down), 4 NC, 5 OUT. ±1.5 % → 2.81–2.89 V, inside SE5004L VREF 2.80–2.90 |
| TLV75533PDQN (X2SON-4) | 1 OUT, 2 GND, 3 EN, 4 IN, 5 thermal pad (GND) |
| SK6805-EC15 | 1 DIN, 2 VDD, 3 DOUT, 4 GND |

### ESC block values (OpenAIO `esc_channel`, same AM32 pin groups `AT_B` and `AT_045`)

| Function | Values |
|---|---|
| Back-EMF | Phase → 10 kΩ → FBx; FBx → 1 kΩ → GND (1/11, 30 V → 2.7 V); FBx → 10 kΩ → FBCOMMON (PA1) |
| Gate resistors | 15 Ω on each HO and LO |
| Bootstrap | 100 nF VB–VS |
| Signal | NRST 10 kΩ + 100 nF; BOOT0 10 kΩ to GND; VDDA 10 Ω + 100 nF; PB4 ← MOTORn through 220 Ω |
| Battery sense (BC45 addition, SEQURE pinout) | PA6 = VBAT through 10 kΩ / 1 kΩ (AM32 `TARGET_VOLTAGE_DIVIDER` 110); PA3 = NTC 10 kΩ to 3V3_ESC + NCP15XH103 to GND; PA2 = 10 kΩ to GND |

### NTC pull-up fitted to AM32 (11 Dec 2026)

AM32 `Inc/ntc_tables.h` has a `SEQURE_4IN1_F421` table. A 10 kΩ B3380 NTC to GND with a **2.0 kΩ pull-up to 3V3** reproduces that table within 0.44 °C from 25 to 130 °C. Other pull-ups miss it: 2.2 kΩ is off by 4.6 °C and 1.8 kΩ by 5.0 °C. Script: `model/` (to add). Use 0402WGF2001TCE, C4109.

### Remaining parts, checked against JLC stock on 11 Dec 2026

| Use | Part | LCSC | Type | Stock |
|---|---|---|---|---|
| Gate resistor 15 Ω | 0402WGF150JTCE | C25083 | ext | 109 883 |
| DShot series 220 Ω | 0402WGF2200TCE | C25091 | base | 1 606 166 |
| NTC pull-up 2.0 kΩ | 0402WGF2001TCE | C4109 | base | 8 736 482 |
| VDDA / VCC 10 Ω | 0402WGF100JTCE | C25077 | base | 2 386 506 |
| FD6288 VCC 10 Ω | 0805W8F100JT5E | C17415 | base | 3 530 824 |
| 1 kΩ / 10 kΩ / 100 kΩ / 0 Ω | 0402WGF1001/1002/1003/0000TCE | C11702 / C25744 / C25741 / C17168 | base | > 1 M each |
| OSD crystal 27 MHz, 3225, 20 pF | X322527MSB4SI | C9008 | ext | 68 628 |
| VTX power inverter | 2N7002 SOT-23 | C8545 | base | 4 989 983 |
| Status LED | KT-0603G | C12624 | ext | 450 901 |
| 100 nF 50 V X7R 0603 | CC0603KRX7R9BB104 | C14663 | base | 36 M |
| 4.7 µF 16 V 0603 | CL10A475KO8NNNC | C19666 | base | 3.9 M |
| FD6288 bootstrap diodes (needed: FD6288 has none inside) | already chosen: B0540WS C438009 (table above); B5819WS C22624 (426 979) is the fallback | – | – | – |

The 20 pF load crystal needs 2 × 33 pF to ground, for about 20 pF with board stray. The AT7456E typical circuit shows no load caps, but its CLKIN/XFB is a plain Pierce oscillator, so keep the pads and fit them if bring-up shows a slow start. Still to find: 33 pF C0G 0402.

### Package and footprint decisions (from datasheet exposed-pad sizes, 11 Dec 2026)

| Part | Datasheet EP | Footprint |
|---|---|---|
| STM32G473CEU6 | UFQFPN-48, EP 5.6 | `Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm` (the KiCad symbol's own) |
| AT32F421K8U7 | QFN-32 5×5, D2/E2 3.20–3.30 (Artery DS v2.02 table 48) | `QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm` |
| FD6288Q | QFN-24 4×4, D1/E1 2.55–2.8 (Fortior DS V1.6 §2.2) | `QFN-24-1EP_4x4mm_P0.5mm_EP2.65x2.65mm` |
| SX1281 | QFN-24 4×4, D1/E1 2.55/2.60/2.65 (Semtech Rev 3.2 fig. 17-1) | `QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm` |
| ESP32-C3FH4 | QFN-32 5×5 | `QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm` (KiCad symbol's own; OpenRX uses the same) |
| RTC6705 | QFN-40 6×6, J/K 4.52/4.62/4.72 | `QFN-40-1EP_6x6mm_P0.5mm_EP4.6x4.6mm` |
| SE5004L | QFN-20 4×4, EP 2.50; Skyworks land metal 2.60 with 25 vias | `QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias` |
| AT7456E | HTSSOP-28, D1 6.20 REF, E2 2.75 REF (DS p38) | `HTSSOP-28-1EP_4.4x9.7mm_P0.65mm_EP2.75x6.2mm` |
| SiZ340DT | PowerPAIR 3×3 | generated: `BC45:Vishay_PowerPAIR-3x3_SiZ340DT` (table above) |

### Swaps made while drawing the schematic

- **3V3_RF regulator:** TLV75533**PDBVR** (SOT-23-5, C404027, 30 550 in stock) replaces the PDQNR
  (X2SON-4, 3 293). It is the same die and current, and both the KiCad symbol and the footprint
  are stock items. It is fed from LDO_IN (V5 or USB through the diode OR), so the receiver works
  on USB for binding and configuration.
- **ESP32 crystal:** Y201640MEBCX (40 MHz, 10 pF, 2016, C49158180, 2 142 in stock), which has a
  stock KiCad footprint. The CJ17 1612 (10 848 in stock) is the fallback but needs a new
  footprint.
- **SX1281 pin 5 (GND):** tied to GND as the datasheet says. OpenRX leaves it open.
- **Pin numbers:** SX1281 per Semtech table 2-1 (3 NRESET, 7 BUSY, 8 DIO1, 16 MISO, 17 MOSI,
  18 SCK, 19 NSS, 22 RFIO). The earlier note had BUSY and DIO1 right but did not list NRESET.

### More JLC parts (11 Dec 2026)

33 pF C0G 0402 0402CG330J500NT C1562 (basic, 1.6 M); 10 pF C1545; 1 pF C1550; 100 pF C1546;
10 nF C15195; 1 nF C14442; 470 nF 10 V C47339; 4.7 µF 10 V 0402 C23733; 1 µF 25 V 0402 C52923;
10 µF 10 V 0603 C19702; 10 µF 25 V 0805 C15850. Resistors 0402 (UNI-ROYAL): 47 k C25792,
510 k C11616, 560 k C132339, 1.2 k C25862, 3.3 k C25890, 51 Ω C25125, 56 Ω C25127, 300 Ω C25102,
75 Ω C25133, 4.7 k C25900, 22 k C25768. B0540WS C438009 (2 540 in stock; the board uses 12).
