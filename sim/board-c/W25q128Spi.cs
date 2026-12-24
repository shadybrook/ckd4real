// Loaded by Renode with `include`. Answers the W25Q128JV JEDEC ID (EF 40 18) and reports the status
// register idle; other reads return erased flash (0xFF). Renode's STM32 SPI finishes a transmission
// after every byte, so responses are queued and returned on the following bytes the firmware clocks.
using System.Collections.Generic;
using Antmicro.Renode.Core;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals;

namespace Antmicro.Renode.Peripherals.SPI
{
    public class W25q128Spi : ISPIPeripheral
    {
        public void Reset() { queue.Clear(); }

        public byte Transmit(byte data)
        {
            if (seen < 64) { seen++; this.Log(LogLevel.Info, "FLASH_RX 0x{0:X2}", data); }
            if (queue.Count > 0)
            {
                var r = queue.Dequeue();
                if (r == 0x18 && queue.Count == 0 && last == 0x9F) { this.Log(LogLevel.Info, "FLASH_JEDEC EF4018"); }
                return r;
            }
            last = data;
            if (data == 0x9F) { queue.Enqueue(0xEF); queue.Enqueue(0x40); queue.Enqueue(0x18); }
            else if (data == 0x05) { queue.Enqueue(0x00); }
            return 0xFF;
        }

        public void FinishTransmission() { }

        private readonly Queue<byte> queue = new Queue<byte>();
        private byte last;
        private int seen;
    }
}
