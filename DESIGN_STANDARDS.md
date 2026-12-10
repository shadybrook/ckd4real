# Quad-FC Rev B design standards

These rules record how the Rev B flight-controller design is allowed to change. They sit beside the locked numbers in the Rev B acceptance criteria and in `evidence/phase2/prototype/LOCKED_RATINGS.md`. They do not replace those numbers, and they do not relax a trace width, a clearance, a voltage window, or a thermal limit to obtain a pass.

This file merges the v2 draft into the previous standard. Locked numbers are unchanged. Where the draft and the locked sheet name the same quantity, the locked sheet wins. Sections the draft does not cover are kept below.

The active board is `cad/Quad-FC-RevB`. A candidate stays off that board until it has zero ERC errors, zero DRC errors, zero unconnected items, and zero schematic–PCB discrepancies, and until the electrical cases that justify the new parts have a valid ngspice run.

## 1. Product goal and tiers

Rev B is the flight computer for a 4-inch freestyle and racing quadcopter on the AkingFPV 4-inch frame (180 mm wheelbase). It uses ExpressLRS control, a GNSS module, and a digital HD video link viewed on a remote screen. The long-term target is reliable flight with usable video to at least 1 km line of sight. The 1 km figure is an ESTIMATE until it is flown.

The project reaches that goal in tiers. A tier is passed only with the evidence it names. No tier is skipped. The agent never claims a tier it cannot support with tool output.

| Tier | Name | Passed by | What it means |
|---|---|---|---|
| T1 | Design complete | Agent | Merged board passes ERC, DRC, opens, and parity with zones refilled. Manufacturing files exported and hashed. Firmware target, BOM, fab check, and bring-up plan written. |
| T2 | Order decision | Owner, by signature | Frame dimensions measured or drawn. Fit table has no blank safety-critical cells. ASSUMED items acknowledged. |
| T3 | Bring-up | Owner on the bench, agent reviews logs | Board powers up, talks to every sensor, and drives motors with props off. |
| T4 | First flight | Owner | Failsafe verified, then tethered hover. |
| T5 | Field and range | Owner | Free flight, then stepped range tests. |

A simulated hover is not a flight. DO-254 is not this product. The agent prepares T3 to T5 checklists and reviews logs the owner supplies. It cannot pass them.

## 2. Evidence and change control

Every claim in a report carries one label:

- **VERIFIED**: a reading of a saved tool report or a measurement. The output is pasted or its path is given.
- **ESTIMATED**: calculated or modeled, with the method stated. A prediction from a simulation, including a verified ngspice run, stays ESTIMATED.
- **ASSUMED**: taken as given, with who must confirm it. A limit or a part value that has not been tied to the fitted bill of materials stays ASSUMED.

Summaries are not evidence. Unknown frame dimensions stay ASSUMED.

Simulation evidence, kept from the previous standard:

- The eight-case development power study is a regression set. A pass there is not the qualification gate.
- Every campaign records the ngspice version, the exact netlist, the log, and the trace. A later check may reuse a trace only when both the engine version and the netlist match.
- A trace is valid only when every sample is finite, the last sample reaches the requested stop time, and the log has no transient-abort or timestep-failure diagnostic. A partial trace is an invalid run.
- Recompute the reported minima from the saved samples. Boundary cases are repeated at half the maximum timestep. A voltage minimum that moves by more than 5 mV, or a pass/fail that changes, invalidates that comparison.
- Every checker includes one intentional failing control. The control must be reported as a detected failure. A checker that passes its control is not evidence.

A signature from the owner is required before:

- a locked number changes or a regulated-port window widens
- a locked circuit is deferred or removed
- the board outline changes
- an order is placed

A signature is not required for a repack, a simulation, or a manufacturing-file export.

The agent never places an order, disables a rule, drops a net, waives a clearance, or loosens an acceptance criterion.

## 3. Loop limits and failure diagnosis

