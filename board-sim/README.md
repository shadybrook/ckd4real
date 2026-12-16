# Quad-FC board simulation

This folder is a separate subproject. It does not modify `cad/`, `evidence/`, `model/`, or anything under `rev-c/`. Codex can keep going on the Rev C board, and can read this folder when the firmware image and the virtual chip are the subject.

Nothing here has been flown. Nothing here has been flashed to a physical chip. The timer-DMA gate in [sim/dma_gate.md](sim/dma_gate.md) is not passed, so motor outputs and a closed-loop flight are not claimed.

## What is here

| Path | Role |
| --- | --- |
| [target/QUADFC_H743/config.h](target/QUADFC_H743/config.h) | Betaflight config for the schematic pin map. Local only. No Betaflight `REFERENCE` hash. |
| [scripts/build.sh](scripts/build.sh) | Checks out Betaflight `e1187fde` under `third-party/` (gitignored) and builds `CONFIG=QUADFC_H743`. |
| [sim/sensors/](sim/sensors/) | ICM-42688-P, BMP390, and W25Q128JV identification models, with `test_ids.py`. |
| [scripts/make-repl.py](scripts/make-repl.py) | Turns Renode's `stm32h7.repl` into a board platform with SPI1 and SPI2 instantiated. |
| [sim/dma_gate.md](sim/dma_gate.md) | Why DShot is not run from this folder. |

`third-party/betaflight` is a local checkout of that commit. The config copied into it is generated from `target/`. Edit the copy under `target/`, then run `scripts/build.sh` again.

## Pin map the image was built from

Taken from the firmware plan's verified Rev B netlist table. Rev C kept these pins. Gyro alignment `CW0_DEG` is a placeholder: the part's rotation on the board has not been measured. Current-meter scale is Betaflight's default, not a calibrated value for this shunt.

| Function | Pins |
| --- | --- |
| Gyro ICM-42688-P, SPI1 | PA5 SCK, PA6 MISO, PA7 MOSI, PC4 CS, PC5 INT1 |
| Baro BMP390, I2C1 at 0x76 | PB8 SCL, PB9 SDA |
| Flash W25Q128, SPI2, single-bit | PB13 SCK, PB14 MISO, PB15 MOSI, PB12 CS |
| Motors, TIM8 CH1–CH4 | PC6, PC7, PC8, PC9 |
| ESC telemetry UART5 RX | PD2 |
| CRSF USART3 | PD8 TX, PD9 RX |
| GNSS UART4 and compass I2C2 | PC10 TX, PC11 RX, PB10 SCL, PB11 SDA |
| Spare USART2 | PD5 TX, PD6 RX |
| Pack and current ADC | PC0, PC1 |
| USB VBUS detect | PA9 |
| Beeper, LED | PE2, PE3 |
| HSE | 8 MHz |

The flash driver is `USE_FLASH_M25P16` because that SPI-NOR table accepts JEDEC `EF 40 18`. Betaflight's `USE_FLASH_W25Q128FV` driver in this commit is compiled only for quad/octo SPI. This board ties IO2 and IO3 to VDD, so quad commands are a fault in the sensor model.

## Virtual flash

`scripts/make-repl.py` deletes the SPI1 and SPI2 placeholder tags and adds `SPI.STM32H7_SPI` at `0x40013000` and `0x40003800`. The generated platform is `sim/renode/generated/quad-fc.repl`. The runnable emulator is Renode 1.17.1 in `third-party/Renode.app`. The repl was regenerated from that package. The boot result is [evidence/boot.md](evidence/boot.md): with 17 MPU regions the scheduler hook fires, and `STM32H7_SPI` refuses the Python sensor model. Fabrication is still closed. The defect list is [evidence/DEFECTS.md](evidence/DEFECTS.md), and the gate map is [evidence/FABRICATION_GATES.md](evidence/FABRICATION_GATES.md).

## How to rebuild

```sh
cd board-sim
python3 sim/sensors/test_ids.py
python3 scripts/make-repl.py
./scripts/build.sh
```

The ELF hash is written to `evidence/elf.sha256`. The ELF itself stays local (`*.elf` is gitignored).
