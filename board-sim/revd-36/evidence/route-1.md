# Route attempt 1

11 December 2026. One route of floorplan 1 was run and then taken off the board.

The router produced 1158 segments and 144 vias in 59 seconds. KiCad 10.0.8 on that copper reported 55 shorts, 79 clearance errors, 88 rear mask bridges, 24 hole-clearance errors, 3 copper-to-edge errors, and 2 crossing tracks. Those tracks were deleted. The placement, the two regulator vias, and the three zones remain.

## Classification

This is a clearance failure, not a missing net. The grid step is 0.1 mm and the clearance test uses a chessboard distance, which is coarser than the board's 0.15 mm rule. A path the grid accepted is not a path that passes design-rule check. A finer grid on this same placement is not a new attempt.

The pads the router did not finish, counted by net: ground 40, core 13, accessory 5 V 10, USB D+ 4, USB D− 4, and the motor nets M1 and M3. The report is `routes.json`. The design-rule report of the removed copper was not kept, because that copper is not the board.

## What remains on the board

`drc-floorplan.json` is the check after the tracks were removed.

- Schematic parity: 0
- ERC: 0 errors, 4 inherited pin-to-pin warnings (`erc-floorplan.json`)
- Unconnected items: 284
- Other violations: 2 starved thermal spokes (U30 pad 1 and D30 pad 3 on the back ground zone), 4 library mismatches because the mounting holes were drilled at 3.2 mm instead of the library's 4 mm, 2 silkscreen clips, and 1 isolated core-rail fill because no via reaches In2 yet