- A function added to a finished board gets one placement attempt. The next change is a repack, a different package, or removal of the circuit.
- Three failed routes of one floorplan end that floorplan. A finer grid on the same placement is not a new attempt.
- Do not drop a net, waive a clearance, or exclude a rule to close an open.
- No function gets more than three floorplans. Each floorplan must differ in more than coordinates, such as a new rectangle plus a changed routing order or escape strategy.
- After the third failed floorplan, stop and report. Offer three options: hand-route in KiCad, simplify the circuit, or defer it to Rev C. Deferral needs a signature.
- Every failed copy gets a failure note. Classify each open as one of: (a) search budget exhausted, (b) no path under 0.15 mm clearance, or (c) true blockage. Give both endpoints in mm, the nearest blocking net or pad, and the free channel width at the narrowest point. The 0.15 mm figure is the board's existing minimum clearance. It is not a new rule.
- Changes to the router's search budget, grid step, net order, or rip-up logic are solver settings. They are allowed if disclosed. Changes to clearance, width, via size, or net-class values are design rules and need a signature.

## 4. Placement

Place a new multi-pin IC with its bypass capacitor and its escape vias before the surrounding copper is frozen.

## 5. Power

- The core rail, the receiver port, and the GNSS port are separate results. A core pass does not clear a port.
- After the core rail has entered regulation, it stays inside 3.185 V to 3.415 V for the required dips and load steps. The receiver and GNSS ports stay inside 4.80 V to 5.10 V, or inside a narrower limit from the selected module.
- A deliberate short, reverse connection, or defeated regulator is a fault case. The faulted rail may collapse. The rails that are supposed to ride through must stay inside their windows, or the design fails.
- Continuous dissipation uses a stated junction limit. This review uses 125 °C, which is below the AP7361C 150 °C thermal-shutdown threshold. Junction temperature is ambient plus dissipation times the stated thermal resistance. The copper assumption is written next to the number. The published 70 °C/W figure is the U-DFN3030-8 reference board (2 inch by 2 inch FR-4, minimum recommended pad, thermal vias). It is not the 46 mm flight board. A voltage-only pass does not clear the regulator.
- The fitted regulator is the AP7361C-33FGE-7. The SOT-223 thermal resistance is a rejected alternative, not a second pass.

**Input contract.** The flight board is fed by an external regulated 5 V BEC, the same split used when a 4-in-1 ESC powers the stack. The contract is 4.90–5.10 V in normal operation, a source that can supply 3 A, and the dips already in the ngspice envelope. The 3 A figure stays **ESTIMATED** until a built board is measured. That measurement is a bring-up check with a bench supply and then the chosen BEC. It is not a gate on layout, emulation, or the manufacturing files.

**5 V load table.** Maintain a table of every load on the 5 V input: receiver, GNSS and compass, buzzer, LEDs, and anything else. Each row cites the datasheet current and its source. The sum is compared with the 3 A contract. The video transmitter is not on this table, because it is powered off-board.

**ESC and BEC selection.** The chosen ESC's BEC must meet the 4.90–5.10 V contract at the load-table current, and its datasheet accuracy, load regulation, and ripple must be recorded. A BEC whose accuracy band is wider than the contract does not meet it. Widening the contract is a signed change. The ESC must also support the first bench profile (bidirectional DShot300 with a 1 kHz loop).

**IMU thermal note.** The IMU sits about 9.8 mm from the AP7361C. That distance is the v2 note. It is not a locked rating. The IMU stays where it is, because moving it discards the recorded SPI geometry. At bring-up, log gyro bias against temperature with the regulator under load.

## 6. Exposed interfaces

- A harness pad on the active board connects only through a circuit that has passed its fault cases. Raw pack voltage stays off the ADC pin until that candidate routes clean.
- A powered-off rating is an operating limit, not a suggestion. A stimulus outside that limit is a failed control, not a normal case.
- A series resistor that cannot hold a shorted driver inside the MCU pin's absolute maximum current is reported as a destructive single-pin fault. It is not described as short-circuit protection.
- Behavioral sources are envelopes. They are not a pin-for-pin build drawing, and they do not authorize applying power to a board.

Features kept: the core rail rides through a port short on its own reservoir, pack voltage reaches the ADC only through the fault switch, and the motor lines stay off until the isolation switch is enabled.

