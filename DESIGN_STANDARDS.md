# Quad-FC Rev B design standards

These rules record how the Rev B flight-controller design is allowed to change. They sit beside the locked numbers in the Rev B acceptance criteria. They do not replace those numbers, and they do not relax a trace width, a clearance, a voltage window, or a thermal limit to obtain a pass.

This checkout does not contain the routed KiCad board. Nothing here edits `cad/Quad-FC-RevB`. A candidate stays off that board until it has zero ERC errors, zero DRC errors, zero unconnected items, and zero schematic–PCB discrepancies, and until the electrical cases that justify the new parts have a valid ngspice run.

## Evidence

- **VERIFIED** is a reading of a saved tool report or a measurement.
- **ESTIMATED** is a prediction from a simulation, including a verified ngspice run.
- **ASSUMED** is a limit or a part value that has not been tied to the fitted bill of materials.
- The eight-case development power study is a regression set. A pass there is not the qualification gate.
- Every campaign records the ngspice version, the exact netlist, the log, and the trace. A later check may reuse a trace only when both the engine version and the netlist match.
- A trace is valid only when every sample is finite, the last sample reaches the requested stop time, and the log has no transient-abort or timestep-failure diagnostic. A partial trace is an invalid run.
- Recompute the reported minima from the saved samples. Boundary cases are repeated at half the maximum timestep. A voltage minimum that moves by more than 5 mV, or a pass/fail that changes, invalidates that comparison.
- Every checker includes one intentional failing control. The control must be reported as a detected failure. A checker that passes its control is not evidence.

## Placement

- Place a new multi-pin IC with its bypass capacitor and its escape vias before the surrounding copper is frozen.
- A function added to a finished board gets one placement attempt. The next change is a repack, a different package, or removal of the circuit.
- Three failed routes of one floorplan end that floorplan. A finer grid on the same placement is not a new attempt.
- Do not drop a net, waive a clearance, or exclude a rule to close an open.

## Power

- The core rail, the receiver port, and the GNSS port are separate results. A core pass does not clear a port.
- After the core rail has entered regulation, it stays inside 3.185 V to 3.415 V for the required dips and load steps. The receiver and GNSS ports stay inside 4.80 V to 5.10 V, or inside a narrower limit from the selected module.
- A deliberate short, reverse connection, or defeated regulator is a fault case. The faulted rail may collapse. The rails that are supposed to ride through must stay inside their windows, or the design fails.
- Continuous dissipation uses a stated junction limit. This review uses 125 °C, which is below the AP7361C 150 °C thermal-shutdown threshold. Junction temperature is ambient plus dissipation times the stated thermal resistance. The copper assumption is written next to the number. The published 70 °C/W figure is the U-DFN3030-8 reference board (2 inch by 2 inch FR-4, minimum recommended pad, thermal vias). It is not the 46 mm flight board. A voltage-only pass does not clear the regulator.
- The fitted regulator is the AP7361C-33FGE-7. The SOT-223 thermal resistance is a rejected alternative, not a second pass.

## Exposed interfaces

- A harness pad on the active board connects only through a circuit that has passed its fault cases. Raw pack voltage stays off the ADC pin until that candidate routes clean.
- A powered-off rating is an operating limit, not a suggestion. A stimulus outside that limit is a failed control, not a normal case.
- A series resistor that cannot hold a shorted driver inside the MCU pin's absolute maximum current is reported as a destructive single-pin fault. It is not described as short-circuit protection.
- Behavioral sources are envelopes. They are not a pin-for-pin build drawing, and they do not authorize applying power to a board.

## What these rules leave for later

USB eye compliance, DShot bit timing, IMU SPI timing, and the 512-draw tolerance set remain later gates. They start after the accessory supply, the sense front end, and the motor isolation have a topology worth placing.

The diagnostic runs that apply these rules are in `evidence/phase2/sim-review/`.
