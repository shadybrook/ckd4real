# Tier L: a locally built ₹3.5k balloon with sand ballast

The question: can the balloon be built from things sold in India, with no imported latex, and still carry a valve-or-ballast system, a solar panel, a battery and the LoRa relay for ₹3–4k?

**Yes: ₹3,467 per balloon with hydrogen (₹4,824 with helium).** Most of that is the flight board (₹1,790, assembled at JLC and landed). The envelope costs ₹100.

| | Tier A pico | **Tier L (this design)** | **Tier L+ (experimental)** | Tier B (original spec) |
|---|---|---|---|---|
| Envelope | imported 36" foil | **local LLDPE tetroon, 2.65 m** | **local LLDPE tetroon, 4.8 m** | imported 350 g latex |
| Altitude control | none | sand doser (no gas valve) | sand doser + printed vent valve | valve + sand |
| Float | ~12 km | ~12.5 km | 14.5–19 km, steered | 13–19 km, steered |
| Mass (no gas) | 57 g | 643 g | ~1.27 kg | 1,105 g |
| ₹ per balloon (H₂) | 2,960 | **3,467** | **≈ 4,100** | 10,567 |
| Jan coverage, 1 launch/day from Mumbai | 1.5 % | 1.4 % | **10.1 %** | 12.6 % |
| Jan coverage, 4/day | 5.9 % | 5.4 % | **22.2 %** | 23.2 % |

## The honest result

- **Tier L meets the price target with ballast, solar, battery and LoRa, but it covers no more than the ₹3k pico.** At a fixed ~12 km both drift with the wind, and most flights reach the border geofence or the sea within 1–2 days, before the sand matters. Tier L's advantages over the pico are a payload with real actuators, a local supply chain, and a stronger envelope. Foil party balloons often leak at the seams.
- **The sand only pays off if the balloon can also steer.** Tier L+ adds a printed vent valve and floats high enough (14.5–19 km) to reach the layers where the winds differ. The simulator puts it at **80–96 % of Tier B's winter coverage for ~40 % of the price**. It is experimental because its main risk is unverified: ordinary agricultural LLDPE film is not rated for the −75 to −85 °C of the tropical tropopause (16–17 km over India).

Coverage numbers come from `sim/fleet.py` (Tier L and Tier L+ are in `out/results.md`), using the same winds, geofence and forecast error as every other design.

## 1. Envelope: a tetroon you can make in a day

A **tetroon** is the tetrahedral balloon meteorologists used for constant-level flights. It is the easiest shape to make: take a tube of film, heat-seal one end, turn the tube 90° and seal the other end. That gives a tetrahedron with only two seals. From flat sheet it takes four straight seams.

| | Tier L | Tier L+ |
|---|---|---|
| Volume needed (H₂, full at float) | 2.19 m³ (12.5 km) | 13 m³ (~19 km) |
| Edge length *a* (volume = 0.118 a³) | 2.65 m | 4.8 m |
| Film area (1.73 a²) | 12.2 m² | 40 m² |
| Film mass, 20 µm LLDPE (18.4 g/m²) + seams | 230 g | 770 g |
| Film cost (~₹250/kg) + tape | ~₹100 | ~₹250 |

- **Film:** 15–25 µm LLDPE or LDPE agricultural or packaging film, sold by the kilo. Use clear film, not black: black overheats by day and dumps gas. Avoid recycled film, which has gels and pinholes.
- **Sealing:** an impulse sealer (₹2–4k, a one-time cost) over a long straight edge. Seal on a 10 mm overlap and add PE tape on top for strength.
- **Building it at home:** [HOME_BUILD.md](HOME_BUILD.md) has the cut sizes, a shopping list, seal practice, the air leak test and filling by weight. With tape, and the GFS-mean atmosphere over India, it comes out at 2.66 m and 259 g for a 12 km float, the same as the 2.65 m above.
- **Open appendix:** leave a 30 cm tube open at the bottom corner. As the gas expands on ascent, the envelope fills, and any extra gas spills out the bottom. **This is the "valve" for Tier L**: it cannot jam, freeze or leak, because it has no parts. The balloon floats where the film is full.
- **Gas:** hydrogen at ₹350/m³ against helium at ₹2,000/m³. A fill needs 0.75 m³ (Tier L) or 1.5 m³ (Tier L+). Hydrogen needs PESO-compliant handling and an open, ventilated launch site, as IMD's radiosonde stations do. H₂ permeates 20 µm PE at about 0.35 %/h, which the simulator includes.
- **Alternative envelope:** Indian meteorological latex. Pawan Rubber Products lists itself on IndiaMART as a 50-year supplier to meteorological departments (its own claim). Ask them for a quote on 300–600 g balloons. A local latex balloon flies the same L1 board and doser as Tier B, with no import.

