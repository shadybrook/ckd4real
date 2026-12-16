# USB edge copy

10 December 2026. One move of J1, then one short reconnect. `cad/` was not replaced.

J1 moved from (130.900, 85.650) to (129.800, 85.650). The front courtyard then runs from x = 125.045 mm to x = 133.975 mm. The outline ends at x = 134.000 mm, so the courtyard is inside the outline.

Thirteen tracks, each 1.10 mm long and 0.15 mm wide, join the old pad anchors to the new pad centers. Existing tracks were not ripped up.

KiCad 10.0.8, zones refilled:

```
Found 37 violations
Found 0 unconnected items
Found 0 schematic parity issues
```

ERC: 4 warnings, 0 errors. The same strap pins as the verified board.

The 37 violations are 12 hole clearance, 10 clearance, 6 solder-mask bridges, 5 shorts, 2 silk-over-copper, 1 courtyard overlap, and 1 plated hole inside a courtyard. The shorts are GND to CC1, GND to USB_VBUS, and GND to the unconnected SBU pad. A short reconnect does not close this move without a clearance break. This copy fails. No second placement of J1 was made.
