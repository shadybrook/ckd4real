# Back-side sense copy

The switch is on the back. This copy was routed once before this milestone. Milestone M1 refilled the zones and did not route it again.

KiCad 10.0.8 on 10 December 2026:

| Check | Result |
| --- | --- |
| ERC | 0 errors, 4 strap warnings (U2 pin 9, U3 pin 5, U4 pins 3 and 7) |
| DRC | 88 violations |
| Opens | 36, listed by net in [OPENS.md](OPENS.md) |
| Parity | 5 discrepancies: D20 pins 2 and 5 have no net, and D21, D22, and R58 have no footprint |

The board hash changed when the zones were saved, from `99a578cb660bf87ac52b627df9f44551952524ab94f8ad9da826cf6633606a7a` to `e84da7b9983a2bf14049ce77727defc7e5127dba4642c49c95f2dee8af0a7302`.

Back-side silk is inside the outline. The J1 front courtyard crosses the right edge. The gate fails. `cad/` is not replaced. The motor corridor does not start from this copy.

Counts from pcbnew: 462 pads, 191 vias, 859 segments. The full read is `evidence/phase2/prototype/m1-baseline/sense-back-geometry.txt`.