## 2. Sand doser (3D-printed, `cad/doser.py`)

```
 hopper (250 g sand)
     │  funnel, steepest wall 55° (sand repose ~34°)
     ▼ offset outlet
 ┌─────────────────────┐
 │ rotor, 4 pockets    │◄── N20 gearmotor (D-shaft), driven by DRV8837 #1 on the board
 │ 0.62 g each         │    magnet in rotor ──► hall switch ──► HALL pad ──► MCU (PB9)
 └─────────────────────┘
     ▼ outlet 180° away
   spout → sand falls
```

- **Positive displacement and fails closed:** with the motor off, nothing can flow. A pocket fills under the hopper outlet and empties over the spout half a turn later. It can't leak sand on the bench, at night or during launch.
- **Dose:** 0.62 g per pocket, **2.49 g per revolution**. At 5–8 rpm (a high-ratio N20 at 3.3 V) that is 0.2–0.33 g/s, matching the simulator's 0.2 g/s.
- **Closed loop:** one magnet per pocket, so the board counts every pocket it empties. Combined with GPS altitude, that tells it how much sand is left with no load cell. See [VALVE_AND_BALLAST.md](VALVE_AND_BALLAST.md) §3; the same document has the vent valve for Tier L+ and latex balloons.
- **Prints:** `cad/stl/hopper_body.stl`, `rotor.stl`, `bottom_plate.stl` and `lid.stl`, 53 g of PETG or ASA in total. Don't use PLA, which goes brittle at −50 °C. Use three M2×10 screws, a 3×1.5 mm magnet, and the hopper ears for hanging. The board can be tied to the hopper, so it doubles as the payload frame.
- **Parametric:** change `SAND_G`, `POCKET_D` or `CONE_ANGLE` at the top of `cad/doser.py` and rerun. `cad/preview.html` is a rotating exploded view.
- **Sand:** dry, sieved 0.3–0.6 mm sand, oven-dried. Damp sand bridges and freezes. Fines jam the 0.25 mm rotor clearance.

### Firmware hook-up (what the board does)

```
every 60 s:
  w      = climb rate from GNSS altitude (or the optional I2C baro)
  w_des  = clamp(-(z - z_target) / 1000, -1, +1)   m/s
  if w < w_des - 0.8 and (last action was not "vent" or 20 min have passed):
      n = 1 pocket (2 if far below target)
      DRV_SLEEP=1; M1_IN1=1; M1_IN2=0       # forward
      wait for n hall edges (timeout 2x the expected time)
      if timeout: reverse 0.5 s, retry twice; then flag DOSER_JAM
      DRV_SLEEP=0
  Tier L+ only: if w > w_des + 0.8: open vent (M2) 15 s
  if DOSER_JAM and z < 5 km over land: cut down (CUT1, then CUT2)
```

This is the same controller the simulator flies (`fly()` in `sim/balloon.py`), so the numbers in `out/results.md` come from this logic. Ballast use in the simulator is about 50–60 g a day, so 250 g lasts 4–5 days for Tier L.

## 3. Flight board L1 (`hw/`)

A 56 × 40 mm, 4-layer board with every part on the top side, made for JLC Economic assembly. It is generated, placed, routed and checked by script: `python3 hw/build.py`. **KiCad DRC reports 0 errors and 0 unconnected items.** The output is in `hw/out/balloon-net-L1.kicad_pcb`, with Gerbers, JLC BOM and placement files in `hw/fab/`.

```
 solar 5 V ─► B5819W ─┐                    ┌─► DRV8837 #1 ─► M1A/M1B  (sand doser N20)
                      ├─ VSYS ─┬─ 5V6 1W zener (cold-Voc clamp)
 2x AAA L92 ─► AO3401A┘        ├─► AP2112K LDO ─► +3V3 ─► Wio-E5 (STM32WLE5 + LoRa, +22 dBm) ─► U.FL
   (ideal diode: on in the     │                        ├► ATGM336H GNSS (switched by AO3401A) ─► U.FL, active patch
    dark, can't be charged)    │                        └► 1M/1M dividers: VBAT, VSOL ─► ADC
                               ├─► DRV8837 #2 ─► M2A/M2B  (vent valve, Tier L+/B; leave empty for Tier L)
                               └─► 2x AO3400A ─► C1/C2 nichrome cut-downs (neck, payload line)
 pads: HALL (doser), I2C (optional baro), BOOT, SWD/UART header, 3 lacing holes
```