The motor series resistor stays the locked sheet: 470 Ω on each motor line when the ESC lead is 150 pF or less, with 180 Ω and 220 Ω still the recorded alternatives for a lead above 150 pF and at most 330 pF. The 33 Ω part remains the failing control. This merge does not edit those values.

## 7. Video and radio ports

- The video transmitter connects by signal only: one UART (USART2 on PD5 and PD6) carrying the MSP overlay, plus ground.
- Power for the transmitter comes from the battery side or its own regulator, as its datasheet requires. It never comes from the receiver and GNSS 5 V. No video regulator is added to this board.
- The pad or connector for the transmitter's power, if on this board, is rated for the datasheet current. The copper-width assumption is written next to the rating.
- There is no analog OSD chip. Choosing analog video is a board change and needs a signature.
- The receiver uses the keyed four-pin CRSF port. Receiver antennas and the GNSS module sit clear of carbon plates and of the video transmitter. Separation distances are ASSUMED until the frame drawing exists.
- Record the chosen video system, its ground receiver, and the screen path in `evidence/phase2/prototype/VIDEO_PORT.md`. The ground side is not designed in this repo.
- Transmit-power, import, and line-of-sight rules are the operator's responsibility where the quad is flown. The 1 km figure stays ESTIMATED.

## 8. Firmware target

Deliver `evidence/phase2/prototype/FIRMWARE_TARGET.md` and the matching Betaflight target config. It maps every MCU function used, tied to the schematic net names:

- M1 to M4 timer channels and DMA streams, with bidirectional DShot capability stated for each
- the SPI buses for the IMU and blackbox flash, and the I2C bus for the barometer and compass
- the UARTs for CRSF, GNSS, the MSP video link, and ESC telemetry
- ADC channels for voltage and current sense, plus LED and buzzer outputs

Check each mapping against the MCU datasheet alternate-function table. A mismatch is a defect. The host Betaflight hover tests control logic. It does not validate the pin map.

## 9. Frame and mechanical fit

- Frame: AkingFPV Freestyle and Racing 4-inch. Page-stated values: 180 mm wheelbase, 3K carbon with a CNC aluminum bottom plate, 30.5, 25.5, and 20 mm flight-controller and video patterns, 9, 12, and 13 mm motor patterns, 11XX to 15XX motors, 2 mm top and middle plates, 4 mm arms.
- ASSUMED until a drawing or measurement exists: body inner width, plate spacing, bottom-plate thickness, prop clearance, screw and standoff sizes, arm-bolt positions, and any CAD. Values from a different frame are never copied in as measurements.
- Write `evidence/phase2/prototype/frame-fit.md` with one row per item and the method used. Unknown cells stay blank and marked ASSUMED.
- The fit script prints ASSUMED unless it is given this frame's real geometry. It can never print VERIFIED against a different frame.
- The 46 mm outline is provisional until the frame is measured. A 36 mm comparison goes in the fit note only. Resizing needs a signature and a new floorplan, not a shrink of the current route.
- No order until body inner width, plate spacing, and arm-bolt positions are measured or drawn.

## 10. Simulation scope

State acceptance criteria before running a simulation. Keep tuning data apart from reporting data.

USB eye compliance, DShot bit timing, IMU SPI timing, and the 512-draw tolerance set remain later gates. They start after the accessory supply, the sense front end, and the motor isolation have a topology worth placing. A missing stack-up does not become a passed USB eye.

- The 512-draw set stays frozen at its current hash, `eac667aaa4e8660cf288984049d6525d7949b64c0a7b94afd29380db53e222a5`, until 470 Ω is on the merged board. It is then retired into a new manifest. The hash is not edited in place. A change to a supply value, a motor resistor, or the reservoir retires it.
- Host Betaflight flight, seed 20261209: hover within ±0.25 m and ±2°, motors dropped on a scripted receiver loss, and a byte-identical rerun. Mass, inertia, thrust, prop, battery, and frame mass are ASSUMED-MODEL until real data exists.
- A second report sweeps other seeds and perturbed mass and thrust. It is a robustness note, not a second pass of the frozen seed.
- Stage 1 (virtual microcontroller) stays stopped until timer DMA and SPI are modeled.
- USB and IMU stay geometry reports until a fabricator stack-up exists. No junction temperature is invented for the 46 mm board.

