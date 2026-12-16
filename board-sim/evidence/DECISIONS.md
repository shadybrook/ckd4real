# Decisions for the first board

11 December 2026. These are the choices just made. They are not a factory order.

## Electrical results

The 5.133 V accessory step and the 24.32 ns USB edge are accepted for a first board. The board copper is not changed for either number.

Added capacitance can shrink the 5.133 V bump in the model. It was not fitted, because the electrical results were accepted and the outline is the change that was requested. Added capacitance would make the USB edge slower, so it is not a fix for the 24.32 ns result.

## Frame

Use a typical off-the-shelf 4-inch frame, not a measurement of the Aking bay. The target is the stack current flight controllers use:

- Board outline 36 × 36 mm
- Screws 30.5 × 30.5 mm, M3
- About 25 mm between top and bottom plates, as published for that class of frame

The release-candidate placement does not fit that outline. Its edge is 46 × 46 mm, from (88, 68) to (134, 114). The centers of the 149 parts span 42.50 mm in X and 41.75 mm in Y. Courtyards extend past those centers. A 36 mm cut on this placement would pass through parts.

A copy with a 36 mm outline is in `board-sim/fc-36`. The original Rev C project was not edited. Pads were pulled inside that outline and the old copper was removed. Sixty-nine same-side pad collisions remain, including the USB plug on U8 and the GPS connector on U10. Factory files were not generated from that copy. They wait until those collisions are cleared by a real placement, not by a smaller rectangle around the old one.

## Virtual gyro

The gyro model is `sim/renode/Icm42688Spi.cs`. Renode compiles it with `include` inside the 1.17.1 binary, so a from-source rebuild was not required. In a one-second boot the firmware clocked a read of register `0x75` and the model returned `0x47`. The log line is `GYRO_WHOAMI 0x47` in `evidence/gyro-whoami.log`. The barometer and the flash chip are not on that virtual bus yet. No command-line `status` text was captured.
