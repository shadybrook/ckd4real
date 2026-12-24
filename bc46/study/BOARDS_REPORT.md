# All boards: where each one stands, 24 Dec 2026

**No board has been built.** Everything here comes from design checks and computer models. The most any board can score today is 90 of 100.

Features and market comparison: [SPEC_SHEET.md](SPEC_SHEET.md). Order steps: [FAB_SCOPE.md](FAB_SCOPE.md). Heat and switching methods: [../sim/REPORT.md](../sim/REPORT.md).

## The short answer

1. **Two designs are ready to order once the owner's steps are done:** Board C, and the BC46 46 mm pair (flight controller fc10 + motor controller esc5).
2. **Recommended first order: Board C.** It is the simpler board: no radio, no video transmitter, no motor power on it, and its firmware already boots in a chip simulator.
3. **The pair is next.** It has more to prove, and today's flights add three things to settle before it flies (below).
4. **Everything else is parked, retired, or not finished.**

## Scores

| Board | **Score / 100** | Layout (15) | Rules (10) | Schematic (10) | Own checks (15) | Simulation (15) | Firmware (10) | Factory files (10) | Parts (5) | Hardware (10) |
|---|---|---|---|---|---|---|---|---|---|---|
| Board C | **82** | 15 | 10 | 10 | 15 | 10 | 10 | 10 | 2 | 0 |
| BC46 46 mm pair (fc10 + esc5) | **81** | 15 | 10 | 10 | 15 | 15 | 4 | 10 | 2 | 0 |
| Balloon L1 | **57** | 15 | 10 | 5 | 5 | 10 | 7 | 5 | 0 | 0 |
| BC46 40 mm pair | **56** | 15 | 10 | 10 | 10 | 5 | 4 | 0 | 2 | 0 |
| Balloon S1 | **47** | 15 | 10 | 5 | 5 | 0 | 7 | 5 | 0 | 0 |
| BC46 all-in-one (aio8) | **41** | 15 | 0 | 10 | 5 | 5 | 4 | 0 | 2 | 0 |
| Rev B | **40** | 15 | 10 | 10 | 0 | 5 | 0 | 0 | 0 | 0 |
| Board A (Rev C) | **40** | 15 | 10 | 5 | 5 | 5 | 0 | 0 | 0 | 0 |
| BC42 analog | **37** | 6 | 5 | 10 | 5 | 5 | 4 | 0 | 2 | 0 |
| BC42-HD | **37** | 6 | 5 | 10 | 5 | 5 | 4 | 0 | 2 | 0 |
| BC45 | **18** | 3 | 5 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Rev D 36 mm | **13** | 3 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Board B | **5** | 0 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 |

- **Layout:** 15 fully connected, 6 routed with connections missing, 3 placed only
- **Rules:** 10 no errors on one common JLC rule set, 5 no errors but not fully routed
- **Schematic:** 10 matches the board, 5 one mismatch or no schematic file
- **Own checks:** 15 all pass, 10 one fails, 5 several fail or only the rule check exists
- **Simulation:** 5 each: circuits, heat or power budget, flight on real firmware
- **Firmware:** 10 boots on a simulated chip, 7 passes tests on a simulated board, 4 settings checked only
- **Factory files:** 10 made and checked back against the board, 5 made
- **Parts:** 5 all in stock, 2 a known shortage or stock not re-read, 0 never checked
- **Hardware:** 10 built and flown, 5 built and bench-tested

The score measures how much of the work is done and checked. It does not say how good the finished board would be. One or two points between boards means nothing.

## What each board needs

