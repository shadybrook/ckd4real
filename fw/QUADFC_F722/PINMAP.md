# QUADFC_F722 shared-core pin map (Board C and Board B)

Source: `fw/QUADFC_F722/config.h`. Derived from Betaflight's flown `HBRO/KAKUTEF7MINIV3` target (STM32F722RET6, LQFP64), so the timer and DMA assignments are proven in flight rather than computed here. The MAX7456 (analog OSD) and camera-control pins are dropped, because the VTX uses MSP DisplayPort.

| Function | Pin | Peripheral | Notes |
|---|---|---|---|
| Motor 1–4 | PB0, PB1, PB4, PB5 | TIM3 CH3/CH4, TIM3 CH1/CH2 (via TIMER_PIN_MAP) | DShot burst (DMAR) on one timer; 470 Ω series (locked) |
| Gyro SPI | PA5/PA6/PA7, CS PB2, INT PA4 | SPI1 | ICM-42688-P |
| Flash SPI | PB13/PB14/PB15, CS PB12 | SPI2 | W25Q128JV, blackbox |
| Baro/mag | PB8/PB9 | I2C1 | U7 BMP581 at 0x47 (on board); GNSS pads P11/P12 for a compass or a breakout barometer (BMP280/BMP388/DPS310, auto-detected) |
| VTX (MSP DisplayPort) | PA9/PA10 | UART1 | |
| Receiver (CRSF) | PA2/PA3 | UART2 | |
| GNSS (Board C) | PB10/PB11 | UART3 | |
| Spare pads | PA0/PA1, PC6/PC7 | UART4, UART6 | |
| VBAT sense | PC0 | ADC1 | 10k/1k divider, scale 110 |
| Current sense | PC1 | ADC1 | from ESC current pad |
| USB | PA11/PA12, detect PC9 | OTG_FS | |
| SWD | PA13/PA14 | | test pads |
| LED / beeper | PD2 / PC8 | | beeper inverted |
| HSE | PH0/PH1 | | 8 MHz crystal |

The gate is `fw/QUADFC_F722/build.sh`, run inside `electrical_replay` for Board C. It must exit 0 and produce an ELF.

Still to do: a bench test of bidirectional DShot on all four motors, because this board inherits Kakute's map but not its proof.
