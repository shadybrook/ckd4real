# Sense placement A, stopped before routing

The verified board in `cad/` was not edited. `repack/sense/` was not routed again.

The ADG7421F courtyard is 3.2 × 3.7 mm. With 1 mm outside that box, the back of the verified board has no window that is also clear of vias, back-side tracks, and every other pad. A search for an 8 × 6 mm window and a 6 × 4 mm window, each kept 1 mm off existing pads, vias, and back-side tracks, returned no site. A switch-sized rectangle checked against footprint bounds and vias returned no site anywhere on the board.

The dividers were not placed, and no route was run. A route on a courtyard that fails this check would repeat the rejected copy. Placement B is the next placement.
