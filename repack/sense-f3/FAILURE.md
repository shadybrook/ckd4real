# Sense floorplan 3, front, after moving one test point

Not routed. No parts were added. This is not a coordinate change of the back windows. The front was searched for a 16 × 14 mm rectangle clear of front tracks, vias, and the microcontroller body. None exists. Each of the 25 test points was then ignored in turn, which is the effect of moving that one part off the search. The best case, ignoring TP15 at (94.15, 86.35), still produced zero 12 × 10 mm rectangles.

The through-board vias in the left-front window are the same field as the west window. Narrowest free gap:

- Endpoints (103.36, 97.84) and (103.36, 98.49), both GND
- Free channel 0.10 mm

Classification: true blockage. Moving one non-locked test point does not open a rectangle for the cluster. The ADG7421F courtyard was not shrunk.
