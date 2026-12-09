# Stage 1a.1: Renode STM32H743 coverage

VERIFIED by reading source, 9 December 2026. Renode was not installed or run, and no firmware was built. This is a static read of the platform description and the peripheral classes it names, so a "model" below means the class exists and is wired in. It does not mean Betaflight runs on it.

Sources, shallow clones:

| Repository | Commit | Files read |
| --- | --- | --- |
| `renode/renode` | `868b1ac` (2026-12-09) | `platforms/cpus/stm32h743.repl`, `platforms/cpus/stm32h7.repl` |
| `renode/renode-infrastructure` | `41eb811` (2026-12-08) | the SPI, Timers, DMA, UART, I2C, Analog, USB, Sensors, MTD and Miscellaneous peripheral classes |

`stm32h743.repl` adds only the SysTick frequency (480 MHz) to the shared `stm32h7.repl`.

## Result

**Stage 1a.1 stops.** The board's motor outputs need timer-triggered DMA for DShot, and the Renode timer model doesn't produce DMA requests. The plan names that as a stop to report, not to work around. The gyro and flash buses are missing from the platform too, but the SPI model exists, so that gap is a configuration task, not a stop.

## Coverage against the board's pin map

| Board function | H743 peripheral | In `stm32h7.repl` | Finding |
| --- | --- | --- | --- |
| Core, NVIC, DWT, SysTick | Cortex-M7 | model | Present. |
| Clocks | RCC | model, `STM32H7_RCC` | HSERDY and PLL1RDY follow their enable bits, so the clock setup should complete. The ready interrupts are tags. |
| Power | PWR | stub, Python | Returns fixed "voltage ready" flags. Other registers log a warning. Enough to boot. Not a power model. |
| Internal flash, 2 MB | FLASH | model, `STM32H7_FlashController` with two 1 MB banks at `0x08000000` and `0x08100000` | Matches the H743VIT6. Image load for 1b is possible. |
| SRAM, ITCM, DTCM, AXI SRAM | | model | Present. |
| GPIO A to K, EXTI, SYSCFG | | model | Present. The AF map routes TIM3 and TIM8 channels 1 to 4 to PC6 to PC9. |
| Motors M1 to M4, PC6 to PC9 | TIM3 or TIM8 CH1 to 4 | model, `STM32_Timer` | **Stop.** PWM output compare reaches the pins. But UDE and CC1DE to CC4DE are register tags, and the burst registers DCR and DMAR exist only as enum values with no register behind them. The timer never requests DMA. Betaflight's DShot needs timer DMA in both its per-channel and bit-bang modes, so no DShot frame can leave the virtual MCU. |
| DMA | DMA1, DMA2, DMAMUX1 | model | Present. Their usefulness for DShot depends on the timer above. |
| Gyro, SPI1 on PA5 to PA7 and PC4 | SPI1 | **missing**, `Tag` "SPI1_/_I2S1" | `STM32H7_SPI` exists and is used for SPI4. RCC already handles the SPI1 enable and reset. The board `.repl` can instantiate it at `0x40013000` and wire its receive DMA through DMAMUX1. This is unverified until it runs. |
| Blackbox flash, SPI2 on PB12 to PB15 | SPI2 | **missing**, `Tag` "SPI2_/_I2S2" | Same as SPI1, at `0x40003800`. |
| SPI transmit DMA | SPI | partial | The model accepts TXDMAEN but signals only receive DMA. Its own comment says transmit needs no special logic. Check this against Betaflight's gyro DMA mode before relying on it. |
| Baro, I2C1 on PB8 and PB9 | I2C1 | model, `STM32F7_I2C` | Present. Transmit DMA is a tag, so the baro driver must use interrupt or polled I2C. |
| Compass, I2C2 on PB10 and PB11 | I2C2 | model | Present. |
| CRSF, USART3 on PD8 and PD9 | USART3 | model, `STM32F7_USART` | Present. Receive DMA exists in the model but isn't connected to DMAMUX in the platform, and the IDLE interrupt is a tag. Betaflight must use interrupt receive, or the board `.repl` must wire the DMA line. |
| GNSS UART4, ESC telemetry UART5, spare USART2 | | model | Present, with the same notes as USART3. |
| Battery and current ADC, PC0 and PC1 | ADC1 and ADC2 | model, `STM32H7_ADC` at `0x40022000` | Present, with DMA on DMAMUX1 channel 9. Channel voltages can be fed from a script. |
| USB, PA11 and PA12 | OTG FS (`usb2`, `0x40080000`) | model, `DesignWare_USB_OTG` | Present, as a USB device model. Whether Betaflight's virtual COM port enumerates on it is unknown. The plan already uses a virtual serial port for MSP. |
| Independent watchdog | IWDG | model | Present. |
| Gyro ICM-42688-P | external part | **missing** | Renode has ICM20948, LSM6DSO and LSM9DS1, but not this part. It needs a custom SPI peripheral: WHO_AM_I 0x47, data-ready on INT1, and the FSYNC rule. |
| Baro BMP390 | external part | **missing** | Renode has BMP180, which has a different register map. It needs a custom I2C peripheral at 0x76 with chip ID 0x60. |
| Flash W25Q128JV | external part | configurable | `GenericSpiFlash` takes a manufacturer ID, type and capacity (EF 40 18). It supports quad commands, so the quad-mode rule needs a monitor that fails the run when one is issued. |

## What unblocks 1a

1. **Timer DMA:** add DMA request outputs to `STM32_Timer`, covering UDE, CCxDE, and the DCR/DMAR burst registers. Then wire them through DMAMUX1 in the board `.repl`. This is a C# change to Renode, so it needs its own test: a timer-driven DMA transfer of a known DShot buffer, checked bit by bit against a GPIO trace. Until that passes, the DShot ESC model in 1c can't receive a frame.
2. **SPI1 and SPI2:** instantiate them in `sim/renode/quad-fc-revb.repl`.
3. **Sensor models:** write the ICM-42688-P and BMP390 models.
4. **Install and run:** install Renode at the pinned commit and boot it with no firmware, to confirm the platform loads with these additions.

None of these was done in this step.
