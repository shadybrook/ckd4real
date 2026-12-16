# M2 sense decision

10 December 2026. The three floorplans failed before a route. `cad/` was not replaced. The motor corridor did not start.

## USB copy

J1 is at x = 129.800 mm on `repack/usb-edge/` and its courtyard stops at x = 133.975 mm, inside the outline. The reconnect did not pass DRC.

```
Found 37 violations
Found 0 unconnected items
Found 0 schematic parity issues
```

Shorts include GND to CC1 and GND to USB_VBUS. The copy fails. No second placement.

## Sense

One part list, not placed: ADG7421F, BAV199S with pins 2 and 5 no-connect, 56.2 kΩ + 56.2 kΩ over 10 kΩ, 15 kΩ over 27.4 kΩ, 100 kΩ bias, 4.7 kΩ series, three 100 nF. D21, D22, and R58 stay off.

KiCad 10.0.8 read of `cad/Quad-FC-RevB.kicad_pcb`: 183 vias, 228 back-side track segments. Clear rectangles of 16 × 14, 12 × 10, and 10 × 8 mm: 0. Largest clear back opening found: 6 × 4 mm, at (97, 69) and along (124, 79) to (127, 88).

| Floorplan | Window | Result |
| --- | --- | --- |
| 1 west back | (89, 80) to (105, 100) | 32 vias. Narrowest free gap 0.10 mm between GND vias at (103.36, 97.84) and (103.36, 98.49). True blockage. |
| 2 south back | (98, 98) to (120, 112) | 44 vias. Narrowest free gap 0.373 mm between VDD at (107.095, 104.413) and M2 at (106.176, 104.500). True blockage. |
| 3 front, one test point moved | whole front, 25 test points | Zero 12 × 10 mm openings even with TP15 ignored. True blockage. |

No opens were created, because nothing was routed. The three options, for a signature if the circuit is deferred:

1. Hand-route the sense cluster in KiCad.
2. Simplify the circuit.
3. Defer it to Rev C.

## Tier status

| Tier | Status |
| --- | --- |
| T1 | Not passed. The verified board is still the clean board. Sense is not on it. J1's courtyard on that board is still outside the outline. |
| T2 | Not passed. Waiting on a frame measurement and a signature. |
| T3 to T5 | Not passed. Waiting on a built board and on you. |

## VERIFIED, ESTIMATED, ASSUMED

| Item | Label |
| --- | --- |
| J1 courtyard after the move, x max 133.975 mm | VERIFIED, pcbnew |
| USB copy DRC 37 / opens 0 / parity 0 | VERIFIED, KiCad 10.0.8 |
| Back clear-rectangle search | VERIFIED, pcbnew on `cad/` |
| Via gaps 0.10 mm and 0.373 mm | VERIFIED, center distance minus 0.55 mm via diameter |
| 3 A BEC, 1 km range | ESTIMATED, unchanged |
| Plug seating after a recessed USB | ASSUMED. The failed copy is not the board to try it on |
| Frame inner width, plate spacing, arm bolts, and the other blank fit cells | ASSUMED. Drawn as [TBD] on the fit sheet |
| Air unit, monitor receiver, ESC, motor, prop, battery, fab | ASSUMED. Not named |

## Waiting on you

- Hand-route, simplify, or defer the sense circuit. Deferral needs a signature.
- Whether to sign an outline change. Pulling J1 in by 1.10 mm puts the courtyard inside and breaks clearance. Growing the outline would cover the present courtyard and needs a signature.
- Frame measurements for the [TBD] callouts.
- A fab, so a stack-up exists.
- The ESC, motor, prop, battery, air unit, and the LCD receiver.