| Board | What it is | State | Needs next | Who |
|---|---|---|---|---|
| **Board C** | 4-inch flight controller, 2-6S, 36 mm, plug-in digital video, separate motor controller | Finished. All checks pass. A drilling fault at the USB socket was found and fixed on 24 Dec; factory and panel files rebuilt (`bc46/boardc_panel/`) | Frame check. Secure the STM32F722 (8 left on 23 Dec). Part rotations in JLC's preview. Sign-off | Owner |
| **BC46 46 mm pair** | Flight controller with receiver and analog video + 4-in-1 motor controller, 2-4S, 3-inch class | Finished. All checks pass; panel files made | Compile and boot its firmware (never done). Settle the three flight findings below. Pre-order RTC6705. Check 19 mm height. Check 21 part rotations. Sign-off | Claude, then owner |
| **Balloon L1** | LoRa + GPS balloon tracker, solar | Routed, 0 errors, factory files exist. Its firmware passed 84 of 84 checks today | Check the Wio-E5 footprint, the GPS pin map and the STM32WL pin functions against the makers' data. A schematic file. Stock check | Claude |
| **Balloon S1** | Charger and satellite modem power add-on for L1 | Routed, 0 errors, factory files exist | Same kind of part checks; bench test with a real modem at -20 C | Claude, then owner |
| **BC46 40 mm pair** | The pair, smaller | Routed, 0 errors | Runs 10 C hotter than the 46 mm pair and its cable is unproven. Leave parked unless size matters | - |
| **BC46 all-in-one (aio8)** | Everything on one 46 mm board, 8 layers | Routed, but cannot be made: 166 stacked and 61 overlapping laser holes; two failed checks | Redo the laser holes with a fab's real rules. Decide after the pair has flown | - |
| **BC42-HD** (Codex) | All-in-one for digital video | 151 connections missing in the newest accepted trial | Finish routing | Codex |
| **BC42 analog** (Codex) | All-in-one with analog video | 226 connections missing; fabrication on hold | Finish routing | Codex |
| **Board B** | 1S indoor whoop, 29 mm target | Specification and one power simulation only | Name a frame, choose the power hold-up time, then start the schematic | Owner first |
| Rev B, Board A (Rev C), Rev D 36, BC45 | Early steps that led to the boards above | Retired | Nothing. `board-sim/fc-36` is a broken file KiCad cannot open | - |
| GNSS-denied autonomy | Our own flight software (branch `gnss-denied`) | Software and simulation; no board yet | Waits for Board C sign-off, by the owner's earlier decision | - |

## Real-flight simulation, new today

Real Betaflight code (2027.6.0) flew a physics model of the drone: motors, propellers, battery sag, wind gusts, sensor noise and AM32's limits. The motor currents then went into the heat model of the real copper.

Drone used for BC46: 3-inch, 280 g, T-Motor F1404 3800KV figures. Air is 30 C. "Hottest" is the hottest transistor; the design limit is 110 C.

| Flight | Average / peak battery current | Peak motor current, 0.1 s | Hottest |
|---|---|---|---|
| 4S waypoint mission, calm | 3.5 / 4 A | 3 A | 40 C |
| 4S waypoint mission, 8 m/s wind with gusts | 4.1 / 5 A | 4 A | 40 C |
| 4S flat-out forward flight, output capped at 73 % | 10.8 / 61 A | 16 A | 76 C |
| 4S hard flying, capped at 73 % (10 A steady) | 9.3 / 72 A | 21 A | **100 C** |
| 4S hard flying, **no cap** | 17.4 / 116 A | 26 A | **119 C, over the limit** |
| 4S hard flying, nearly empty battery, capped | 8.0 / 53 A | 14 A | 67 C |
| 3S hard flying, no cap needed | 11.6 / 72 A | 17 A | 74 C |
| 2S hard flying, full battery | 11.5 / 19 A | 12 A | 52 C |
| 4S hover, one propeller losing 25 % thrust and shaking | 4.4 / 19 A | 10 A | 56 C |
| Board C, 4-inch, 4S mission in 8 m/s wind | 5.7 / 14 A | 8 A | separate motor controller |
| Board C, 4-inch, 4S hard flying | 31.7 / 197 A | 44 A | separate motor controller |

### What this taught us

1. **The 10 A cap works, and is needed.** With it, hard flying stays at 100 C. Without it, 119 C.
2. **The cap does not stop short spikes.** Each throttle jab still pulls about 35 A for a moment while the propeller speeds up, and the battery line briefly sees 72 A against the 60 A burst the copper was checked for.
   - Heat is fine with this. The risk is voltage: the switching spike was modelled at 10-15 A only, and hard braking also lifts the 4S battery line to about 17.5 V. So the bench test with the oscilloscope must include **quick throttle jabs**, not only steady throttle.
   - Possible free fix: AM32's ramp setting. Slowing it from 16 to 1 % per ms cuts the modelled jab from 28 to 19 A, and the battery peak from 82 to 55 A. Cost: 20 ms slower response.
