// Identification-only BMP581 on I2C (BST-BMP581-DS004-13: CHIP_ID register 0x01 reads 0x51).
// Register pointer auto-increments; writes are stored so configuration read-backs see them. Pressure and
// temperature read as zero: this proves the bus, address and driver path, not barometry.
using System.Collections.Generic;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.I2C;
namespace Antmicro.Renode.Peripherals.Sensors
{
    public class Bmp581I2c : II2CPeripheral
    {
        public Bmp581I2c(byte chipId = 0x51) { id = chipId; Reset(); }
        public void Reset() { pointer = 0; regs.Clear(); }
        public void Write(byte[] data)
        {
            if(data.Length == 0) return;
            pointer = data[0];
            for(var i = 1; i < data.Length; i++) regs[(byte)(pointer + i - 1)] = data[i];
            this.Log(LogLevel.Info, "BARO_WR reg=0x{0:X2} len={1}", pointer, data.Length - 1);
        }
        public byte[] Read(int count = 1)
        {
            var output = new byte[count];
            for(var i = 0; i < count; i++)
            {
                byte r = (byte)(pointer + i);
                output[i] = r == 0x01 ? id : (regs.TryGetValue(r, out var v) ? v : (byte)0);
            }
            if(pointer == 0x01) this.Log(LogLevel.Info, "BARO_CHIPID 0x{0:X2}", output[0]);
            pointer = (byte)(pointer + count);
            return output;
        }
        public void FinishTransmission() { }
        private byte pointer;
        private readonly byte id;
        private readonly Dictionary<byte, byte> regs = new Dictionary<byte, byte>();
    }
}
