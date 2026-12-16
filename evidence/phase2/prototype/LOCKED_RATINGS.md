# Locked ratings for the next layout

ESTIMATED. These numbers are copied from the saved ngspice evidence. This page does not add a run. Later layout is checked against this sheet. A change to a supply value, a motor resistor, or the reservoir retires the frozen 512-draw hash instead of editing it.

## Motor series resistor

Source: [motor-lead](../sim-review/motor-lead/README.md) and [motor-series](../sim-review/motor-series/README.md).

- The fitted 33 Ω part is rejected. A stiff pin sources 87.9 mA through it. The weak 65 Ω driver bound sources 32.2 mA. Both are above the 20 mA per-pin absolute maximum. The 33 Ω control must keep failing.
- Default fit: **470 Ω** on each of the four motor lines when the ESC lead is **150 pF or less**. Stiff-pin short current 6.95 mA. Weak-pin short current 6.12 mA. Both are inside the 8 mA ordinary GPIO source current. A 1.25 µs pulse stays inside ±10% at 2.0 V and 0.8 V for both pin bounds.
- If the lead is above 150 pF and at most 330 pF, use **180 Ω** (stiff-pin short 17.88 mA) or **220 Ω** (14.70 mA). Both stay under 20 mA. Neither covers a 470 pF lead. A 1 nF lead is outside every surveyed resistor that stays under 20 mA.
- The TMUX1511 stays for default-off (ESC pin at 10 mV with the enable low, 128 mV peak during the supply ramp) and for the 2.00 µA powered-off limit at 3.6 V. It does not replace the series resistor.

## Source current

Source: [bec-rating](../sim-review/bec-rating/README.md).

- The BEC rating is **3 A**. The adverse 650 µs dip draws 2.81 A. Cold start after the opening spike draws 0.87 A. The dip case after its spike draws 1.44 A outside the dip window.
- A 2 A clamp saturates on that dip. Ports at the 3 A rating stay at 4.915 V. The core stays at 3.265 V. Both remain inside 4.80–5.10 V and 3.185–3.415 V.
- The first 0.2 ms of the ramp sits on a 3 A, 4 A, 5 A, and 15 A clamp. That spike is the averaged input-current formula while the input is still below a volt. It is not the BEC size.
- The defeated regulator must still leave the port window. The 3 A number is the source contract for an external regulated BEC. It stays **ESTIMATED** until a built board is measured on a bench supply and then on the chosen BEC. That measurement does not gate layout or the manufacturing files.

## Regulator and reservoir

Source: [REDESIGN](../sim-review/REDESIGN.md).

- Fit the AP7361C-33FGE-7 U-DFN. Keep the 125 °C junction limit. The datasheet reference is 70 °C/W on a 2 × 2 inch board, which gives 108.4 °C at 70 °C ambient on the 5.10 V heat case. The SOT-223 reference reaches 130.3 °C and is rejected.
- The reservoir stays the nominal 330 µF. The 650 µs dip leaves the reservoir at 3.835 V and 0.477 V of headroom above the 0.140 V dropout ceiling.
- The accessory converter stays the TPS630701 with two TPS2553 port switches. A one-port short falls to 0.017 V on the shorted port and leaves the other port at 4.962 V.

## Sense front end

Source: [sense comparison](../sim-review/sense/comparison.csv).

- The dividers stay 56.2 kΩ + 56.2 kΩ over 10 kΩ, and 15 kΩ over 27.4 kΩ, with BAV199S bias through 100 kΩ. The ADG7421F trip stays 0.1 V beyond the rails.
- Battery-path switch-input gain 0.0688 V/V. Current-path switch-input gain 0.539 V/V. ADC-pin gains 0.0653 V/V and 0.512 V/V.
- +25.2 V on the battery pad is a valid reading. −25.2 V on the battery pad, and ±25.2 V on the current pad, open the switch. ADC peaks on those faults are 18 mV, −2 mV, and −17 mV. With the enable low, a 25.2 V battery pad leaves the ADC pins at 0 V. Unpowered, the worst rail shift is −129 mV. The defeated-clamp control reaches 4.721 V and must be flagged.
- Pack voltage stays off the ADC pad until the sense switch is routed with zero opens and zero parity discrepancies.

## Sequence stop

The Rev B project is now in `cad/`, and step 3 is done ([board readback](board-readback/README.md)). The active board passes ERC, DRC, and parity. It still has 33 Ω motor resistors, no sense switch, no motor isolation switch, and no vias under the AP7361C pad. The sequence stops before step 4, the west-side sense repack, until the user releases its single routing attempt. Steps 5 through 10 follow in order: repack the motor corridor with the resistor from this page, merge and record geometry, run the frozen 512-draw set, run the signal checks, count the U-DFN vias, and fill the fab checklist from a real export.

The 512-draw hash stays `eac667aaa4e8660cf288984049d6525d7949b64c0a7b94afd29380db53e222a5`. No order is placed from this page.
