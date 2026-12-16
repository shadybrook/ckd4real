# Whoop envelope

11 December 2026. Screen of the Rev C courtyards. The 36 mm placement was not used. No part was moved.

`screen_whoop.py` reads `/Users/chintandedhia/100xDevs/flight-computer/rev-c/rework/cad/Quad-FC-RevC.kicad_pcb`. It tries to put the processor and the four large connectors (USB, ESC, receiver, GNSS) on a square with a 25.5 mm hole pattern, 2 mm hole keepout, 0.25 mm between courtyards, and 0.5 mm from the copper edge.

Courtyards: processor 17.46 mm square, USB depth 8.94 mm, ESC depth 6.56 mm, receiver depth 6.40 mm, GNSS depth 6.40 mm.

The smallest square that holds those five is **35.0 mm**. Squares of 28, 30, and 32 mm do not. The whoop-class limit used here is an ASSUMED 32 mm. It is not a measured bay. Under that limit, the five parts have no legal outline.

The other parts are not in this screen. A board that already needs 35 mm for the processor and the plugs will not get smaller when the regulators, the sense switch, and the motor switch are added.

## Stop

Placement does not start. The three choices are:

1. Replace the large plugs with a harness, then screen again.
2. Change to a smaller processor package, then screen again.
3. Use two PCBs. That pauses fabrication. It is not started here.
