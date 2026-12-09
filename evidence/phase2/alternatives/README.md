# Alternatives for moving Rev B forward

Status: options, not decisions. This page does not change [LOCKED_RATINGS.md](../prototype/LOCKED_RATINGS.md), the frozen 512-draw hash, the requirements audit, or the fab checklist. Two new checks back some of the options: the [closed-form lead check](lead-closed-form.csv) and the [BEC start-up probe](bec-startup/README.md). Both are ESTIMATED.

```sh
python3 model/lead_closed_form.py --verify
python3 model/bec_startup_probe.py --verify
```

## What the new checks found

1. **The board probably exists and was never pushed.** An earlier session read a local checkout at `../rev-b`, on branch `rev-b-complete`, head `4810ffa` ("Record three connector protection routing attempts"). Its `cad/` held `Quad-FC-RevB.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `.kicad_prl`, `Quad_Libraries.pretty`, `Quad_Logic.kicad_sym`, `fp-lib-table`, `sym-lib-table`, `placement.csv`, `build_layout.py`, `route_layout.py`, and `capture_schematic.py`. That commit is not in this repository and not in a public GitHub search. Untracked `.DS_Store` files point to a Mac. The hard stop is a push, not a rebuild.
2. **The ESC lead limit has a closed form.** A first-order RC solution reproduces the pass/fail of all 106 saved ngspice pulse cases, with widths within 5.5 ns. It gives the largest lead for any resistor, not only the swept points. See the table under the ESC lead decision.
3. **The 3 A BEC rating comes from 5 µs at the dip's recovery edge, not from the dip.** While the input is held at 4.10 V, the BEC supplies 0.86 A. The 2.81 A peak is the 5 µs recovery edge recharging the 10 µF input capacitor through 0.22 Ω. It is above 2 A for 5.0 µs. For the next 0.3 ms the reservoir recharges at its 1 A limit and the BEC supplies 1.54 A. The saved 2 A rows already hold the ports and the core inside their windows. The 3 A figure comes from the rule that the clamp must not saturate.
4. **The opening spike is the model, as the lock says, but start-up is not free.** The locked converter draws up to 23.6 A while its input is below 1 V. With the TPS63070 datasheet start-up behavior added (start at VIN ≥ 3.0 V, 1 A input limit until 96 % of VOUT), it draws 2 mA there. Cold start then sits above 2 A for 8 µs at the hand-off from soft-start to regulation. On the 0.3 ms adverse ramp it peaks at 2.70 A for 60 µs. The height of that step depends on the assumed loop gain.

## 1. The board file

| Option | What it takes | What it gives |
| --- | --- | --- |
| Push `rev-b-complete` | On the Mac: `git -C rev-b remote -v`, then push the branch to this repository, or copy its `cad/` into a branch here | The real project, its libraries, and the scripts that built and routed it |
| Recover a copy | KiCad's automatic `Quad-FC-RevB-backups/*.zip` beside the project, Time Machine, or a fab upload | A project file, possibly older than `4810ffa` |
| Rebuild | Re-capture the schematic, by hand or as code (SKiDL or atopile), then place from scratch | A board that has never failed routing, at the cost of re-proving everything the old board proved |

Pushing is the only option that keeps the earlier ERC, DRC, and USB readback meaningful. Before pushing, check that `fp-lib-table` and `sym-lib-table` use `${KIPRJMOD}` and not an absolute Mac path. Otherwise the headless read fails on missing libraries rather than on the design.

Work that does not wait for the board: write the read-only checker now and test it against a small fixture project. When the real project lands, the read is one command:

- `kicad-cli sch erc --exit-code-violations` and `kicad-cli pcb drc --schematic-parity --exit-code-violations`.
- `kicad-cli sch export netlist`, then assertions against the locked sheet. The checks are: four motor resistors at the chosen value with TMUX1511 on each motor net, AP7361C on the U-DFN land and no SOT-223 land, the ADC pads off the pack and ESC-current nets, and TP10 and TP11 unconnected.

## 2. The two circuits that failed routing

The present plan is a new placement in a copy: sense on the west side, and a reserved motor corridor with 470 Ω. These options keep every locked value:

- **Screen placements with an autorouter before routing by hand.** Freerouting runs headless on a Specctra DSN export. A candidate placement that it cannot close is rejected cheaply. A placement it closes still gets a human route and the full DRC. If `route_layout.py` already drives routing, as its name suggests, this is a flag on that script.
- **Route each region as a tile.** Copy only the reserved region, use its boundary as the board outline, fix the entry pads, and route it alone. Merge only after zero opens and zero parity discrepancies.
- **One resistor array instead of four resistors.** A four-element 470 Ω array in one package shrinks the motor strip from four footprints to one. A 6.95 mA short puts about 23 mW in one element.
- **Fab features instead of floor area.** Filled and capped via-in-pad under the ADG7421F and TMUX1511 escapes, or a six-layer stack-up. These cost money and do not touch an electrical lock. Check the chosen fab's capability first.
- **Flash in WSON-8.** The checklist already lists this as a corridor option.

These options reopen a lock. Each one is your call:

- **Sense without the switch.** A series resistor and a clamp to a rail remove the 16-pin ADG7421F and the seven-open region. This needs a fault re-run in the `sense_front_end.py` style and a check against the STM32H743 pin injection-current limit.
- **Sense off the flight board.** Put the battery divider and its protection on the power board or in the harness, so the flight board sees a pre-scaled signal.
- **Two boards.** A 30.5 mm stack with a power and connector board takes the accessory supply, sense, and connector protection off the 46 mm flight board. This is the largest change.

One option looked attractive and is rejected. A unidirectional buffer with output enable and partial-power-down (74LVC125-class) gives default-off and powered-off isolation, but it breaks bidirectional DShot telemetry on the same wire. The TMUX1511 stays unless telemetry moves to its own wire.

## 3. The three decisions only you can make

### ESC lead capacitance

The capacitance that matters is mostly the ESC's input network, not the wire. A 10–20 cm signal pair adds only tens of picofarads at most (ASSUMED, not measured). One measurement settles it: an LCR meter at the flight-board end of the real harness with the ESC connected and unpowered. Alternatively, drive the line through a known resistance and read the 10–90 % rise time on a scope: C ≈ t / (2.2 R).

The closed form maps the measured value to a resistor. The weak pin is the 65 Ω driver bound, and the stiff pin is the 0 Ω bound.

| Resistor | Stiff-pin short | Largest lead, weak pin | Largest lead, stiff pin |
| ---: | ---: | ---: | ---: |
| 510 Ω | 6.41 mA | 192 pF | 216 pF |
| 470 Ω | 6.95 mA | 206 pF | 234 pF |
| 430 Ω | 7.59 mA | 222 pF | 255 pF |
| 412 Ω | 7.92 mA | 230 pF | 266 pF |
| 330 Ω | 9.86 mA | 277 pF | 330 pF |
| 220 Ω | 14.70 mA | 381 pF | 491 pF |
| 180 Ω | 17.88 mA | 442 pF | 597 pF |
| 162 Ω | 19.81 mA | 476 pF | 661 pF |

412 Ω and 430 Ω stay inside the 8 mA ordinary GPIO current and reach slightly further than 470 Ω. 162 Ω reaches 470 pF only by sitting at 99 % of the 20 mA absolute maximum, so a 470 pF lead is still not covered. The lock says 150 pF for 470 Ω because the sweep stepped from 150 pF to 220 pF. If you measure between 150 pF and about 200 pF, add those points to the ngspice lead sweep before you change the lock. This table is a second method, not a lock.

### BEC

The probe turns the 3 A model rating into a specification you can give a BEC vendor or check on a bench:

- At least 0.9 A continuous.
- At least 1.6 A for 0.3 ms after a dip. This is the reservoir recharging at its 1 A limit plus the load.
- Recovery from a 4.10 V dip. The 2.81 A, 5 µs edge depends on how fast the BEC itself recovers and on its output capacitance. A real BEC will likely spread it out.
- A start-up surge of up to about 2.7 A for about 60 µs on a 0.3 ms hot-plug ramp. This number comes from a model and needs the vendor model or a measurement.

Ways to close it:

- **Choose a BEC rated at 3 A or more continuous.** The model rating is then met with margin. The lock still asks for a measured waveform.
- **Choose a 2 A BEC and qualify it by measurement.** The model holds every rail window at 2 A, but the lock's no-saturation rule would have to change to a rails-hold rule. That reopens the rule.
- **Lower the reservoir charge limit from 1 A to 0.5 A.** The post-dip draw falls to about 1.05 A, and the reservoir refills more slowly between dips. That reopens a design value.
- **Measure.** Apply a 650 µs step to 2.8 A with an electronic load or a pulsed MOSFET load on the candidate BEC, and capture voltage and current. This is the measurement the lock already requires.

### Sense dividers and the U-DFN regulator

The default is to keep both as locked. Reopening sense buys the routing options in section 2. Reopening the regulator package buys nothing: the SOT-223 reaches about 130 °C on the datasheet board. The thermal unknown is the flight board, covered next.

## 4. What stays unqualified after a clean route

- **USB eye.** The STM32H743's internal PHY is full speed (12 Mbit/s). High speed needs an external ULPI PHY, and the audit lists none. With traces this short, a geometry rule check may be enough at full speed: differential pair, length, no stubs, and ESD at the connector. Dropping the eye gate is your call. If you keep it, take the impedance from the fab's stack-up calculator or a field solver (openEMS), then run an ngspice lossy-line eye.
- **DShot geometry.** On-board traces are short against a 1.25 µs bit. Give the board an allowance of about 10 pF and take it out of the lead budget in the table above, before layout.
- **IMU SPI length.** The ICM-42688-P SPI clock tops out at 24 MHz, a 41.7 ns period. Propagation on a few centimeters is a fraction of a nanosecond. A length cap written before layout, checked against the datasheet output and setup times, closes it.
- **The 512-draw set.** Keep it frozen. Meanwhile, a development tolerance sweep on a different seed can rank which parameters matter without touching the holdout, and so can worst-case corners. ngspice runs these envelopes in about a second each, so no faster engine is needed.
- **Via field under the regulator.** Build a thermal coupon: a 46 mm four-layer board with only the U-DFN land, the via field, the regulator, and a load, so you can measure the case or board temperature. A coupon costs little and replaces the 70 °C/W reference-board number with a number for this board. Once the board is in, a finite-element run (Elmer on a STEP export from `kicad-cli pcb export step`) can cross-check it.
- **Measured BEC waveform.** This is the bench step in the BEC section.

## 5. Simulation options beyond the present envelopes

| Option | What it answers | Cost | Status here |
| --- | --- | --- | --- |
| Closed-form checks in Python | Lead limit, short current, divider gains, junction temperature | None | Done for the lead |
| ngspice rerun with `method=gear` and a tighter `reltol` | Whether an edge is a numerical artifact | Minutes | Not run |
| TI vendor transient models: TPS63070 (unencrypted PSpice package SLVMBP8A), TPS2553, TMUX1511 | Soft-start hand-off, current limits, recovery edges | Free PSpice for TI or TINA-TI. A public port reports that TI's PSpice macros do not load in ngspice batch | Not run |
| Switching model, or SIMPLIS | Forced-PWM ripple, which the averaged model leaves out | Moderate | Not run |
| Second SPICE engine for the same netlists (Xyce or LTspice) | Independence from ngspice | Porting the `? :` and `u()` behavioral sources | Not run |
| Field solver (openEMS, fab calculator) | USB and DShot geometry | Needs the stack-up or the routed board | Later |
| Thermal finite elements (Elmer) | The via field | Needs the board | Later |
| Bench measurement | BEC waveform, ESC capacitance, junction temperature | Instruments, your call | Not started |

## Suggested order

1. Push `rev-b-complete`, or its `cad/`, into this repository. Then run the read-only ERC, DRC, and parity check against this sheet.
2. Measure the ESC input capacitance and pick the resistor from the table. If the value is above 150 pF, extend the ngspice lead sweep before you edit the lock.
3. Choose the BEC. Get its load-step data, or measure it. If you can, run TI's TPS63070 model over start-up.
4. Place the sense strip and the motor corridor again, in copies. Screen each placement with the autorouter, route it as a tile, and merge only after zero opens.
5. Build the thermal coupon in parallel with the routed board.

No order is placed from this page.
