# Sense repack, rejected

One routing attempt of a new west-side placement. The verified board in `cad/` was not modified.

The copy places the ADG7421F, the BAV199S bias pair, the locked dividers, and the ADC filters on the back. NRST and VDDA back-side copper that crossed the switch courtyard was moved around it. Each switch pad got a straight escape before the new nets were routed once.

KiCad 10.0.8 on this copy:

| Check | Result |
| --- | --- |
| ERC | 0 errors, 4 strap warnings |
| DRC | 277 violations, including 39 shorts and 106 clearance errors |
| Opens | 22 |
| Schematic parity | 4 discrepancies |

The route does not pass the gate, so this copy is rejected. The motor-corridor repack does not start, and the active board is not replaced. The frozen 512-draw hash is unchanged.
