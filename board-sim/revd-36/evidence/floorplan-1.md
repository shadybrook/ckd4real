# Floorplan 1

11 December 2026. The copy is `board-sim/revd-36`. Rev C, Rev B, and `board-sim/fc-36` were not edited.

## What was reserved before copper

- Outline 36 × 36 mm, from (0, 0) to (36, 36). Screws on the 30.5 mm pattern. Drills are 3.2 mm, so 1.15 mm of board remains outside each hole.
- U20, the ADG7421F, is on the back at (8.6, 8.6). C45, its 100 nF bypass, is beside it. Other parts stay 1 mm outside that switch courtyard.
- U30, the TMUX1511, is on the back at (28.2, 10.6), with R1–R4, the four 470 Ω resistors, in a row at y = 7.3.
- J1, the top-mounted USB-C receptacle, is on the top face. Its shell opening points at the east edge and the courtyard stays inside the outline.
- U5, the AP7361C, is on the west edge. Four 0.6 / 0.3 mm vias sit in its exposed pad.

## Result

All 149 footprints are inside the outline. KiCad 10.0.8 schematic parity is 0. The placement DRC, before any signal routing, is in `drc-floorplan.json`. The 46 mm copper was deleted because those tracks belonged to the old placement. Inner ground is on In1, the core rail is on In2, and a ground zone is on the back. Those zones use a solid pad connection so a spoke is not required.

KiCad 10.0.8 reports 0 schematic parity errors and 0 ERC errors (4 inherited pin warnings). With the signal copper removed, DRC reports 284 unconnected items, 2 starved thermal spokes, 4 library mismatches from the 3.2 mm drills, 2 silkscreen clips, and 1 isolated core-rail fill. There is no courtyard overlap and no short. The route that was tried is in `route-1.md`. Factory files were not exported.
