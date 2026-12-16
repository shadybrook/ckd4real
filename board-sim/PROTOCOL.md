# Work loop for the 36 mm board

11 December 2026. This is the loop for `board-sim/revd-36`. It is a design loop. It is not a timer, and it does not repeat one prompt.

The 46 mm Rev C project, the Rev B board in `cad/`, and the failed shrink in `board-sim/fc-36` are not edited. No order is placed. A net is not dropped, and a clearance is not waived, to obtain a pass.

## One cycle

Each cycle does one of these, writes a short note under `board-sim/revd-36/evidence/`, and starts the next cycle.

1. Place one block inside the 36 × 36 mm outline.
2. Measure that block: same-side courtyard overlap, pad overlap, and 0.5 mm copper-to-edge. The board clearance is 0.15 mm.
3. If the block fails, change the strategy. A finer nudge of the same placement is not a new attempt. A new attempt moves the block to the other side, turns a connector to a different edge, or reserves a different rectangle.
4. When every block fits, route, refill the zones, and run `kicad-cli` ERC, DRC, and schematic parity.

The blocks, in order, are the mounting holes, the sense switch with its bypass and 1 mm of clear space, the motor switch with the four 470 Ω resistors, the top USB-C connector inside the outline, the regulator with its via field, the processor and the motion sensor, then the remaining parts.

## Stop

Stop only when one of these is true.

- Three different floorplans have failed. A floorplan differs by more than coordinates: a different side, a different edge, or a different reserved rectangle.
- A locked number, the schematic, or the 36 mm outline would have to change.
- ERC has no errors and DRC reports no violations, no opens, and no schematic mismatches, and the factory files are written for review.
- KiCad 10 cannot be run.

A failed route is classified as one of: search budget exhausted, no path under the 0.15 mm clearance, or a true blockage. The note names both ends in millimetres, the nearest blocking pad or net, and the free width at the narrowest point.

After a third failed floorplan, the note offers three options and waits: hand-route in KiCad, simplify the circuit, or defer the circuit. Deferral needs a signature.

## What a pass is

Factory plots are exported only from a board that passed the KiCad checks above. The 5.133 V and 24.32 ns results are rechecked after that copper exists. They are not a reason to stop the placement. A clean design-rule result is not a flight and not an order.
