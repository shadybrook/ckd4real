# Frame fit

10 December 2026. The frame is the AkingFPV Freestyle and Racing 4-inch. No drawing or measurement of that frame is in this checkout. The signed outline is 47.200 × 46.000 mm. Blank cells stay blank. The [fit sheet](frame-fit-drawing.html) still shows the earlier 46 mm square and should be read with this table.

`python3 cad/check_compact_fit.py` prints ASSUMED. Its output is [fit-script.txt](m1-baseline/fit-script.txt). It does not score the Turbo35 plates, and it has no path that accepts another frame as this one.

## Fit table

| Item | Value | Method |
| --- | --- | --- |
| Board outline | 47.200 × 46.000 mm, from (88.000, 68.000) to (135.200, 114.000) | Signed outline change, 10 December 2026. Only the right Edge.Cuts line moved. Parts did not move. |
| Mounting holes on this board | 30.50 mm pattern. Centers are 15.250 mm from the board center. Drill 4.0 mm on H1 (`MountingHole_4mm`) | Same read |
| Wheelbase | 180 mm | Page-stated. Not measured here |
| Plate material | 3K carbon, CNC aluminum bottom plate | Page-stated. Not measured here |
| Stack and video patterns | 30.5, 25.5, and 20 mm | Page-stated. Not measured here |
| Motor patterns | 9, 12, and 13 mm | Page-stated. Not measured here |
| Motors | 11XX to 15XX | Page-stated. Not measured here |
| Top and middle plates | 2 mm | Page-stated. Not measured here |
| Arms | 4 mm | Page-stated. Not measured here |
| Body inner width | Bay must clear 47.2 mm by 46.0 mm, plus the plug | Design target for this board. Not a measurement of the frame. A frame made for a 36 mm stack can be too narrow. |
| Plate spacing | Stack height target 25 mm | Design target. Roma F4 publishes 25 mm and Japalura publishes 28 mm. Neither number was measured on this frame. |
| Bottom-plate thickness |  | ASSUMED. Blank until a drawing or a measurement |
| Prop clearance |  | ASSUMED. Blank until a drawing or a measurement |
| Screw and standoff sizes | M3 on the 30.5 mm pattern this board already drills | The pattern is the usual stack. Standoff length is not measured. |
| Arm-bolt positions |  | [TBD]. These bolts are not on this board. Coordinates are not invented. |
| Plug length |  | ASSUMED. Blank until the connector in this aircraft is measured |
| Bend radius |  | ASSUMED. Blank until that connector is measured |
| Antenna separation |  | ASSUMED. Blank until the frame drawing exists |

Nothing in this table is taken from the Turbo35 screen. An order waits on body inner width, plate spacing, and arm-bolt positions.

## 36 × 36 mm comparison

This is a note. The board is not resized and it is not rerouted.

The 46 mm board is centered at (111, 91). A 36 mm board on that same center would run from 93 to 129 mm in x and from 73 to 109 mm in y. Half of 36 mm is 18 mm. The hole centers are 15.25 mm from the center, so a hole center would sit 2.75 mm from the new edge. The seat is Ø4.0 mm, so 2.00 mm of that 2.75 mm is the hole. That leaves 0.75 mm of board outside the hole. The project copper-to-edge rule is 0.5 mm (`min_copper_edge_clearance` in `cad/Quad-FC-RevB.kicad_pro`).

J1 is at x = 130.900 mm. That origin is outside the 129 mm edge of the 36 mm comparison. Keeping the connectors where they are on a 36 mm outline needs a new floorplan and a signature. This note does not authorize that change.

## J1 courtyard

The courtyard still ends at x = 135.075 mm. The signed change moved the right Edge.Cuts line to x = 135.200 mm and did not move J1. The courtyard is 0.125 mm inside the new edge. The copy's DRC was 0 violations, 0 opens, and 0 parity misses.

## Message to the seller

This is a draft. It has not been sent.

> Subject: Dimensioned drawing for the AkingFPV Freestyle and Racing 4-inch frame
>
> I am fitting a 46 mm flight controller to the AkingFPV Freestyle and Racing 4-inch frame. The product page states a 180 mm wheelbase. I need a dimensioned drawing, or a measured sketch, before I decide whether that board outline fits.
>
> Please include the body inner width at the stack, the distance between the top, middle, and bottom plates at the stack, the bottom-plate thickness, the arm-bolt positions relative to the stack center, the mounting-hole patterns and their diameters, and the standoff and screw sizes. The page lists 30.5, 25.5, and 20 mm patterns, 2 mm top and middle plates, and 4 mm arms. Please confirm those and add the dimensions that are not on the page.
>
> A PDF or a CAD file with dimensions is enough. I will not use dimensions from a different frame.

## Measurement protocol

Use this when the frame is in hand. Write each result into the blank cell above. Do not fill a cell from another frame.

| Item | What to measure | Tool | Tolerance |
| --- | --- | --- | --- |
| Body inner width | Inside face to inside face at the flight-controller stack, both axes | Digital calipers | 0.1 mm |
| Plate spacing | Top plate to middle plate, and middle plate to bottom plate, at the stack, with the stack hardware removed | Calipers or a depth gauge | 0.1 mm |
| Bottom-plate thickness | At the stack, away from a hole | Calipers | 0.05 mm |
| Prop clearance | Closest approach of the prop disk to the frame and to the board | The drawing, or calipers with the prop held in place and the motor unpowered | 0.5 mm |
| Screws and standoffs | Thread and length marked on the part | The part, checked with calipers | Match the marking |
| Arm-bolt positions | Center of each arm bolt relative to the center of the 30.5 mm stack holes | The drawing, or calipers from those holes | 0.2 mm |
| Plug length and bend radius | The connector this aircraft will use | That part | 1 mm |
| Antenna separation | Receiver antenna and GNSS antenna to carbon, and to the video transmitter | The drawing first, then a bench check | 1 mm until the drawing exists |
