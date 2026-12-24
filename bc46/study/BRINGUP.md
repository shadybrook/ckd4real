# BC46 bring-up and flashing guide (BC46-FC + BC46-ESC, 21 Dec 2026)

Boards: FC `gens/fc7/hr`, ESC `gens/esc2/hr`, joined by J4 (8-pin JST-SH, 1:1 cable). This is a prototype
(PLAN.md section 6). The bring-up's job is to find out what the models got wrong, cheaply, and before anything
spins or radiates.

**Rule for this file:** every number here is quoted from a named repo file, given in brackets. Where the repo has
no figure, the text says so and tells you to measure and record it. Nothing is guessed. A bench supply that sits in
constant-current (CC) mode is a finding, not a nuisance: stop, and don't raise the limit to make it go away. A
supply in CC is the board asking politely. Smoke is the same request, made less politely.

Contents:
0. The programming gate (`loop/check_programming.py`) and the test pads it says are missing
1. Visual and continuity checks
2. Current-limited first power-up, rail by rail
3. Flashing: Betaflight (G473), AM32 (4 x AT32F421), ELRS (ESP32-C3 + SX1281)
4. ESC first spin
5. AT7456E crystal load caps (DNP)
6. VTX: the owner's legal duty

---

## 0. Programming gate: can you reach what you need?

```
python3 loop/check_programming.py                 # the real boards; prints the evidence, exit 0 = PASS
python3 loop/check_programming.py --selftest      # breaks copies in a temp dir; every break must FAIL
python3 loop/check_programming.py --fc <dir> --esc <dir> --json out.json
```

A pin counts as reached only if a **dedicated test pad** (footprint `BC46:Pad_*`, `bom: false` in netlist.json)
sits on it and **copper joins the pad to the MCU pin itself**, checked by pin number. The pin numbers come from
`study/g473ceu_pins.json` for the G473, gen/bc46.py's AT32F421 pin table, and the ESP32-C3 table in
`study/PARTS_STAGE2.md`. The pad also needs open solder mask, and no other part's courtyard over its centre.
A matching net name is not enough: an unrouted pad has the right name and no copper. Connector pins (J4) and
passive pads are printed as fallbacks and never counted.

### Result on 22 Dec 2026: **PASS, 37 of 37** (`--fc gens/fc9/ng_tp --esc gens/esc3/ng_tp`)

Run again on 23 Dec 2026 on the release pair, `gens/fc10/fin` + `gens/esc5/fin`: PASS, 37 of 37. No pad moved, so the table below holds.

The 10 missing pads were added (owner OK), all 1.0 x 1.0 mm. Board mm from the top-left corner, seen from the top:

