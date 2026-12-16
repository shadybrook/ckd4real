# Sense placement B, stopped before routing

Placement A found no legal back-side courtyard. This placement moves the same circuit to the front and uses 0402 dividers, inboard of the left edge, clear of the crystal, the USB pair, and the mounting holes.

A 3.2 × 3.7 mm switch rectangle still does not fit there. The left edge is occupied by the buzzer parts, the GNSS connector, and the H1 mounting hole. A search of the whole front, using footprint bounds plus vias, also returned no free switch rectangle. Shrinking the resistors does not shrink the ADG7421F.

No parts were added and no route was run. The sense branch stops. The motor corridor does not start. `cad/Quad-FC-RevB.kicad_pcb` stays the verified board.
