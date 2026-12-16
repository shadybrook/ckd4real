# SPI registration

11 December 2026. One stock slave was registered. It cannot answer the gyro ID.

`STM32H7_SPI` accepts `SPI.GenericSpiFlash` at `@ spi1` with no chip-select index. The working description is `evidence/spi-slave.repl`. The log line is `SPI_REGISTERED GenericSpiFlash` in `evidence/spi-slave.log`.

An integer chip-select (`@ spi1 0`) was rejected: no constructor for that registration point. A Python peripheral was already rejected: the controller does not register that type.

`GenericSpiFlash` answers a flash read-ID command. It does not implement register `0x75` = `0x47`. No stock peripheral in this Renode 1.17.1 build was found that does. A slave with that register would be new C#, which this cycle does not start.

The identification boot was not rerun. A flash model on the gyro's SPI port would not produce `0x47`, `0x60`, or `EF 40 18` from the firmware's gyro, barometer, and flash transactions. The timer-DMA branch was not opened, because no sensor ID was observed.
