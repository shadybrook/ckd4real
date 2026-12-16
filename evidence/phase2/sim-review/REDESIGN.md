# Ranked changes from the diagnostic ngspice runs

ESTIMATED. ngspice 42 solved the three envelopes below. Every trace reached its stop time, the intentional failing controls were detected, and the boundary cases repeated at half the maximum timestep moved by less than 5 mV. These runs are not the 512-draw qualification set, and they do not authorize applying power to a board. The routed KiCad board was not in this checkout and was not modified.

Replay with `python3 model/accessory_power.py --verify`, `python3 model/sense_front_end.py --verify`, and `python3 model/motor_isolation.py --verify`.

## 1. Keep the accessory buck-boost and the two port switches

The averaged TPS630701 envelope, followed by two independent TPS2553 switches, holds both ports inside 4.80 V to 5.10 V and the core inside 3.185 V to 3.415 V for the operating cases.

| Case | Receiver minimum | Core minimum | Reservoir minimum |
| --- | ---: | ---: | ---: |
| Steady, 5.00 V setpoint | 4.975 V | 3.298 V | 4.772 V |
| Adverse DC, 4.95 V setpoint, 135 mΩ switches | 4.915 V | 3.265 V | 4.601 V |
| Both ports step to 200 mA, 22.5 µF effective output cap | 4.895 V | 3.298 V | 4.773 V |
| 650 µs input dip | 4.915 V | 3.265 V | 3.835 V |
| One port shorted | 0.017 V on the short, 4.962 V on the other port | 3.298 V | 4.746 V |

The 650 µs dip pulls the reservoir to 3.835 V and leaves 0.477 V between the LDO input and the core, above the 0.140 V dropout ceiling used here. The core voltage stays on its setpoint. A one-port short limits at 342.3 mA and the other port stays up. The defeated-regulator control falls to 3.924 V on both ports while the core stays at 3.298 V, so the checker catches a buck-boost that has stopped regulating.

No output-capacitance change comes out of this envelope. The slow 20 µs loop bound, which is not the primary gate, still bottoms at 4.865 V. Forced-PWM switching ripple is not in the averaged model. The datasheet's 50 mV figure is the PFM comparator ripple and was not applied.

The BEC model is a current clamp behind the development path resistance. Settled input current is 0.84 A to 0.87 A in the operating cases, and 1.04 A while one port is shorted. On the adverse 650 µs dip the 2 A clamp saturates and the dip draws 2.81 A. Cold start and that dip were rerun at 3 A, 4 A, and 5 A. The first 0.2 ms of the ramp sits on whichever clamp is fitted, including a 15 A probe, because the averaged input-current formula runs away while the input is still below a volt. That spike is not the BEC size. After it, cold start draws 0.87 A and the dip draws 2.81 A, with the ports at 4.915 V and the core at 3.265 V. The required source rating from this envelope stays 3 A. The defeated regulator still leaves the port window. The 3 A figure is the external-BEC source contract and stays estimated until a built board is measured. That measurement is bring-up, not a layout gate. [bec-rating](bec-rating/README.md).

## 2. Keep the U-DFN regulator and reject the SOT-223 substitute

Settled dissipation is about 0.49 W to 0.59 W. At 70 °C ambient and the datasheet reference-board thermal resistance:

- U-DFN3030-8 at 70 °C/W reaches 108.4 °C on the 5.10 V heat case. The limit used here is 125 °C, below the 150 °C thermal-shutdown threshold. The copper assumption is Diodes Note 9: a 2 × 2 inch FR-4 board, the minimum recommended pad, and thermal vias. The 46 mm flight board is a different copper area, so this junction number does not clear the flight board.
- SOT-223 at 110 °C/W reaches 130.3 °C on that heat case and 126.5 °C on the warm start. Both are above 125 °C.

The fitted part remains the AP7361C-33FGE-7, with a via field under the exposed pad written into the layout notes. The reservoir stays at the nominal 330 µF. The dip still has dropout headroom, and the heat case does not ask for a lower reservoir voltage.

## 3. Keep the sense dividers and repack the west side

The sense netlist uses 56.2 kΩ + 56.2 kΩ over 10 kΩ, 15 kΩ over 27.4 kΩ, BAV199S bias through 100 kΩ, and an ADG7421F trip at 0.1 V beyond the rails with 23 Ω on resistance. The saved resistor-sweep ranges contain every powered DC point from this solve.

The switch-input gain is 0.0688 V/V on the battery path and 0.539 V/V on the current path. The saved figures are 0.06615 V/V and 0.5188 V/V. At the ADC pins the end-to-end gains are 0.0653 V/V and 0.512 V/V. The scale factors can stay while the board is repacked. `sense_bounds.py` itself is not in this checkout; the comparison is against the ranges saved from that sweep.

