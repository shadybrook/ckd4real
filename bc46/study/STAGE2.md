# BC45 stage 2: schematic (11–12 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


**Result:** `gen/bc45.py` generates the full schematic. All stage 2 gates pass:

| Gate | Result |
|---|---|
| KiCad ERC, errors | **0** (`cad/erc.json`) |
| Net parity: KiCad netlist vs Python netlist, every pin | **0 differences**, and no single-pin nets |
| Pin map vs `BETAFPVG473_V3` (`study/check_pinmap_fc.py`) | PASS, 42 of 42 I/O |
| Betaflight config draft vs netlist (`loop/check_bf_config.py`) | PASS, 34 pin defines |

ERC warnings that remain:
- 89 library-table notices. They go away once the PCB stage writes the `.kicad_pro`.
- 2 `pin_to_pin`: flash WP and HOLD tied straight to 3V3. This is Winbond's recommendation and is
  the same as Board C.

**Rebuild:** `python3 bc45/gen/build.py --stage sch` writes `bc45/cad/`, `bc45/bom/parts.csv` and
`bc45/loop/model_parity.json`.

## What is on the board

371 fitted parts in 83 BOM lines (56 of them Extended) and 276 nets. There are also 47 pads,
4 holes and 3 unfitted footprints.

| Block | Main parts |
|---|---|
| Flight controller | STM32G473CEU6, BMI270, AT7456E OSD, W25Q128, BMP581, USB-C |
| Power | 0.25 mΩ shunt + INA186A3, SMBJ18A, LMR33630 5 V, 3 × AP2112K (FC / ESC / VTX), TLV75533 (RF), TPS7A20285 (PA VREF) |
| ESC × 4 | AT32F421K8U7 (AM32 `SEQURE_4IN1_F421` pins), FD6288Q, 3 × SiZ340DT, NTC, back-EMF dividers, bootstrap B0540WS |
| VTX | RTC6705 → 22 dB π attenuator → SE5004L (about 200 mW) → 5.8 GHz band-pass filter → U.FL; pit mode cuts its power |
| ELRS | ESP32-C3FH4 + SX1281 + 52 MHz TCXO, Semtech §15.1 RF match → U.FL; Wi-Fi chip antenna; SK6805 status LED |

## Fixes the checks found while drawing

1. **ESP32-C3 VDD_SPI (pin 18).** It is a power *output*, and OpenRX ties it to 3V3. ERC flagged
   two power outputs on one net. Espressif's checklist allows an external supply, or the output
   mode with 1 µF at the pin. BC45 uses the output mode: own net, 1 µF. The ERC rule stays on.
2. **SX1281 pin 5** is GND in Semtech's table 2-1. OpenRX leaves it open; BC45 ties it to GND.
3. **SE5004L VREF** draws 10 mA (internal 2 kΩ). TPS7A20285 (300 mA) covers it.
4. **Shunt:** the HoLRS2512 is a two-terminal 2512, not a four-terminal Kelvin part. The INA186
   sense lines must leave from the inner pad edges. This is now a stage 5 check.
5. **TLV75533:** SOT-23-5 instead of X2SON (stock 30 550 vs 3 293; stock KiCad footprint). It is
   fed from LDO_IN, so ELRS works on USB for binding.

## Footprints made from datasheets (`gen/footprints_bc45.py`)

| Footprint | Source |
|---|---|
| SiZ340DT PowerPAIR 3×3 | Vishay 63294 + 67698 |
| YXC 2016 TCXO | YSO510TP p2 |
| Walsin 1608 band-pass filter | PI_RFBPF1608060K98Q1C p3 |
| Walsin 3216 antenna, with a 6 × 6 mm keep-out | ASC_RFANT3216120A5T p3 |
| BMP581 | Board C's own generator |
| Solder pads | 1.0 × 1.0, 1.6 × 2.4 (motor), 3.0 × 4.0 (battery) |

QFN exposed pads were matched to KiCad stock footprints from each datasheet (`PARTS_STAGE2.md`).

## Risks carried into stage 3 and 4

| Risk | Why | Gate that decides it |
|---|---|---|
| **Board density** | Rough area sum, using courtyards: about 1 660 mm² of parts against 2 048 mm² over both sides of 32 × 32 mm (about 80 %). Board C was far emptier. Likely levers: 6 layers, 0201 for RF and decoupling parts, dropping the Wi-Fi antenna (6 × 6 mm keep-out), or a slightly larger outline around the same 25.5 mm holes | stage 4 placement (courtyards, rf_isolation) |
| RTC6705 0 in stock | Pre-order, about 11 days, minimum 9 | stock gate; order before the board |
| TPS7A20285 stock 170, INA186A3 454, STM32G473 936, SE5004L 995 | Fine for prototypes, thin for a run | stock gate |
| Wi-Fi antenna | Needs a 6 × 6 mm copper-free area at the board edge. ELRS can also be flashed through Betaflight passthrough, so the antenna is optional | owner decision before stage 4 |
| 40 MHz crystal land | KiCad's generic 2016 land, not yet checked against the YXC drawing | stage 7 review |
| AT7456E crystal | Load caps fitted as DNP footprints (datasheet shows none) | bring-up |
| RF values | VTX attenuator, Wi-Fi π and VT_Mod resistor are bench-tuned starting values | bring-up |
