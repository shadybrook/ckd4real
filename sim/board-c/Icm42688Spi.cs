// Loaded by Renode with `include`. Answers the ICM-42688-P WHO_AM_I read.
using Antmicro.Renode.Core;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals;

namespace Antmicro.Renode.Peripherals.SPI
{
    public class Icm42688Spi : ISPIPeripheral
    {
        public Icm42688Spi()
        {
        }

        public void Reset()
        {
            pending = 0;
        }

        public byte Transmit(byte data)
        {
            // The SPI model ends each byte with FinishTransmission, so the
            // register value is returned on the next byte the firmware clocks.
            var response = pending;
            pending = 0;
            if ((data & 0x80) != 0 && (data & 0x7F) == 0x75)
            {
                pending = 0x47;
            }
            if (response == 0x47)
            {
                this.Log(LogLevel.Info, "GYRO_WHOAMI 0x47");
            }
            return response;
        }

        public void FinishTransmission()
        {
        }

        private byte pending;
    }
}
