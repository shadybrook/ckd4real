# Sense floorplan 1, west back

Not routed. No parts were added. `cad/` was not edited.

The cluster has to sit in one back-side rectangle clear of vias, back-side tracks, the mounting holes, and the microcontroller body (U1 at (112.25, 89.5), body from (105.25, 82.5) to (119.25, 96.5)). The part list is the ADG7421F, the BAV199S, the dividers, the bias resistors, the series resistors, and three 100 nF capacitors. That set, in the earlier back-side placement, occupied about x = 90 to 105.6 mm and y = 74.5 to 89.2 mm, roughly 16 by 15 mm. D21, D22, and R58 are not in the list.

The search on the verified board found no clear rectangle of 16 × 14, 12 × 10, or 10 × 8 mm. The largest clear opening on the back is 6 × 4 mm. That holds the 3.0 × 3.5 mm switch courtyard and does not hold the cluster.

West window (89, 80) to (105, 100), 32 vias. Narrowest free gap:

- Endpoints (103.36, 97.84) and (103.36, 98.49)
- Both nets GND
- Center distance 0.65 mm
- Free channel 0.10 mm after the 0.55 mm via diameters

Classification: true blockage. The gap is under the 0.15 mm clearance, and it is far under the cluster. Escapes were going to aim west, away from the MCU. There is no rectangle to escape from.
