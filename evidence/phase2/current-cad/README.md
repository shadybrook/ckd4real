# Verified CAD checkpoint

KiCad 10.0.8 rechecked the active schematic, PCB and project from a clean archive of `393cd8b`. Those three files match `2bbc291`. The acceptance criteria match the approved `d2aecdd` version byte for byte.

- **VERIFIED** 0 PCB DRC violations, 0 unconnected pads and 0 schematic parity discrepancies. The KiCad run refilled zones and checked parity. [Text report](clean-drc.txt) and [JSON report](clean-drc.json).
- **VERIFIED** 0 schematic errors and 4 existing direction warnings for the IMU and barometer configuration straps and flash WP/HOLD straps. [ERC report](clean-erc.txt) and [strap dispositions](../../phase1/schematic-capture.md).
- **VERIFIED** USB D+/D− planar length mismatch of 0.414 mm in either connector orientation, with equal via counts. [USB geometric readback](usb-geometry.txt).
- **VERIFIED** 4 connector mappings and 25 front test pads. [Readback](../exposed-pins-baseline.txt).
- **VERIFIED** outline of 46.000 × 46.000 mm and mounting centres at 30.50 × 30.50 mm, with 0.520 mm closest plug-envelope clearance in the nominal planar Turbo35 screen. The post, plug and installed height assumptions are described in the [compact fit readback](../compact-fit-readback.txt).

This is a check of the committed base CAD. The protected ADC and connector additions are separate Phase 2 candidates. The final Phase 2 gate requires those functions to pass on the active design.