| Board | Pad | Net | Label | Face | Spot |
|---|---|---|---|---|---|
| FC | P44 | UART3_TX (to the ESP32's U0RXD) | ERX | top | (35.6, 22.8) |
| FC | P45 | UART3_RX (from the ESP32's U0TXD) | ETX | top | (35.6, 24.6) |
| FC | P46 | VBAT | VB | top | (6.8, 16.6), 4 mm clear of other pads |
| FC | P47 | 3V3_RF | 3RF | top | (29.8, 27.4) |
| ESC | P48 / P49 | E1_NRST / E2_NRST | E1R / E2R | top | (27.0, 33.0) / (26.8, 7.6) |
| ESC | P50 / P51 | E3_NRST / E4_NRST | E3R / E4R | bottom | (14.8, 44.8) / (10.4, 11.0) |
| ESC | P52 | VBAT (after the shunt) | VB | top | (2.2, 40.4) |
| ESC | P53 | V5 | 5V | top | (25.8, 25.6) |

Every pad now carries its label in silk (`gens/fc9/fin`, `gens/esc3/fin`; pictures in `study/finish/`). Two share one: the
FC's two 5 V pads (`5V`) and, on the ESC's back, `E3D/C` = E3_SWDIO then E3_SWCLK, left to right as you look at that face.

BOOT0 (P31) is routed too. Not added: ESP_EN and 3V3_VTX, which the list below calls recommended, not required.
The table and proposal below are the 21 Dec record.

### Result on 21 Dec 2026: **FAIL, 27 of 37 required items reached, 10 missing**

This is a snapshot. Another session is still closing these boards' opens, so re-run the gate before you order.

| Group | Reached | Missing |
|---|---|---|
| FC SWD (STM32G473 U8) | SWDIO P28 (label DIO), SWCLK P29 (CLK), NRST P30 (RST), 3V3 P32 (3V3, bottom face), GND P16 / P19 (G) | none |
| ESP32-C3 (U16) | BOOT, GPIO9: P42 (RXB, bottom face) | **U0RXD (pin 27, net UART3_TX), U0TXD (pin 28, net UART3_RX): no pad** |
| FC rails | V5 P15 / P18, 3V3 P32, GND P16 / P19 | **VBAT** (only J4.1 and cap pads), **3V3_RF** (only C19 / C20 pads) |
| ESC SWD, each of 4 x AT32F421 (U18 / U20 / U22 / U24) | SWDIO / SWCLK: E1 P33 / P34, E2 P35 / P36 (top face); E3 P37 / P38, E4 P39 / P40 (bottom face); 3V3_ESC P41 (E3V3); GND P2 (BAT-) | **NRST on all four: no pad** (only the 0201 caps C99 / C114 / C129 / C144) |
| ESC rails | 3V3_ESC P41, GND P2 | **VBAT** (P1 is VBAT_IN, before the 0.25 mΩ shunt R1; J4.1), **V5** (only C9 / C10 / C11 pads) |
| Info, not in the verdict | | FC BOOT0 pad P31 **has no copper** (an island of 1 of 3 pads, matching the open in `gens/fc7/hr/drc.json`); no pad on ESP_EN or 3V3_VTX |

`--selftest` result: three breaks were each caught. P28's copper was cut (pad name still right): `SWDIO` FAIL.
P41 was removed: `3V3_ESC` FAIL on all four ESCs. P42 was removed: ESP `BOOT` FAIL.

### Proposal: test pads to add (for the session that owns `gen/` and the boards; not done here)

All of these use the same 1.0 x 1.0 mm `pad()` already used in gen/bc46.py for the other pads.

| Board | Net | Why it matters at bring-up | Suggested label |
|---|---|---|---|
| FC | UART3_TX, UART3_RX | Flash the ESP32-C3 directly with a USB-UART adapter while the G473 is held in reset (P30 to GND), so ELRS does not depend on Betaflight already working | `ERX`, `ETX` |
| FC | VBAT | A clip point for the meter during the power-up steps; today only J4.1, the 0.6 mm SH lead, is on VBAT | `VB` |
| FC | 3V3_RF | Measure the radio LDO U6; today only the 10 µF cap pads | `3RF` |
| FC | ESP_EN (recommended) | Reset the ESP32-C3 without cycling the whole board | `EEN` |
| FC | 3V3_VTX (recommended) | Proves U5 turns on and off with pit mode | `3VT` |
| FC | BOOT0, existing P31 | Route it: until then, DFU entry by pad is impossible and SWD is the only first-flash path | (routing, not a pad) |
| ESC | E1_NRST … E4_NRST | ST-Link "connect under reset" recovery, if a firmware ever locks out SWD | `E1R` … `E4R` |
| ESC | VBAT | Measure after the shunt; P1 is VBAT_IN | `VB` |
| ESC | V5 | Measure the ESC buck; today only the 22 µF cap pads | `5V` |

Owner choice: if you decide J4.1 or P1 is good enough for VBAT, that is a requirement change, so write it in
PLAN.md. Don't edit the gate to make it pass.

---

## 1. Visual and continuity checks (unpowered)

Equipment: a microscope or loupe, and a DMM with continuity and diode modes.

1. **Assembly against the BOM.** Both boards carry parts on both faces (JLC Standard PCBA, both faces: the
   plan's Phase 7 ORDER_NOTES).
   - Check that the DNP parts are empty: C38 and C39 on the FC (`bom: false` in `gens/fc7/hr/netlist.json`).
   - Check the orientation of every QFN, LGA and SOT: U8, U10, U12, U13, U14, U15, U16, U17 on the FC;
     U1, U2, U4 and U18–U25 on the ESC.
   - Check the polarity of D2 (B5819WS, the LDO_IN OR-ing diode).
   - Check that the U.FL connectors J2 (VTX) and J3 (ELRS) sit flat.
2. **Solder bridges** on the fine-pitch parts: the 0.5 mm QFNs (U8, U14, U16, U17, the four AT32F421 and four
   FD6288Q), and J4's 1.0 mm pitch leads. Pitches are in the footprint names in netlist.json.
3. **Rail-to-GND, unpowered**, red lead on the rail and black on GND (P16 / P19 on the FC, P2 on the ESC):
   - FC: VBAT (J4.1, the 0.6 mm SH lead the gate lists as a fallback), V5 (P15), 3V3 (P32), 3V3_RF (C19 / C20 pad), 3V3_VTX (C17 / C18 pad);
   - ESC: VBAT_IN (P1), V5 (C9–C11 pad), 3V3_ESC (P41), and every motor pad P3–P14.
   - The repo has no expected resistance for these. A near-zero reading is a short. Otherwise, write each value
     down and compare it across boards of the batch. The odd one out is your suspect.
4. **Phase pads to VBAT and to GND** (ESC P3–P14): a short means a shorted half-bridge FET. Find it now, not with
   a battery.
5. **Shunt:** P1 (VBAT_IN) to C6 or J4.1 (VBAT) beeps through R1 (0.25 mΩ). A DMM can't measure 0.25 mΩ; this
   only proves the joint isn't open.
6. **J4 cable:** pin n to pin n on all 8 pins (SPLIT.md: a 1:1 SH cable).
7. **SWD pads** (section 0): beep each pad to its MCU pin, if you can reach the pin under the microscope. The gate
   has checked the copper, but not the solder joint.

---

## 2. Current-limited first power-up, rail by rail

Apply power to **each board on its own first**, before J4 joins them.

**Where the expected currents come from.** `model/power_budget_result.json` (stage 1) models the all-in-one board
and lists each rail's loads. `model/power_tree_result.json` gives each LDO's worst current. `model/split_link_result.json`
gives the FC's own draw through J4 pin 1. These are model figures marked ASSUME in the source, not measurements:
the first good board's readings become the reference for the rest.

| Rail (regulator) | Load the model assumes | Source |
|---|---|---|
| FC 3V3 (U3) | 0.08 A (G473, BMI270, AT7456E, flash, baro); worst 0.141 A | power_budget `loads.fc`; power_tree `U3 … i_worst_A` |
| FC 3V3_RF (U6) | 0.09 A (ESP32-C3 with Wi-Fi off, plus SX1281) | power_budget `loads.elrs`; power_tree `U6 … i_worst_A` |
| FC 3V3_VTX (U5) | 0.10 A (RTC6705); worst 0.111 A | power_budget `loads.rtc6705`; power_tree `U5 …` |
| FC V5 (U2 buck) | camera 0.15 A, plus the PA when the VTX is on | power_budget `loads.camera`; split_link `fc_5v_A` |
| ESC 3V3_ESC (U4) | 0.06 A (4 x AT32F421); worst 0.08 A | power_budget `loads.esc_mcus`; power_tree `U4 …` |

### FC, step F1: USB only (no battery, no camera, no antenna needed: the VTX is off)

- USB feeds LDO_IN, so it powers 3V3 (U3) and 3V3_RF (U6) only. The power tree models these two "usb_only"
  cases; V5, the VTX and the camera stay unpowered.
- Use a USB power meter. The model's worst USB draw is **0.231 A, against a 0.5 A limit** (power_tree
  `usb_budget`). That worst case includes a flash erase.
  - A blank board should sit well under it.
  - At or over it, unplug and look for heat.
- Measure 3V3 at P32: 3.3 V nominal (TLV75533; `model/power_budget.py` uses 3.3 V). Measure 3V3_RF at the C19 /
  C20 pad, since there is no test pad.
- **The VTX is off by design:** R7 (100 kΩ) pulls the 2N7002 gate high, which holds VTX_EN low until
  Betaflight drives PC4 (gen/bc46.py; fw/BC46_G473/config.h). A blank G473 therefore can't start the VTX.
  - If 3V3_VTX (C17 / C18 pad) is up at this step, stop. The inverter is wrong.

### FC, step F2: bench supply into J4 pins 1 (VBAT) and 2 (GND), with an SH pigtail

- **Limit:** J4's VBAT pin is rated 1.0 A; the model's worst case is 0.823 A (split_link `check`). The
  pigtail and its crimp are part of this test.
- Set the CC limit to the **pit-mode figure** at each voltage (split_link `pit.vbat_pin_A`). That model counts a
  0.15 A camera. With no camera fitted, a healthy board draws less, so any trip of the limit is a real fault.

  | Supply | CC limit = pit-mode model | Pack it stands for |
  |---|---|---|
  | 6.0 V | 0.303 A | 2S empty |
  | 7.4 V | 0.246 A | 2S nominal |
  | 12.0 V | 0.152 A | 4S empty |

- Order: start at 6.0 V, then 7.4 V, then 12.0 V. The full input range is 6.0–16.8 V (PLAN.md section 2); go to
  16.8 V only after 12.0 V is clean.
- At each step, measure:
  - V5 at P15 / P18: inside **4.837–5.065 V**, the band the stage 3 transient model held (STAGE3.md);
  - 3V3 at P32, and 3V3_RF.
- Touch-test U2 (the buck) and the LDOs. power_tree puts the hottest LDO at a 96.5 °C junction (U3 on battery), so
  "warm" is expected. "Too hot to touch on an idle board" is not.

### FC, step F3: VTX on (only after section 3 and section 6)

- Fit a 5.8 GHz antenna or a 50 Ω load (the feed impedance in PLAN.md's `rf_feed` gate) on **J2** first. The SE5004L must never drive an open U.FL.
- Enable the VTX at its lowest level from Betaflight. Expected FC draw at 7.4 V (split_link):
  - **0.568 A at 25 mW**;
  - **0.668 A at 200 mW**;
  - the worst case, 0.823 A, is at 6.0 V and 200 mW.
- Check 3V3_VTX against the RTC6705 supply range, 3.1–3.5 V (STAGE1.md section 4). Check VREF_PA (U7) for 2.85 V
  ±1.5 % (STAGE1.md).
- **PA detector P43 (label DET):** reads 0.325 V with no RF and 1.0 V at 27 dBm (SE5004L datasheet, STAGE1.md).
  It sits behind 1 kΩ R43. This is a relative check only: STAGE1 says output power must be measured.

### ESC, step E1: bench supply into P1 (VBAT_IN) and P2 (GND), no motors, no J4

- **No battery-side idle figure for the ESC board alone is on file.** What is on file:
  - 3V3_ESC typical 0.06 A, worst 0.08 A (power_tree `loads`);
  - the 18 V Zener branch draws 6.5 mA only at 17.4 V (power_tree `zener_steady`), so it is off at low voltage;
  - the FD6288Q quiescent current is not on file.
- Start at 6.0 V with the CC limit at **0.08 A**. If the supply sits in CC with the voltage pulled down:
  1. stop, and feel for heat;
  2. if nothing is hot, measure the real idle current on that board, record it here, and use it as the limit
     for the rest of the batch.
- Measure:
  - V5 at the C9 / C10 / C11 pads, inside **4.837–5.065 V** (STAGE3.md);
  - 3V3_ESC at P41, 3.3 V nominal.
- Then go to 7.4 V and 12.0 V (split_link's pack points), and measure again at each.
- The gate driver needs at least **5.73 V** of battery to drive the gates (power_tree `bootstrap.vbat_min_for_drive`).
  Never spin a motor below it.

---

## 3. Flashing

JLC does not flash firmware (PLAN.md section 2). Flash each board **before stacking**: the ESC SWD pads sit on
both faces, E1 / E2 on top and E3 / E4 on the bottom. Power the target from its own supply, and connect the
probe's target-voltage pin to the board's 3V3 pad as a reference only. Don't feed 3V3 from the probe into a board
that is already powered.

### 3a. FC: Betaflight on the STM32G473

- **Target:** `fw/BC46_G473/config.h`, a draft that has not been built yet (its own header: "stage 6 builds it").
  - It is based on Betaflight's `BETAFPVG473_V3`, and builds as `FC_TARGET_MCU STM32G474`, as that target does.
  - `loop/check_bf_config.py` checks it against the netlist; run it first.
  - Build it as a custom config in a Betaflight source tree: put it in the config tree as `BC46_G473/config.h`,
    then build that config. Check the exact make syntax against the Betaflight version you use; this repo doesn't
    pin one.
- **First flash, over SWD** (P28 SWDIO, P29 SWCLK, P30 NRST, P32 3V3, P16 / P19 GND), with an ST-Link and
  STM32CubeProgrammer or OpenOCD. Power the board from USB, as in step F1.
  - The other route is DFU over USB-C, with BOOT0 (P31, label BT0) held to 3V3 (P32) at power-up; R9 (10 kΩ)
    pulls it low otherwise (gen/bc46.py).
  - **P31 has no copper today** (section 0), so until it is routed, use SWD.
  - After Betaflight runs, the Configurator reboots the board into DFU itself for updates.
- **First of all: the main crystal Y1 (8 MHz) must start**, on several power-ups, cold and warm. Its traces are longer than the length check likes (HSE_OUT
  7.8 mm, HSE_IN 8.1 mm; approved by the owner on 23 Dec 2026), and only a built board can prove them.
- **First boot checks in the Configurator:**
  - it detects the gyro (BMI270), baro (BMP581), flash (W25Q128) and OSD (AT7456E on SPI2);
  - the VBAT reading matches the bench meter (`vbat_scale` 110: 10 k / 1 k);
  - the current reading matches the supply's ammeter (`ibata_scale` 250: 0.25 mΩ x INA186A3 gain 100 =
    25 mV/A). That needs the ESC joined by J4, because the shunt is on the ESC.
  - Serial RX is UART3, CRSF (PB10 / PB11). All values: config.h.
- **Motor map:** MOTOR1–4 = PB0 / PB1 / PB6 / PB9 (config.h) → M1_FC … M4_FC (gen/bc46.py) → E1–E4_DSHOT on J4
  pins 5–8 (SPLIT.md). Confirm it in the Motors tab, with props off. A motor that spins in the wrong corner can
  still fly, very briefly.

### 3b. ESC: AM32 on each AT32F421 (target `SEQURE_4IN1_F421`)

The BC46 ESC copies the pinout of AM32's `SEQURE_4IN1_F421` (STAGE1.md section 2, PARTS_STAGE2.md), so stock AM32
firmware runs on it, with no custom build.

1. **One-time bootloader over SWD, per MCU** (PLAN.md section 2: "a one-time bootloader flash with an ST-Link").
   Power comes from the bench supply on P1 / P2, as in step E1. Connect:
   - 3V3_ESC P41 (E3V3) as the reference, shared by all four;
   - GND P2;
   - then each MCU's pair in turn:

   | ESC | MCU | SWDIO | SWCLK | Face |
   |---|---|---|---|---|
   | E1 | U18 | P33 (E1D) | P34 (E1C) | top |
   | E2 | U20 | P35 (E2D) | P36 (E2C) | top |
   | E3 | U22 | P37 (E3D) | P38 (E3C) | bottom |
   | E4 | U24 | P39 (E4D) | P40 (E4C) | bottom |

   - Use AM32's AT32F421 bootloader built for **input pin PB4**: PB4 is the DShot input (STAGE1.md, `AT_B`).
   - Use a flashing tool that has an AT32F421 flash algorithm. An ST-Link is only the probe, and not every tool
     knows Artery parts. Confirm yours does before the boards arrive.
   - **There is no NRST pad** (section 0). A blank part connects without reset, but a part whose firmware has
     turned SWD off can only be recovered through the 0201 reset caps C99 / C114 / C129 / C144. That's why NRST
     pads are on the proposal list.
2. **Main firmware:** `SEQURE_4IN1_F421`. Flash it through the bootloader: join J4, run Betaflight on the FC, then
   use the AM32 configurator's ESC passthrough over the FC's USB. You can also flash it over SWD in the same
   session as the bootloader.
3. **Settings, before any spin** (section 4): low-RPM power protect **on**; the temperature limit at **70**; motor
   direction per corner.

### 3c. ELRS on the ESP32-C3 + SX1281

- **Target:** "Generic ESP32C3 2.4Ghz RX" (`Unified_ESP32C3_2400_RX`, layout `RX/Generic C3 2400.json`). Its pins
  match (STAGE1.md section 3). STAGE1 says the name came from a summary of the targets list, so confirm it in the
  ExpressLRS Configurator.
- **Build option:** automatic Wi-Fi **off**. That is the stage 3 firmware rule: the Wi-Fi antenna was removed
  (decision A), and the 0.231 A USB budget assumes the radio never transmits Wi-Fi (STAGE3.md). So there are no
  Wi-Fi updates on this board.
- **Antenna first:** fit the 2.4 GHz antenna on **J3** before ELRS runs. The SX1281 transmits telemetry at 13 dBm,
  fixed (STAGE1.md section 3).
- **First flash, through Betaflight passthrough on UART3** (STAGE3.md decision A):
  1. Betaflight is already on the G473 (3a).
  2. Short **P42 (RXB, bottom face) to GND** (P16 / P19) and plug in USB. GPIO9 low at power-up puts the ESP32-C3
     in its ROM download mode; R47 (10 kΩ) pulls it high otherwise.
  3. In the ExpressLRS Configurator, choose the Betaflight passthrough method and flash.
  4. Remove the short and power-cycle the board.
- A blank ESP32-C3 has no ELRS firmware to answer a "reboot to bootloader" request, which is why the boot pad is
  needed on the first flash. Later updates go through passthrough without the pad.
- **Bind:** set a binding phrase in the build. In Betaflight, check that the Receiver tab shows channels from the
  transmitter.
- **No direct-UART path today.** UART3 has no pads (section 0), so if the G473 won't run, ELRS can't be flashed.
  That is the reason for the `ERX` / `ETX` pads on the proposal list.

---

## 4. ESC first spin: bench supply, current limit, props off

Why so careful: the bootstrap capacitors (now 1 µF) were sized for AM32's low-RPM limiter (STAGE3.md, fix 2).
- AM32 allows full duty only above KV / 12 / (32 / poles) thousand eRPM: about 54 k for a 1300 KV, 12-pole motor.
- At that speed the old 100 nF caps drooped 0.8 V and fell under the FD6288's lockout at 2S.
- **So: keep AM32's "low RPM power protect" enabled** (STAGE3.md bring-up rule). It is what keeps a stalled or
  slow motor from asking the bootstrap for more than the model proved.

Steps:
1. FC and ESC flashed (section 3), joined by the 1:1 J4 cable, four motors on, **no propellers**.
2. Bench supply on P1 / P2 at 7.4 V (2S nominal), above the 5.73 V gate-drive minimum (power_tree).
3. **Current limit:** the repo has no no-load motor current. Take the no-load current at the test voltage from
   **your motor's own datasheet** and set the CC limit there.
   - A desync or a shoot-through then pulls the supply into CC instead of burning a FET.
   - Raise the limit only after a clean run, and write the value you used here.
4. AM32 settings (AM32 configurator over Betaflight passthrough):
   - **low RPM power protect on**;
   - **your motor's real KV and pole count, on every ESC, before any spin.** The low RPM protect works from them. AM32 falls back to 2000 KV. Set too high, it
     holds the motor back; set too low, it protects less, and at 20 KV or under it switches itself off (AM32 2.22 `main.c`);
   - **temperature limit 70, and never lower:** AM32 2.22 treats any value under 70 or over 140 as off (its `main.c`). Each ESC has its own NTC
     on PA3 (STAGE1.md);
   - **max ramp 1 % per ms on every ESC** (`max_ramp` 10 in the firmware; its default is 160, 16 % per ms). Leave it there until the jab test below has passed;
   - in Betaflight, `dshot_edt = ON`, so each ESC's temperature can be read;
   - bidirectional DShot on, matching Betaflight.
5. Betaflight Motors tab: spin each motor alone at the lowest slider step that turns it. **The sliders ignore the output cap** (Betaflight 4.5.2 source: they
   run to full output), so keep them low, and never touch them with propellers on. Check:
   - the motor number matches the corner;
   - the direction;
   - eRPM telemetry shows (bidirectional DShot).
   - Then all four together.
6. Watch the supply. If it hits CC, stop, power down, and find out which channel is responsible.
   - **No-propeller scope check:** fan on the ESC, and an oscilloscope from a motor phase to ground (how: the loaded test below). Check all 12 phases, stop if any peak passes 24 V,
     and note the worst one for the loaded test.
7. **Stay on 2S (8.4 V at most) until the loaded test below has passed on 2S.** No 12.0 V step here any more: on 3S and 4S the low-side FETs may ring
   up to their 30 V limit, and only an oscilloscope can tell.

**How the ESC rating is held (owner, 23 Dec 2026, first boards): AM32's temperature limit plus a Betaflight motor output cap, with a
total-current warning.**
- **Rating per motor since 24 Dec 2026 (owner): 10 A on 3–4S, 8.5 A on 2S, and no burst.** The old 15 A and 11 A bursts are gone. The rating needs air: about
  8 m/s for 10 A on 4S and 6 m/s for 8.5 A on 2S. In still air stay at 5 A or less.
- STAGE3.md's rule to use AM32's current limit cannot work: each AT32F421's current input PA2 has "no per-ESC shunt; 10 kΩ to
  ground, reads 0 A" (STAGE1.md). The board has one shunt for all four motors.
- **The rating is motor current, not battery current.** The board measures only battery current, for all four motors together. With the output capped, a motor
  carries more than its share of that reading: motor current = display / 4 / (cap / 100). So the display may show at most **4 x 10 A x cap / 100**: 40 A at a
  cap of 100, 28 A at a cap of 70 (2S: 34 A and 24 A). Raising the cap until the display shows 40 A overloads the FETs: 160–220 °C in the 3-D model if held, even with a
  fan, for motors that would draw 20–30 A uncapped.
- **Betaflight motor output cap (`motor_output_limit`, 1–100 %): the only per-motor guard.** Set it only in the loaded test below, with its fan and its stops.
  - **It belongs to one pack size and one motor and propeller.** At the same cap the current rises with the square of the voltage (estimate): 8.5 A on 2S
    becomes about 19 A on 3S and 34 A on 4S. Fly only the cell count the cap was set for. Test again after any change of motor, propeller or pack.
  - **It does not stop short spikes.** In the flight model a quick throttle jab on a capped 4S pack still pulls about 30 A in each motor for a few milliseconds,
    while the propeller speeds up. The heat is fine; the voltage spike has to be seen on the oscilloscope (jab test below).
  - **It is stored per PID profile.** Set the same cap in every profile, or changing profile in flight removes it.
- **AM32 temperature limit: a backup only. It guards the board against slow overheating, not one motor's FETs.** In the 3-D model one motor at 30 A
  passes 150 °C in 0.25 s while the sensors move 0–1 °C. The sensors TH1–TH4 sit beside their MCUs on the top
  face, 11.4–20.4 mm from their own FETs on the bottom face. TH1 is nearer to E3's FETs (16.7 mm) than to E1's (20.0 mm).
  - **Set it to 70 °C.** In the 3-D model the sensors read 22–40 °C below the hottest FET, so 70 is 110 less the worst gap. It is also the lowest value
    AM32 accepts.
  - **It cuts hard:** one degree over the limit, AM32 drops the allowed output to a quarter, and to nothing 10 degrees above the limit. In flight that is a loss of lift, not a gentle
    warning. Set Betaflight's `osd_esc_temp_alarm` to 60 so the display warns first.
- **Total-current warning: set it on the radio, not in Betaflight.** Betaflight 4.5.2 and master have no alarm on total current. `osd_esc_current_alarm` is per
  ESC and would read 0 A here; `osd_cap_alarm` counts mAh used. Betaflight does send the INA186 total to the radio (CRSF battery frame).
  - Check first that the radio shows the current and that it matches the supply's ammeter.
  - Then set a radio alarm on that value, **with a delay of about 1 s**: above 40 A x cap / 100 (28 A at a cap of 70). On 2S: above 34 A x cap / 100. A flat 40 A
    alarm is too late for a capped motor. Without the delay, normal throttle jabs set it off: they pass the limit for a tenth of a second or so.
  - Put the current draw on the video display too. It is a number only, with no alarm.
  - It only warns. Three idle motors can hide one overloaded motor, so it does not replace the output cap.
- **Not covered: a sudden jam or overload of one motor.** Nothing on this board sees it in time, and the temperature limit can miss a short burst. Current
  sensing per motor is an idea for the next revision, not an approved change.

**Before flight: the loaded test (new 24 Dec 2026).** It replaces STAGE3.md's bench rule. **Do not run the old one** (10 A for 60 s, then 15 A for 4 s): in the
3-D model it ends at 185 °C in still air and 152 °C with a strong fan. The FETs' absolute maximum is 150 °C.

Set up:
- A secured test stand, with the flight motors and propellers. Nobody in the propellers' plane; a way to cut the battery from a distance.
- **A strong fan, about 10 m/s, on the ESC's bottom face**, where the FETs are, and reaching the FC too. Running before the motors start and for a minute
  after.
- A thermocouple on **Q13** (motor 4). If you have a second one, put it on Q10 (motor 3). The model's hottest FET changes with its grid, but these two stay within
  about 2 °C of it.
- An oscilloscope from the worst phase of the no-propeller scope check to ground, right at its low-side FET, with a short ground spring. Use 200 MHz or more if you can: we estimate
  the ringing at 100–200 MHz, and a slower scope hides the peak.
- The video display, showing battery current, ESC temperature and ESC RPM: it is how you read the ESCs. VTX at its lowest level, antenna on J2, after
  section 6. Armed from the radio, **never from the Motors tab**: the sliders ignore the cap.

Run it, once for each row of the table:
1. **Put the cap at 20 in every PID profile before you connect a new pack size.** Never carry a cap over from a smaller pack.
2. Connect a **fully charged** pack. A cap set on a half-empty pack is too high for a full one: 8.5 A at 7.4 V becomes about 11 A at 8.4 V (estimate).
3. Arm, go to full throttle for a few seconds, read the display, disarm. Work out the motor current: display / 4 / (cap / 100).
4. Raise the cap a few points at a time and repeat 3 until you reach the row's motor current. Set the new cap in every profile.
   - **If a higher cap no longer raises the display current and the RPM, stop raising it.** AM32's low RPM protect is holding the output below the cap, so the
     formula in 3 reads too low and the motor carries more than it says. Go back to the last cap where both still rose. That is the cap for this pack,
     and its higher rows are skipped.
   - Expect this on 2S. Estimate for a loaded 1300 KV, 12-pole motor: the output tops out near 80 % on 2S with the right KV. With the KV left at 2000 it
     sticks near 20 % on 2S and 65 % on 3S, so check the KV setting first.
   - **A pack that cannot reach a row is not a failure.** The 3800 KV motor of the flight model tops out near 4.7 A on 2S and 9.7 A on 3S (our estimate). Do steps 5 and 6
     at the highest cap that still counts, and move on.
5. Charge or swap the pack, then hold full throttle for 60 s. Write down the cap, the display current, all four ESC temperatures and RPMs, the thermocouple
   and the peak voltage. Let everything cool.
6. **Jab test, at the same cap:** idle to full throttle and straight back, as fast as the stick goes, five times, a few seconds apart. Set the oscilloscope to
   catch and hold the highest peak: the spike lasts milliseconds. Watch the snap back down too, because braking pushes current back into the battery line.
   Any peak above 24 V: stop. Then the next row.

The cap after the last row of a pack is the flight cap for that pack size. **2S is for the bench only** (first flight, below).

| Pack | Motor current | Model at the end: hottest FET | Model: hottest sensor |
|---|---|---|---|
| 2S | 5 A | 52 °C | 41 °C |
| 2S | 7 A | 73 °C | 53 °C |
| 2S | 8.5 A | 96 °C | 65 °C |
| 3S, then 4S | 5 A | 48 °C | 40 °C |
| 3S, then 4S | 7.5 A | 69 °C | 52 °C |
| 3S, then 4S | 10 A | 101 °C | 70 °C |

The model runs the rows of one pack back to back at full output, with a 10 m/s fan, 30 °C air and maximum datasheet resistance, so cooling between rows and a lower
cap should both read a little cooler. The 3S / 4S rows are for a full 4S pack. The last row lands right on the 70 °C sensor limit: on a warm day AM32 may cut
power there. That is the limit working, not a fault; don't raise it.

**Ramp:** fly only with a ramp that has passed the jab test. 1 % per ms is the default choice. A faster one is optional, after the flight pack has passed its rows
and jabs at 1 %: go to 2, 4, 8, then 16 % per ms, repeat the jab test at each, and go back to the last one that stayed under 24 V. The flight model, 4S at a
cap of 73:

| Ramp | Peak motor current | Peak battery current | Time to 90 % speed |
|---|---|---|---|
| **1 % per ms** | **19 A** | **55 A** | **63 ms** |
| 2 % per ms | 23 A | 66 A | 52 ms |
| 4 % per ms | 25 A | 74 A | 47 ms |
| 16 % per ms | 28 A | 82 A | 43 ms |

**Stop at once if:**
- the thermocouple passes **100 °C**: the 110 °C limit less 10 °C, because the fan cools the probe (our margin, not a datasheet figure);
- any ESC reports more than **70 °C**;
- the oscilloscope shows a peak above **24 V** (80 % of the FETs' 30 V);
- one motor's RPM is more than **5 %** off the others. The display only gives the average current, and a motor 5 % faster draws about 10 % more (estimate; the 5 % is
  our margin).

**Going up a pack:** from 2S to 3S, and from 3S to 4S, only if every row the smaller pack could reach, and every jab, stayed inside all four limits. Then, in this order:
1. Battery off, propellers off, cap back to 20 in every PID profile, ramp back to 1 % per ms on every ESC.
2. The no-propeller scope check again on the bigger pack: lowest speed, all 12 phases on the oscilloscope. The worst phase can change with the voltage.
3. Propellers on, and the loaded test from its first row.

If the peak passes 24 V, stay on the smaller pack and stop there: what to do next is the owner's decision. There is no 15 A step.

**First flight: on 3S, not 2S (owner, 24 Dec 2026).** Only after every row 3S can reach, and every jab, has passed.
- On 2S, AM32's low RPM protect holds the output back as the battery sags. Lift against weight in the flight model: 1.73 on a full 2S pack, 1.04 at half
  charge, 0.64 nearly empty. Below half charge it can barely stop a descent, and nearly empty it cannot leave the ground.
- That is for a 3-inch, 280 g drone with 3800 KV motors (T-Motor F1404). The weight is assumed; another motor or weight changes the figures.
- **If 3S fails the 24 V check, there is no pack left to fly with motors like these.** Do not fly. The ESC needs a change first, and that is the owner's decision.

Sources: `bc46/sim/REPORT.md` of the original session (not in this branch yet) for the air speeds, sensor gap and voltages, and its
`bc46/study/BOARDS_REPORT.md` for the jabs, the ramp table and the 2S lift (jabs and lift checked here with a separate calculation). The old test and the table were
run on 24 Dec 2026 with that session's model on `gens/esc5/fin`. How the cap, the sliders and the profiles behave: Betaflight 4.5.2 source (`mixer.c`,
`mixer_init.c`, `msp.c`, `dshot.c`, `settings.c`), read 24 Dec 2026. All of it is a model: the test is what settles it.

---

## 5. AT7456E crystal load caps C38 / C39 (DNP)

- **What is fitted:** the OSD crystal Y2 is now **27 MHz, 12 pF load, X201627MOB4SI** (gen/bc46.py;
  STAGE4_FIT.md). C38 and C39 are DNP 0201 footprints from OSD_XI / OSD_XO to GND, on the crystal's face
  (`same_side` in `gens/fc7/hr/netlist.json`).
- **Why they're empty:** the AT7456E typical circuit shows no load capacitors. Its CLKIN / XFB is a plain Pierce
  oscillator, so the pads were kept: "fit them if bring-up shows a slow start" (PARTS_STAGE2.md; STAGE2.md lists
  it under bring-up).
- **Don't fit 33 pF.** The netlist still labels them "33pF DNP". That value was worked out for the *old* 20 pF
  crystal (X322527MSB4SI, 3225): "the 20 pF load crystal needs 2 × 33 pF to ground" (PARTS_STAGE2.md). On the
  12 pF part, 33 pF would load it well past its rating and pull the frequency.
  - Work out the value from the X201627MOB4SI datasheet's CL, by the same rule PARTS_STAGE2 used: two equal caps
    in series, plus board stray, make CL.
  - Then fix the label in gen/bc46.py. That's the generator session's job, not this guide's.
- **Test:** camera on, VTX on (section 2, step F3), with Betaflight's OSD showing characters on the video.
  - No OSD, a rolling OSD, or an OSD that only appears seconds after power-up: suspect the oscillator.
  - **Repeat it with the VTX at its highest level** (antenna or 50 Ω load on J2, **and a fan on the FC**: in still air at 200 mW the model puts U15's pads at 130 °C) and compare with the lowest. Y2 sits 1.5 mm from the output chip U15, and
    C39's empty pad 0.60 mm from the output copper. Characters that jitter, tear or vanish only at high power point to pickup, not a slow start.
  - A scope probe on XI / XO adds its own capacitance, so use your lowest-capacitance probe and treat the reading
    as a hint.
  - Fit the caps only on that evidence. 0201 by hand is a microscope job.

---

## 6. VTX: the owner's legal duty

- **Duty:** PLAN.md section 6 says: "the legal VTX power and channel limits in India are your responsibility. The
  firmware default will be the lowest power." This guide doesn't say what the law allows. Find out before the
  first transmit, for every place you fly, including whether you need a licence to operate an analog 5.8 GHz
  transmitter.
- **What the hardware can do:**
  - RTC6705 tuning: 5725–5865 MHz (STAGE1.md section 4);
  - design output: 25–200 mW (PLAN.md section 2);
  - **actual output not measured:** Betaflight's RTC6705 levels are only MIN and MAX, and "MIN … about 12 dBm
    (16 mW) … is not proven" (STAGE1.md). Until a power meter says otherwise, assume MAX is the full design power.
    "The model said 16 mW" is not a defence anyone has to accept.
- **What keeps it quiet on the bench:**
  - the VTX is off at power-up (R7 / Q1, section 2, step F1);
  - pit mode cuts its power through PC4 (STAGE1.md).
- **Your bench practice:**
  - J2 always loaded (antenna or 50 Ω load);
  - first transmit at MIN, on a channel you have confirmed is allowed;
  - measure the output with an RF power meter before you choose any level for flight;
  - lock the VTX table in Betaflight to the levels and channels you are allowed to use.
- The 2.4 GHz ELRS link (13 dBm fixed, STAGE1.md) is also a transmitter, so the same duty applies.