**Built for reliability:**
- **No switching regulator.** The LDO makes no switching noise near the GNSS or LoRa receivers and has fewer parts. At night it passes the cell voltage straight through.
- **No rechargeable cell.** Lithium-iron-disulfide primaries are rated to −40 °C, and the ideal-diode MOSFET keeps the solar panel from ever charging them. There is no LiPo to fail in the cold and no heater to power.
- **Two independent cut-downs on separate MOSFETs.** The gates are pulled down, so a reset or brown-out can't fire one.
- **GNSS power switch.** A latched-up GPS can be power-cycled, and the board saves 80 mW when it isn't needed.
- **Watchdog and brown-out reset** are on-chip in the STM32WL. The doser feedback catches jams; the cell and solar voltages are measured.
- **Solid ground plane** on inner layer 1 under all the RF. Both antennas are on U.FL connectors, so they can be changed without rework.

**Assembled cost (`hw/COST.md`):** about **₹2,540 each at 10 boards, ₹1,790 at 50, ₹1,640 at 200**, landed in India. That assumes 40 % customs and IGST and $1 = ₹88. The Wio-E5 module is 60 % of the parts cost.

**Check before ordering (marked VERIFY in `hw/board_spec.py`):**
1. The **Wio-E5 footprint** was drawn from the datasheet drawing (1.25 mm pitch, 2.3 mm pads). Compare it with Seeed's own KiCad library before paying.
2. The **ATGM336H pin map** assumes it is pin-compatible with u-blox MAX (that's the footprint used). Check it against the ATGM336H datasheet.
3. The STM32WLE5 **ADC and UART alternate functions** assumed here: PB3/PB4 as ADC inputs, and PA9/PA10 as USART1.
4. In JLC's placement preview, check the **rotation** of the SOT-23, SOT-23-5, SOD-123, SMA and WSON parts.
5. Check **JLC stock** of the Wio-E5. If they have none, hand-solder it (the pads are castellated) or consign it.

### Iridium add-on: S1 board and Tier S shepherds

Balloons that must report from anywhere get the **S1 board** (`hw/sat_spec.py`, `python3 hw/build.py S1`, fab files in `hw/fab-s1/`).
- **Board:** 40 × 29 mm, 4 layers, routed by the same script. **DRC: 0 errors, 0 warnings, 0 unconnected.** About **₹380 each at 50** (`hw/COST_S1.md`).
- **What it does:** charges a 1S LiPo from the panel (with a cold-charge cut-off), powers the L1 through its B+/B− pads, and switches a 5 V boost for a plugged-in RockBLOCK 9603. It also passes the L1's spare UART to the modem.
- **No L1 change:** the L1 board stays exactly as it is.

The full build of such a balloon, the **Tier S shepherd**, is 1300 g and about ₹34k, mostly the modem and its antenna. It now flies at WindBorne height, 16–20.5 km, like [Tier H](TIER_H.md). Wiring, message formats and aircraft avoidance: [COMMS.md](COMMS.md).

## 4. What it costs per balloon (`out/mass_cost.md`)

| item | g | ₹ |
|---|---|---|
| Tetroon envelope (local LLDPE) | 230 | 100 |
| Flight board L1, assembled | 7 | 1,790 |
| GNSS active patch + LoRa wire antenna | 11 | 210 |
| 2 solar mini-panels | 30 | 250 |
| 2× AAA Li-FeS₂ | 15 | 400 |
| Sand doser (print + N20 + hall) | 65 | 285 |
| Cut-downs, foam, parachute, line | 35 | 170 |
| Sand | 250 | 0 |
| Hydrogen, 0.75 m³ | — | 262 |
| **Total** | **643** | **₹3,467** |

**If most boards are recovered and reused** (each payload comes down on a parachute over India, labelled with a phone number), a flight costs about **₹1,700**: envelope, gas, cells and sand.

## 5. Test plan before the first flight

1. **Film cold test (₹500):** a strip of the film in dry ice (−78 °C) for 30 min, then bend and tear it. Any crack rules out Tier L+ with that film.
2. **Seam test:** fill a 1 m test tetroon with air to light pressure and leave it overnight, then repeat with H₂ and weigh it on a kitchen scale each day to measure the real leak rate.
3. **Doser:** run 250 g of sand through it on the bench, then 4 h in a freezer at −20 °C, and count dose per revolution against the hall pulses.
4. **Board bring-up:** program over SWD, read GNSS, transmit LoRa, drive both motors, fire both cut-downs into a resistor, and check the ideal diode with the panel shaded and lit.
5. **Tethered fill and lift check**, then a Phase 0 flight under the DGCA/AAI process in `docs/REGULATIONS.md`.
