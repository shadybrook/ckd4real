# Virtual boot

10 December 2026. The scheduler was not reached. Sensor models were not attached.

## Renode

Runnable binary: Renode 1.17.1, build `1.17.1+20261123gite91f8232b`, .NET 10.0.14, copied to `third-party/Renode.app`.

Source pin that has not been built: `868b1ac` (9 December 2026) at `/tmp/renode-src`. That is eighteen days newer than this binary. The repl generated from `868b1ac` failed to load: `Miscellaneous.STM32H7_DBGMCU` does not exist in 1.17.1. `scripts/make-repl.py` was rerun on the `stm32h7.repl` inside the 1.17.1 package. SPI1 and SPI2 are still instantiated at `0x40013000` and `0x40003800`.

## Flash readback

ELF SHA-256 `9577be1ec5f97e086c581981c8f655b4b3f8af9585a98bbfd76239c9be069ae9`.

| Address | ELF | Renode `ReadDoubleWord` |
| --- | --- | --- |
| `0x08000000` | `0x2001fff8` | `0x2001FFF8` |
| `0x08040000` | `0x7a034a19` | `0x7A034A19` |

Both words match. The first is the initial stack pointer. The second is the first instruction of the main image.

## What the CPU did

Address `0x00000000` in this platform is ITCM, not a mirror of flash. With the vector table left at 0, Renode set PC and SP to 0 and the core locked up at `0xEFFFFFFE`. That log is `boot-vtor0.log`.

The recorded run sets `cpu VectorTableOffset 0x08000000` before start, which is the flash image and matches BOOT0 held low once the missing flash alias is accounted for. Renode then set `PC = 0x080AD4E1` and `SP = 0x2001FFF8`. After 1 ms of guest time the PC was `0x080AD528`, still inside `Reset_Handler`.

The next slice aborted. The log line is:

`CPU abort [PC=0x8045570]: MPU: Trying to use non-existent MPU region. Number of regions: 16, faulting region number: 16.`

`0x08045570` is in `SystemInit`. That loop stores region numbers 0 through 16 into `MPU_RNR` and clears `MPU_RBAR` and `MPU_RASR`. The compare that ends the loop is against 17, so region 16 is written once. This model has regions 0–15 and aborts on 16. The machine then stayed paused, `RunFor` did not return, and the script hit the 180 s wall-clock cap. USART3 produced an empty file. Hooks on `main`, `tasksInit`, and `scheduler` did not fire.

## Seventeen regions

`scripts/make-repl.py` now sets `numberOfMPURegions` to 17 when it copies the 1.17.1 platform. Region 16 is only there so the CMSIS clear loop can store a zero and move on. The H743 still implements regions 0–15. The previous abort log is `boot-mpu16.log`.

The rerun used the same ELF. Flash words matched again. `HIT main` fired, then `HIT tasksInit`, then `HIT scheduler`. The scheduler hook kept firing; the pause request did not stop the later guest-time slice, and the 180 s wall-clock cap ended the run during that slice. USART3 was still empty. No CLI `status` text was printed.

## Sensor attach

One registration was attempted, in `evidence/attach.log`. Renode rejected it:

`Register 'spi1' of type 'STM32H7_SPI' does not provide an interface to register 'gyro' of type 'PythonPeripheral'.`

The SPI controller cannot take the Python sensor model. I2C1 was not reached because the platform file failed on the first registration. No identification line from the firmware exists.

## Not claimed

Timer DMA and DShot were not started. Fabrication gates are unchanged.
