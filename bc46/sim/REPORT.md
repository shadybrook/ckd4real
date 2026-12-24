# BC46 board simulation, 24 Dec 2026

Boards: FC `fc10` (sha256 `e3c4086c06c37011...`), ESC `esc5` (`2ff912dd2d0bd224...`), read from the real copper. Models, not measurements. No gate or
limit was changed. Raw outputs: `out/`.

## What it says

| Question | Answer | Trust |
|---|---|---|
| Does the ESC hold 10 A per motor, all four? | Yes with about 8-10 m/s of air (105 C at 10 m/s, limit 110). 127 C in the old model's air. About 7 A in still air | Good |
| Does it hold 15 A for 4 s? | No, not under 110 C: 135 C at 10 m/s, 148 C in the old air. Below the 150 C absolute maximum, narrowly | Good |
| Can the temperature limit save a jammed motor? | No. 30 A in one motor: 165-178 C in 0.25 s, sensors move 0-1 C | Good |
| How far do the sensors read below the hottest transistor? | 22-40 C (median 28) | Good |
| Transistor voltage on 2S | 23.5 V at 8.4 V, limit 30 V | Fair |
| Transistor voltage on 3S / 4S | Low side anywhere from 15 to 34 V (3S), 19 to 34 V (4S). **May reach the 30 V limit** | Low: needs a scope |
| FC with the video transmitter at 200 mW | Still air: output chip pads 130 C, gyro 105 C, too hot. Flight air on a 35 C day: 91 C and 67 C | Fair |
| Crystals start? | Yes on paper: gain margin 6.8 (Y1 / Y3), above the usual 5 | Good |
| Does the flight code fly? | Betaflight SITL flew a 300 m waypoint mission: 4.98 m/s, parked 4.3 m off | Code only, not this airframe |

## Flights fed into the heat model

Real Betaflight code (e1187fd, simulator build), all four motor outputs logged. Phase current = full-output current x motor output, duty = its square root.

| Flight | Full output = 10 A | Full output = 15 A |
|---|---|---|
| Waypoint mission, 5 m/s air | peak 51 C | peak 74 C |
| Hard manual flying: 1.5 s full throttle every 5 s, 10 m/s air | peak 73 C | peak **132 C** |

So capping full throttle at 10 A per motor keeps hard flying well inside the limit. Capping at 15 A does not.
All currents here are motor (phase) current. Battery current per motor = motor current x duty, so a capped motor carries more than a quarter of what the display shows.

## Flights on a real drone model, 24 Dec 2026 (replaces the two rows above for this airframe)

The table above used the harness's simple quad. `flight/airframe.py` now models the motors, propellers, battery, wind and AM32's limits; 14 flights are in
`out/flights_24dec.txt` and `out/flights_24dec_heat.txt`. Findings, limits and assumptions: `study/BOARDS_REPORT.md`.

- Hard flying, 4S, 3-inch: 100 C peak with the 10 A cap, 119 C without. Waypoint missions: 40 C.
- The cap holds steady current only: throttle jabs reach about 35 A for milliseconds, 21 A over 0.1 s, 72 A on the battery line.
- The same heat test on the three power boards (`out/boards_heat.txt`): 46 mm pair 106 C, 40 mm pair 116 C, all-in-one 102-113 C.

## Methods

1. **Heat:** 3-D conduction on the real copper of all 6 layers and every via, coupled with the current flow in that copper. 0.07-0.2 mm cells.
   - Code check against exact answers: 0.00 % on four cases, -0.61 % on spreading in a round plate (`esc3d/verify.py`).
   - Grid check (three grids, GCI as in ASME V&V 20): 123.2 C +/- 2.3 C for the 10 A case. Results oscillate between grids.
   - Compared with Vishay's measured SiZ340DT figures on a 1 x 1 inch board: 68 / 64 C/W against 69 / 64 maximum with 2 oz copper; 80 / 74 with 1 oz.
     The datasheet does not state the copper weight.
   - Spread: 48 samples over 11 uncertain inputs, 10 A, 5-15 m/s: median 97 C, 5-95 % 80-115 C, above 110 C in 19 %. Air temperature and the
     motor wires matter most.
2. **Switching:** loop inductance from the copper (partial elements), then a double-pulse style run in ngspice with a transistor fitted to the datasheet
   (gate charge within 8 %, RDS(on) exact).
   - Extracted: about 0.9-1.4 nH on five of six half-bridges; Q5 3.3 nH, but it connects on one of four grids, so weak.
   - Added by assumption: 1.0 nH package, 0.5 nH capacitor.
   - **Why the low side is uncertain:** it depends on damping inside the transistor that no datasheet gives, and SPICE's body diode stops too abruptly.
     The model breaks down at 34 V, so 34 means "at the limit", not a real peak.
   - Fixes tried at 4S: snubber 1 ohm + 2.2 nF per phase 20-25 V in all five cases run; a larger high-side gate resistor (33 to 100 ohm) still reaches 34 V in the
     worst corner. The board has no snubber pads.
3. **Crystals:** ST AN2867 gain rule. Y1 / Y3 need 1.10 mA/V, the chip allows 1.5.

## Not simulated, or weak

- Real propellers and motors; vibration; radio and video range; EMC; solder life.
- Heat passing between the two boards, except as a fixed 8 W/m2K under the FC.
- The hard-flying plant is the harness's simple quad. Its control activity is realistic, its aerodynamics are not.
- The 98.2 C in `RELEASE_r1.md` came from a lumped model that spreads heat too well and had about half the copper loss. Use this report instead.
