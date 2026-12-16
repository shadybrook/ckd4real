# TMUX1511 placement, one search

The resistor strip is R1 to R4 at x = 122.8 mm. This placement is not that strip. U30 was put at (92.5, 103.5), in a 4 × 4 mm opening the search treated as clear of vias, front track samples, the microcontroller body, and those four resistors.

KiCad 10.0.8:

```
Found 12 violations
Found 0 unconnected items
Found 1 schematic parity issues
```

The violations are 9 silk-over-copper, 2 courtyard overlaps, and 1 silk overlap. Parity: extra footprint U30. The switch is not on `cad/`. No second placement was made, and the old resistor-strip routes were not run again.
