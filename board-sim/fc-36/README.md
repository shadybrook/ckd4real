# 36 mm copy

This is a copy of `rev-c/rework/cad`. The original Rev C files were not edited.

The schematic is the same circuit. The board outline is now 36 × 36 mm, from (93, 73) to (129, 109), which is the usual 4-inch stack size. The 30.5 mm screw pattern is unchanged. The mounting holes are drilled at 3.2 mm instead of 4.0 mm, so about 1.15 mm of board remains outside each hole. The old copper was removed because those tracks belonged to the 46 mm placement.

Parts whose pads crossed the new edge were shifted inward until the pads sit inside it. `cad/placement-36.txt` records the result of that move. Pads are inside the outline. Same-side pad boxes still overlap, so this file is a starting placement, not a finished board and not a factory package.

The USB plug was only pulled inboard. It still faces the side. Pulling the edge parts inward created 69 same-side pad collisions. The largest are U11 on J4, J1 on U8, J3 on U10, and U4 on the gyro U2. A top exit for USB, and a real pocket for the sense switch, are the next placement decisions. Those two are what failed when this circuit was last squeezed onto a tighter board. This copy is not a factory package.
