# Rev B schematic capture and first routing pass

**VERIFIED.** KiCad 10.0.8 reconciled the schematic and PCB with zero schematic parity discrepancies. Independent comparison matched 77 footprints, 241 functional pin/net assignments and 57 explicit unconnected-pin net assignments. The 330 µF reservoir is C1, an off-board assembly item at TP16 and TP17, upstream of the 3.3 V LDO.

**VERIFIED.** ERC returned zero errors and four warnings. They come from explicit operating-mode straps, rather than driven buses.

- U2 pin 9 is fixed low for the unused external synchronization/clock mode. Firmware must keep INT2 output disabled.
- U3 pin 5 is strapped low for the low I²C address. CSB is fixed high for I²C instead of SPI.
- U4 pins 3 and 7 are fixed high for single-bit SPI use with write protection and HOLD deasserted. Firmware must leave Quad SPI disabled.
- U1 VCAP pins are tied to the same internal LDO rail. The embedded local symbol represents one power output and its parallel pad, matching AN4938's wiring. Both 2.2 µF capacitors remain present.

**VERIFIED.** First routed candidate returned zero DRC violations and nine open items, down from 28. See `route-pass-1-drc.json`. The full Phase 1 gate was not met.

Sources: [ST AN4938](https://www.st.com/resource/en/application_note/an4938-getting-started-with-stm32h74xig-and-stm32h75xig-hardware-development-stmicroelectronics.pdf) · [TDK ICM-42688-P](https://www.invensense.tdk.com/en-us/products/consumer/icm-42688-p) · [Bosch BMP390](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp390-ds002.pdf) · [Winbond W25Q128JV](https://www.winbond.com/hq/product/code-storage-flash/qspi-nor/w25q-jv/?__locale=en&partNo=W25Q128JVSIQG).