Fault behavior:

- +25.2 V on the battery pad is a valid reading. The switch stays on, the fault flag stays high, and the ADC ends at 1.85 V.
- −25.2 V on the battery pad, and ±25.2 V on the current pad, open the switch. The fault flag falls. The ADC peaks are 18 mV, −2 mV, and −17 mV.
- With the enable held low, a 25.2 V battery pad leaves both ADC pins at 0 V.
- With the rail unpowered, the worst rail shift is −129 mV from a −25.2 V current input. That is inside the −0.3 V absolute floor and inside the earlier 190 mV resistor bound.
- The defeated-clamp control drives an ADC pin to 4.721 V and is flagged.

The divider and the clamp do not need a value change. The next layout step is the west-side repack that frees the ADG7421F, including its bypass and its escape, and moves the adjacent NRST and VDDA copper only with the analog return preserved. Pack voltage stays off the ADC pad on the active board until that candidate has zero opens and zero parity discrepancies.

## 4. Place the motor switch in a reserved corridor, and treat a driven short as a pin fault

The TMUX1511 envelope uses 4.5 Ω maximum on resistance, 100 nA powered off-state leakage, and the 2 µA powered-off maximum at 3.6 V. The external enable pulldown is assumed to be 100 kΩ because the capture is not in this checkout. The internal select pulldown is 6 MΩ. Channels 3 and 4 are copies of the witness channel in this envelope.

- Enable held low, MCU pin driven high: the ESC pin sits at 10 mV. During the supply ramp the same pin peaks at 128 mV while the rail is still below 0.5 V, then returns to 10 mV. Both are under the 0.8 V level used here as a command.
- A 3.6 V stimulus with the rail at 0 V produces 2.00 µA into a grounded MCU pin, equal to the datasheet maximum. A 5 V stimulus is outside the 3.6 V powered-off rating and is flagged. The model does not add a breakdown current above 3.6 V.
- Enable stuck high while the MCU pin is high: the ESC pin rises to 3.297 V. The checker flags it. The witness pin, whose MCU side is held low, stays at 0 V.
- A driven line shorted at the connector collapses that ESC pin to 1.6 mV and leaves the witness pin at 0 V. With the weak 65 Ω driver bound plus the fitted 33 Ω, the pin sources 32.2 mA. A stiff pin, bounded here as a 0 Ω driver, sources 87.9 mA through that same 33 Ω. Both are above the 20 mA per-pin absolute maximum, and above the 8 mA ordinary GPIO source current.

The follow-on sweep in [motor-series](motor-series/README.md) replaces the 33 Ω part for a short lead. A 470 Ω series resistor keeps a stiff-driver short at 6.95 mA and a weak-driver short at 6.12 mA, both inside the 8 mA ordinary GPIO current. A 1.25 µs pulse into an assumed 100 pF lead stays inside ±10% at the 2.0 V and 0.8 V thresholds, and the half-timestep width moves by less than 5 ns. The lead sweep in [motor-lead](motor-lead/README.md) extends that result: 470 Ω holds the pulse for both pin bounds up to 150 pF. 180 Ω and 220 Ω extend the lead to 330 pF, with stiff-pin short currents of 17.9 mA and 14.7 mA. Neither covers a 470 pF lead, and a 1 nF lead is outside every surveyed resistor that stays under 20 mA. The 33 Ω control still sources 87.9 mA and is detected.

The switch does the job it was added for: default-off, and powered-off isolation up to 3.6 V. The series resistor is what limits a driven short. A connector TVS does not change that current. Placing the switch is justified, with 470 Ω in series on each motor line when the lead is 150 pF or less. A longer lead, up to 330 pF, needs 180 Ω or 220 Ω and accepts a short current of 17.9 mA or 14.7 mA. The place to put the switch is a repack, with the corridor reserved before the surrounding copper is filled. The three failed routes of the present resistor strip are closed.

## Order of the later layout work

1. Write the U-DFN via field into the layout notes and keep the SOT-223 land off the board.
2. Repack the west side for the sense switch, then route that candidate in its own copy.
3. Repack the motor-resistor strip or the flash package, reserve the TMUX1511 site, and route that candidate in its own copy.
4. Treat 3 A as the external-BEC source contract for the adverse dip. The number stays estimated until bring-up on a built board.

USB eye, DShot bit timing, and the 512-draw set wait until those candidates exist. No Gerbers and no merge into the active board come from this review.
