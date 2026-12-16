"""Boot-identification checks. Run from board-sim/: python3 sim/sensors/test_ids.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from models import Bmp390, Icm42688, W25q128


def spi_read(dev, reg: int) -> int:
    dev.select()
    dev.transfer(reg | 0x80)
    return dev.transfer(0)


def main() -> None:
    gyro = Icm42688()
    who = spi_read(gyro, Icm42688.WHO_AM_I)
    if who != 0x47:
        raise SystemExit(f"gyro WHO_AM_I {who:#04x}")

    baro = Bmp390()
    if not baro.start(0x76, False):
        raise SystemExit("baro 0x76 nacked")
    baro.write(0x00)
    baro.start(0x76, True)
    if baro.read() != 0x60:
        raise SystemExit("baro chip id")
    if baro.start(0x77, False):
        raise SystemExit("baro 0x77 answered")

    flash = W25q128()
    flash.select()
    flash.transfer(W25q128.RDID)
    jedec = (flash.transfer(0) << 16) | (flash.transfer(0) << 8) | flash.transfer(0)
    if jedec != 0xEF4018:
        raise SystemExit(f"jedec {jedec:#08x}")
    flash.select()
    flash.transfer(0xEB)
    if flash.quad_faults != [0xEB]:
        raise SystemExit("quad command was not flagged")

    print("sensor ids ok: gyro 0x47, baro 0x60 at 0x76, flash EF4018, quad flagged")


if __name__ == "__main__":
    main()
