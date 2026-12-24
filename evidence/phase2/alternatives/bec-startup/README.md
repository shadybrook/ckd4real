# BEC start-up and dip-recovery probe

ESTIMATED. A probe beside the locked 3 A rating. It does not change that rating.

## Start-up

The locked envelope's converter draws up to 23.6 A while the input is below 1 V, because it regulates whatever the input is and divides by max(vin, 0.5 V). On the 3 A clamp that holds the source on the clamp for 519 µs of cold start. The control reproduces it.

With the TPS63070 datasheet start-up behavior (start at VIN ≥ 3.0 V, 1 A input limit until 96 % of VOUT), the converter draws 2 mA below 1 V. The current that remains comes from the reservoir charge path and the input capacitor, which are real loads. Cold start then sits above 2 A for 8 µs, at the hand-off from soft-start to regulation at 2.79 ms. On the 0.3 ms adverse ramp it peaks at 2.70 A and sits above 2 A for 60 µs. The height of that hand-off step depends on the loop gain of the averaged envelope, which is assumed. The vendor transient model or a measurement settles it.

## Dip

While the input is held at 4.10 V the BEC supplies 0.86 A. The 2.81 A peak is the 5 µs recovery edge, which recharges the 10 µF input capacitor through the 0.22 ohm path. It sits above 2 A for 5.0 µs. For the next 0.3 ms the reservoir recharges at its 1.00 A limit, and the BEC supplies 1.54 A. Every 2 A and 3 A row holds the ports inside 4.80–5.10 V and the core inside 3.185–3.415 V. The 3 A rating comes from the rule that the clamp must not saturate, not from a rail leaving its window.
