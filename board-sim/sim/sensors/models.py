"""Register models for the three parts this virtual board has to answer at boot.

These speak the transactions Betaflight uses to identify the parts. They are
not electrical models and they do not time a SPI clock.
"""

from __future__ import annotations


class Icm42688:
    """ICM-42688-P on SPI. WHO_AM_I at bank 0 register 0x75 is 0x47."""

    WHO_AM_I = 0x75
    BANK_SEL = 0x76

    def __init__(self) -> None:
        self.bank = 0
        self.writes: list[tuple[int, int, int]] = []
        self._cmd: int | None = None

    def select(self) -> None:
        self._cmd = None

    def transfer(self, byte: int) -> int:
        if self._cmd is None:
            self._cmd = byte & 0xFF
            return 0
        reg = self._cmd & 0x7F
        reading = bool(self._cmd & 0x80)
        if reading:
            value = self._read(reg)
            self._cmd = ((reg + 1) & 0x7F) | 0x80
            return value
        self._write(reg, byte & 0xFF)
        self._cmd = (reg + 1) & 0x7F
        return 0

    def _read(self, reg: int) -> int:
        if self.bank == 0 and reg == self.WHO_AM_I:
            return 0x47
        if reg == self.BANK_SEL:
            return self.bank & 0x07
        return 0

    def _write(self, reg: int, value: int) -> None:
        self.writes.append((self.bank, reg, value))
        if reg == self.BANK_SEL:
            self.bank = value & 0x07


class Bmp390:
    """BMP390 on I2C. Chip ID at register 0x00 is 0x60. Address 0x77 does not answer."""

    ADDRESS = 0x76
    CHIP_ID = 0x60

    def __init__(self) -> None:
        self.probes: list[int] = []
        self._reg = 0
        self._selected: int | None = None

    def start(self, address: int, read: bool) -> bool:
        del read
        self.probes.append(address)
        if address != self.ADDRESS:
            self._selected = None
            return False
        self._selected = address
        return True

    def write(self, value: int) -> None:
        if self._selected == self.ADDRESS:
            self._reg = value & 0xFF

    def read(self) -> int:
        if self._selected != self.ADDRESS:
            return 0
        if self._reg == 0x00:
            return self.CHIP_ID
        return 0


class W25q128:
    """W25Q128JV single-bit SPI. RDID 0x9F returns EF 40 18. Quad reads are a fault."""

    RDID = 0x9F
    QUAD = {0x6B, 0xEB, 0x32, 0xE7}

    def __init__(self) -> None:
        self.quad_faults: list[int] = []
        self._cmd: int | None = None
        self._id = iter(())

    def select(self) -> None:
        self._cmd = None
        self._id = iter(())

    def transfer(self, byte: int) -> int:
        byte &= 0xFF
        if self._cmd is None:
            self._cmd = byte
            if byte in self.QUAD:
                self.quad_faults.append(byte)
            if byte == self.RDID:
                self._id = iter((0xEF, 0x40, 0x18))
            return 0
        return next(self._id, 0)