3. **The motor controller's temperature limit is a last resort, not a gentle limit.** One degree over, AM32 cuts that motor to 22.5 % power at once. In simulation the drone stays level but falls 19 m in 2.8 s.
   - The board sensor peaked at 46 C in capped flight, so the 60 C display warning already in the bring-up notes sits correctly between normal flight and the 70 C cut.
4. **Do not fly the pair on 2S with this kind of motor.** AM32's low-speed guard, set with the true motor KV, holds power back at 2S voltage. Lift falls to 1.04 times the weight at half charge, and nearly empty it never left the ground.
   - 2S stays right for the first power-up on the bench. First flight should be on 3S.
5. **Wind and one damaged propeller are not a problem** for current, heat or control in these runs.
6. **Board C needs a motor controller rated for bursts.** 44 A for 0.1 s per motor is normal for a 4-inch in hard flying. Pick one of 45-55 A.

### Same heat test on all three power boards

10 A in every motor, full power, 30 C air:

| Board | Hottest at 10 m/s air | Hottest at 6 m/s | Steady current at 110 C (10 m/s) |
|---|---|---|---|
| 46 mm pair | 106 C | 115 C | 10.2 A |
| 40 mm pair | 116 C | 127 C | 9.7 A |
| All-in-one, both faces in open air | 102 C | 112 C | 10.6 A |
| All-in-one, top face covered | 113 C | 124 C | 9.8 A |

The old figures (98, 108, 88 C) came from a simpler model and were too low. The all-in-one loses most of the heat advantage it seemed to have. Its layer spacing is assumed; no fab has given one.

## What to work on next, in order

1. **Board C to an order.** Owner: accept or measure the frame, secure the chip, check rotations, sign off. The panel files are made and checked.
2. **Pair firmware.** Compile it and boot it in the chip simulator. No download needed: the right compiler (Arm GCC 13.3.1) and Renode are already in `board-sim/third-party/`, where Board C's firmware uses them. An earlier version of this report said otherwise.
3. **Pair notes.** Add the jab test, the ramp setting and the 2S warning to the bring-up notes.
4. **Pair long-lead part.** RTC6705: 0 in stock, minimum 9, about 11 days.
5. **Balloon L1 part checks.** Small job, and the only other board close to an order.
6. BC42-HD continues with Codex. Leave the all-in-one, the 40 mm pair and Board B until something has flown.

## How far to trust this

- **Drone model.** Propeller figures rest on one published test point (T-Motor F1404 2900KV, 50 % throttle) plus scaling. Weight, inertia, drag and battery resistance are assumed. Board C's motor is a typical 2004 size, assumed. Expect current errors of 20-30 %; the ranking of cases is firmer than any single number.
- **Air over the board** is taken as flying speed, never below 4 m/s. A closed frame would be hotter.
- **Timing.** The simulator runs in real time on a shared computer. Pauses of 12-54 ms happened in every flight; none caused a crash in the runs reported. An earlier run did crash, and was thrown out: its cause was the test setup.
- **Repeats.** Capped hard flying was flown twice with nearly the same currents (0.1 s peak 19 and 21 A); uncapped three times (23-26 A). Two flights failed to start: the nearly empty 4S one was flown again and is the one reported; the third capped run was not repeated.
- **Not covered:** radio range, video quality, electrical noise, vibration on the real frame, solder life, crash damage.
- **Correction, 24 Dec.** The first check of factory rules left out JLC's limit for component holes. The fuller rules were then run on the ten routed boards. Board C had one error, a via 0.02 mm too close to a USB socket hole; it was fixed the same day and now has none. The pair and the 40 mm pair have none. Rev B and Rev C miss our own 0.25 mm hole rule at 0.20 mm, which JLC accepts. Both balloon boards and Board C have some printed text under JLC's 1.0 mm.
- **Score inputs.** Rule checks were run today on every board that opens. Board C's own checks were rerun; after the fix they were run again with KiCad's libraries set up: 0 errors, 0 warnings. The pair's own checks are the fork session's release record, not rerun today. Balloon and BC42 factory files and stock were not re-checked.

Files: `sim/flight/` (airframe.py, fly.py, flight_stats.py, ramp.py), `sim/esc3d/boards.py`, `sim/score_boards.py`, results in `sim/out/flights_24dec*.txt`, `boards_heat.txt`, `ramp.txt`.
