# BC45 stage 3: power and ESC models (12 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


**Result: every stage 3 gate passes.** The models found three design faults, all fixed in the netlist. Two
gates first failed and the owner decided both (12 Dec 2026, below); no threshold was changed.

| Gate | Model | Result |
|---|---|---|
| Buck load: V5 2.21 A worst (incl. 0.5 A for accessories) of 3 A; inductor peak 2.65 of 3.5 A | `model/power_tree.py` | PASS |
| LDO dropout and junction temperature, every rail, battery and USB-only (board at 75 °C) | `power_tree.py` | PASS (hottest: TLV75533 on USB, 124 °C, with θJA added to the hot board) |
| Bootstrap supply at 2S (6.0 V): VBS 5.27 V vs FD6288 UVLO+ max 5.0 V | `power_tree.py` | PASS after fix 2 |
| Steady gate voltage at 4S LiHV (17.4 V): 17.28 V vs +20 V | `power_tree.py` | PASS |
| USB-only budget: 231 mA of 500 mA (was 506 mA with Wi-Fi) | `power_tree.py` | PASS after decision A |
| Transient: 2S empty, 4S full, 4S LiHV with punch sag; VTX switch-on 0.91 A; Wi-Fi bursts; USB-only | `model/power_sim.py` (ngspice) | PASS: V5 4.837–5.065 V, 3.3 V rails in band |
| Braking spikes 25 / 30 V: VBAT ≤ 30 V, gates ≤ 20 V | `power_sim.py` | PASS after fix 1: VBAT 24.2 V, gates 18.2 V at a 30 V spike |
| TI LMR33630 Eq. 6 output capacitance, 1.25 A step | `power_sim.py` | PASS: 28.9 µF needed, 32.8 µF effective |
| Dead time: gate turn-off 123 ns vs FD6288 200 ns | `model/esc_worst.py` | PASS |
| ESC heat at worst case (max RDS(on)), 110 °C limit, at the new rating | `esc_worst.py` | PASS after decision B: 108.5 °C steady, 109.2 °C burst |
| Model parity: the netlist still carries what the models assumed | `loop/check_model_parity.py` | PASS |

The transient results are saved in `evidence/power-sim/`. `power_sim.py --verify` reproduces them.

## Fixes the models drove (netlist updated; ERC 0 and net parity 0 again)

1. **Gate-supply resistor 10 Ω → 47 Ω (0805, C17714, Basic).**
   - With 10 Ω and 3.3 µF, a 30 V braking spike pushed the gate supply to 20.2 V (4S) and 20.5 V
     (LiHV), over the SiZ340DT's +20 V gate limit.
   - With 47 Ω it peaks at 18.2 V, and 18.5 V at 35 V. The 2S cost is 0.12 V.
   - This changes STAGE1's 10 Ω.
2. **Bootstrap capacitors 100 nF → 1 µF 25 V 0402 (C52923, already on the BOM).**
   - FD6288 bootstrap leakage is up to 270 µA. At full duty the high side holds for 120° of the
     electrical period.
   - AM32's low-RPM limiter allows full duty only above motor KV / 12 / (32 / poles) thousand
     eRPM, which is about 54 k for 1300 KV and 12 poles.
   - At that speed 100 nF drooped 0.8 V and fell under the driver's lockout at 2S.
   - **Bring-up rule: keep AM32's "low RPM power protect" enabled.**
3. **3V3_RF output network** checked under Wi-Fi bursts: no change needed.

## Decision A: USB-only budget (506 mA vs 500 mA). Owner: drop the Wi-Fi antenna

The worst case on USB alone is:
- flight controller 141 mA, with a flash erase;
- ESP32-C3 Wi-Fi transmit peak, 335 mA;
- SX1281, 30 mA.

The average in Wi-Fi mode is about 290 mA. Without Wi-Fi the peak is 210 mA.

Options:
- (a) Drop the Wi-Fi antenna. That also frees its 6 × 6 mm keep-out, the density risk from stage 2. ELRS
  updates then go through Betaflight passthrough.
- (b) Keep it, and document "Wi-Fi updates on battery or a ≥ 900 mA USB port". That needs the owner
  to accept a peak-over-limit case.