Simulation cannot prove: EMI, real vibration, video interference with GNSS, thermal behavior in prop wash, real motor response, USB eye quality, or BEC behavior under motor load. Each of these becomes a bench or flight check below.

The diagnostic runs that apply these rules are in `evidence/phase2/sim-review/`.

## 11. Release tiers in detail

These match how current 30.5 mm flight controllers are actually released. Matek H743-SLIM, Holybro Kakute H7, and SpeedyBee F405-class boards publish a pinout, a voltage and current contract, and a wiring drawing. They do not publish a signed requirements audit, and they do not wait for a scope capture of a third-party BEC before the board file is finished. Certified avionics (DO-254) is a different product. This board is not that product.

### T1 Design complete

- A merged board that passes ERC, DRC, opens, and parity gets copper, drill, paste, pick-and-place, and the outline exported and hashed. No order is placed from those files. Buying boards remains a separate decision.
- `REQUIREMENTS_AUDIT.md` records which rows are present and which are open.
- `FAB_CHECKLIST.md` includes a capability check against a named fab.
- `BOM.csv` lists manufacturer part numbers, stock status, and a second source for critical parts.
- `FIRMWARE_TARGET.md` is complete.
- `BRINGUP.md` is written, with its pass criteria stated before testing.

### T2 Order decision (owner signature)

The owner signs after reviewing the fit table, the ASSUMED list, and the open audit rows. Buying boards is a separate decision from file release.

### T3 Bring-up

The criteria for each stage are written in `BRINGUP.md` before the stage runs. Props are off throughout.

1. Inspect under magnification for bridges and wrong orientation.
2. Measure resistance from the 5 V and 3.3 V rails to ground. It must not be near zero.
3. Power from a current-limited bench supply. Set the limit from the load table and record it. Check each rail against its window and record the current.
4. Check USB enumeration and DFU, flash the target, and connect the configurator.
5. Read the IMU, barometer, and blackbox flash.
6. Confirm the receiver link and the GNSS fix and compass, first with the video transmitter off, then on.
7. Connect the chosen ESC and BEC. Measure the 5 V input under motor load and record it against 4.90–5.10 V and 3 A. This closes the ESTIMATED item.
8. Scope the DShot outputs, confirm bidirectional telemetry, and spin each motor with props off.
9. Log gyro bias against temperature with the regulator under load.

### T4 First flight

Criteria are written before testing.

1. Check motor order and direction with props off.
2. Verify receiver-loss failsafe with props off.
3. Fit props. Fly a short tethered hover in a clear space.
4. Review the blackbox log for gyro noise and motor balance. Do not tune from one log.

### T5 Field and range

Criteria and abort conditions are written before testing.

1. Fly free at close range and review logs.
2. Step the distance up gradually. Proposed steps (ASSUMED, owner confirms): 100 m, 250 m, 500 m, 1000 m.
3. At each step, require clean video and healthy control-link margin, confirm GNSS lock holds with the video transmitter on, and keep a return plan and a spotter.
4. Stop at the first step that fails. Report it. Do not skip ahead.

## 12. Scope control

A locked circuit that has used its attempt cap is reported with the three options in section 3. The owner decides. Deferring a circuit is a signed change. The deferred circuit's absence is recorded in `REQUIREMENTS_AUDIT.md` with its effect on T3 to T5.

## 13. Safety

- Props are off for all bench work, USB connection, firmware flashing, and motor tests, until T4 step 3.
- Disconnect the battery before wiring changes.
- Charge LiPo packs on a balance charger in a fireproof bag, and never leave them unattended.
- Use a current-limited supply for first power.
- Wear eye protection whenever props are fitted and powered.
- Verify failsafe before any free flight.
- The operator checks local rules on visual line of sight, spotters, transmit power, and import where the quad is flown.

## 14. Reporting

Every report includes:

- a tier status table
- a VERIFIED, ESTIMATED, and ASSUMED table
- opens listed by net
- what changed since the last report
- items waiting on an owner decision

Stop and ask at every point this document names.
