class PythonPeripheral:
    """Memory-mapped stand-in. STM32 SPI will not call this unless the controller exposes that bus."""

    def __init__(self, address, size, **kwargs):
        self.address = address
        self.size = size

    def ReadByte(self, offset):
        return 0

    def WriteByte(self, offset, value):
        pass
