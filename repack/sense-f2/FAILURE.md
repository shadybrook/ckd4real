# Sense floorplan 2, south back

Not routed. No parts were added. This is not a shifted copy of floorplan 1. The window is south of the microcontroller, between the body and J2, and the escapes were going to aim south, with the power and bias nets before the ADC nets.

South window (98, 98) to (120, 112), 44 vias. The same board-wide search found no clear 10 × 8 mm rectangle. Narrowest free gap in this window:

- Endpoints (107.095, 104.4125) VDD and (106.176, 104.500) M2
- Center distance 0.923 mm
- Free channel 0.373 mm after the 0.55 mm via diameters

Classification: true blockage. A 0.373 mm channel does not admit the cluster, and it is the wrong side of the motor nets to drop a clearance. No route was started.
