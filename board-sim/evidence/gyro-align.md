# U2 pin 1, read from CAD

11 December 2026. Read from `rev-c/rework/cad/Quad-FC-RevC.kicad_pcb`. Not measured on a powered chip. `GYRO_1_ALIGN` in `board-sim/target/QUADFC_H743/config.h` is unchanged.

## Placement

U2 is the footprint `Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y` at (111, 101.5) mm, rotation 0, value ICM-42688-P. The footprint description cites the LSM6DS3TR-C datasheet, not the ICM-42688-P datasheet.

In that footprint, +Y is up. Pad 1 is at local (-1.1625, -0.75) mm. The pin-1 silk triangle is further toward local -Y, around (-1.61, -1.36). With rotation 0, local -Y is board -Y.

The user drawing text "FRONT" is at (113, 72). U2 is at y = 101.5. Board -Y points from the gyro toward that FRONT label. Pin 1 faces FRONT.

## Pin 1 function

Pad 1 is net `IMU_MISO`. ICM-42688-P pin 1 is the serial data output. LSM6DS3 pin 1 is also SDO. Pin 1's function can be tied to the ICM-42688-P pin 1. That is why this is not treated as "pin 1 cannot be identified."

The other pads on this footprint, for the record: 2 and 3 reserved, 4 `IMU_INT`, 5 and 8 `IMU_3V3`, 6, 7, and 9 GND, 10 and 11 reserved, 12 `IMU_CS`, 13 `IMU_SCK`, 14 `IMU_MOSI`.

## Alignment not assigned

Betaflight's `CW0_DEG` means the sensor X and Y axes match the board axes. This CAD read establishes where pin 1 points. It does not include the ICM-42688-P axis figure that says which way +X and +Y point from pin 1. No rotation enum is proposed. `CW0_DEG` stays a placeholder.

The wrong datasheet URL on the footprint is a documentation defect on the land pattern. It is not, by itself, proof that the copper pads are the LSM6DS3 netlist. The nets above were checked against the ICM pin order only for pin 1.
