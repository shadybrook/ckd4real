# Board C: owner review in JLC's viewer before ordering

The automated gates cannot see JLC's own part library. The two things that most often go wrong on a first
JLC PCBA order are part rotation (JLC's footprint zero differs from KiCad's) and polarity. Check both here,
about 20 minutes. Files: `hw/board-c/fab/` (`QFC-C_gerbers.zip`, `bom_jlc.csv`, `cpl_jlc.csv`).
`ORDER_NOTES.json` lists every part that needs a rotation look.

## 1. PCB order page (after uploading the Gerber ZIP)

| Setting | Value |
|---|---|
| Layers | 4 |
| Dimensions | JLC should read 36 x 36 mm |
| Thickness | 1.6 mm |
| Outer / inner copper | 1 oz / 0.5 oz |
| Stack-up | JLC04161H-7628 (default 4-layer) |
| Surface finish | ENIG (fine-pitch LQFP and two LGA parts) |
| PCBA | Yes, Standard, both sides |

## 2. Gerber viewer

- [ ] Four copper layers, outline 36 x 36 mm with rounded corners, four 3.2 mm holes on a 30.5 mm square.
- [ ] **In1 is a solid ground plane.** Only round clearances around vias, no tracks. This is the review fix
      from 11 Dec 2026.
- [ ] Top and bottom silkscreen are legible: pad labels, the arrow and "QFC-C r1 2-6S" on the bottom.

## 3. BOM match

- [ ] Every line is matched to the LCSC number in `bom_jlc.csv`. Nothing is left "unmatched" or swapped for
      a different part.
- [ ] Extended parts are accepted (setup fee per part type). U1 STM32F722, U2 ICM-42688-P, U4 LMR33630 and
      U7 BMP581 are the critical ones; check they are in stock on the day.
- [ ] C20, C21 and C27–C29 are CL31A226KAHNNNE (22 uF 25 V 1206), five of them. Don't let JLC substitute
      a lower-voltage or smaller-case part: the 5 V capacitance check depends on this exact part's DC-bias
      curve.

## 4. Placement preview: rotation and polarity

For each part below, check that JLC's rendered part sits on its pads with pin 1 where the board's pin-1 mark
is. If one is off by 90° or 180°, set the rotation in JLC's preview, then write the corrected value into
`cpl_jlc.csv` notes so the next order starts right.

| Ref | Part | Check |
|---|---|---|
| U1 | STM32F722 LQFP-64 | pin-1 dot matches the silkscreen dot |
| U2 | ICM-42688-P LGA-14 | pin-1 corner matches |
| U7 | BMP581 LGA-10 | pin-1 dot top-left |
| U4 | LMR33630 SO-8 PowerPAD | **rotated 180° on this board** (pin 1 on the right, next to input cap C17) |
| U3 | W25Q128 SOIC-8 | pin 1 |
| U5 | AP2112K SOT-23-5 | pin 1 |
| U6 | USBLC6-2SC6 SOT-23-6, bottom | pin 1 |
| D1 | SMBJ28A SMB | cathode band on the VBAT side |
| D2, D3 (D3 bottom) | B5819W SOD-123 | cathode band on the LDO_IN side |
| D4, D5, Q1 (Q1 bottom) | SOT-23 | three-pin orientation |
| D6 | green LED 0603 | cathode to GND |
| Y1 (B) | 8 MHz 3225 | pin 1 |
| L1 | 3.3 uH Sunlord | no polarity; body on both pads |
| J1 | USB-C | opening faces the left board edge |
| J2, J3 | JST-SH | openings face the board edge |

## 5. Then order

- Quantity is your call. Five PCBs with two assembled keeps the first spin cheap; the bring-up checklist
  (`BRINGUP.md`) needs only one working board.
- Claude does not place orders.