## Decision B: ESC current rating at worst case. Owner: re-rate to 10 A / 15 A

All four motors equal, flight cooling, VTX at 200 mW, the stage 1 board model (its ASSUME list
applies).

| Parts | 12 A steady, junction | 20 A for 3 s from cruise | Max continuous at 110 °C | 20 A burst that fits 110 / 125 °C |
|---|---|---|---|---|
| Typical RDS(on) (stage 1 basis) | 120 °C | 118 °C | 11.0 A | – |
| **Max RDS(on), 4S** | **133 °C** | **130 °C** | **10.0 A** | **0 s / 2.0 s** (15 A: 4.3 s / 12 s) |
| Max RDS(on) at 4.5 V gate, 2S | 162 °C | 159 °C | 8.5 A | 0 s / 0 s |

- The approved rating (12 A continuous, 20 A for 3 s) passed in stage 1 only with typical parts
  against 125 °C.
- PLAN.md's `esc_thermal` gate is 110 °C. At worst case the board supports **10 A continuous and
  15 A for 4 s** (4S).
- The model is coarse and pessimistic for short bursts. It puts the package-to-board rise
  (12 °C/W) on instantly, with no package heat capacity, and its convection and wire values are
  assumptions.
- Cruise alone holds the board at 79 °C. Only a bench test with a thermocouple settles it.

Options:
- (a) Re-rate to what passes at worst case: 10 A continuous, 15 A for 4 s.
- (b) Owner sets the gate at 125 °C. Even then the worst case gives 11.25 A continuous and 20 A for
  2 s.
- (c) Spend effort to keep 12 / 20 A:
  - a larger outline around the 25.5 mm holes;
  - 2 oz inner copper;
  - refine the model with a package thermal-mass term and measured data.

2S at 12 A is unusual for 2–3-inch motors. The 2S row is reported for completeness.

## What the decisions changed (12 Dec 2026)

**A: Wi-Fi antenna dropped.**
- Removed: chip antenna AE (RFANT3216120A5T), its 6.8 nH / 2.5 nH / 1.2 pF match and its footprint.
- The 6 × 6 mm copper-free corner is gone from the stage 4 plan.
- The ESP32-C3 RF pin now ends in 100 pF + 51 Ω (both already on the BOM), so an accidental Wi-Fi start
  drives a load, not an open pin.
- ELRS updates go through Betaflight passthrough on UART3.
- **Firmware rule (stage 7): build ELRS with auto Wi-Fi off.** The USB budget (231 mA) assumes the radio
  never transmits Wi-Fi.
- The battery transient cases keep the Wi-Fi bursts as margin.

**B: ESC rating per motor (replaces 12 A / 20 A for 3 s).**

> **Burst column replaced 24 Dec 2026 (owner, first boards): no burst.** 10 A per motor on 3–4S and 8.5 A on 2S, and only with air over the ESC (about 8 m/s
> and 6 m/s). The junction figures below are from an older model; use the ones in `study/RELEASE_r1.md`.

| Pack | Continuous | Burst | Worst-case junction (steady / burst) |
|---|---|---|---|
| 3–4S | 10 A | 15 A for 4 s | 108.5 / 109.2 °C |
| 2S | 8.5 A | 11 A for 4 s | 108.1 / 109.2 °C |

- 2S is lower because the gates see only about 5.7 V. The 2S figures use the 4.5 V maximum RDS(on) and
  4S switching loss, so they are pessimistic.
- Margins are thin (about 1.5 °C) and rest on the stage 1 board model's assumptions. **Bench rule:**
  thermocouple on the hottest half-bridge, 10 A on all four motors for 60 s and 15 A for 4 s, before flight.
  ***Replaced 24 Dec 2026: do not run this test.** The newer 3-D model puts it at 185 °C in still air, and the FETs' absolute maximum is 150 °C. Use the loaded test
  in `study/BRINGUP.md`, section 4.*
- **Firmware rule (stage 7):** set AM32's current limit and temperature limit to enforce the rating. *Replaced 23 Dec 2026 (owner): AM32 has no per-motor
  current to measure, so a temperature limit plus a Betaflight motor output cap; see `study/BRINGUP.md`, section 4.*
