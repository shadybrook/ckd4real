# Virtual boot: what it proves and what it can't (11 Dec 2026)

Renode 1.17.1 runs the real QUADFC_F722 ELF on `sim/board-c/qfc-c.repl` (the STM32F746 platform plus ITCM, the ICM-42688-P model on SPI1, and the W25Q128 model on SPI2). The run is `python3 sim/board-c/boot.py`, and the result is `result.json`.

**Proved in emulation**
- The image loads: the flash words match the ELF.
- Reset reaches `main`, then `tasksInit`, then the `scheduler`, with no HardFault in 2 s of emulated time.
- The firmware's own gyro detection on SPI1 finds the ICM-42688-P (`detectedSensors[GYRO] = 13`). That shows the gyro bus, the chip select and the driver are all set up the way the board is wired.
- The firmware sends the flash JEDEC-ID command (0x9F) on SPI2, the bus the W25Q128 sits on.
- The firmware's barometer auto-detection on I2C1 finds the BMP581 at 0x47 (`detectedSensors[BARO] = 12`, `BARO_BMP581`), after probing 0x76 for the other compiled-in drivers. With the model's chip ID set to 0x00, it records no barometer and the check fails. The model identifies only; pressure reads zero.

**Tool-limited, not proved:** flash identification.
- Betaflight's F7 SPI driver moves two bytes per 16-bit data-register access during multi-byte transfers (`src/platform/STM32/bus_spi_ll.c`, around line 337).
- Renode's `STM32SPI` F7 model moves one byte per access and logs `Unhandled bits [8-10], [12]` on CR2 (data size and FIFO threshold).
- So the 4-byte ID read reaches the model as 2 bytes, and the firmware never sees EF 40 18.

Static evidence that covers the gap:
- `loop/check_pinmap.py` shows SPI2 SCK/MISO/MOSI/CS land on U3 pins 6, 2, 5 and 1.
- Betaflight builds `USE_FLASH_M25P16` for this target (`common_pre.h`), and its table lists JEDEC `0xEF4018` (`flash_m25p16.c`).
- The bench confirms it at BRINGUP step 4 (`status` shows the flash size).

**Not attempted in emulation:** gyro data streaming (DMA plus EXTI), DShot timer-DMA, USB, and ADC readings. These are bench steps.
