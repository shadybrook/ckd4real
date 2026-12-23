"""Gate: the Betaflight config draft (bc46/fw/BC46_G473/config.h) drives the pins the netlist wires.

For every `#define X_PIN Pyy` the netlist's MCU_PINS[Pyy] must be the net that X means, and every FC
signal net must be named by the config (or listed as a hardware-only pin). PASS / FAIL, exit 1 on FAIL.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gen"))
import bc46  # noqa: E402

EXPECT = {
    "BEEPER_PIN": "BEEPER", "MOTOR1_PIN": "M1_FC", "MOTOR2_PIN": "M2_FC", "MOTOR3_PIN": "M3_FC",
    "MOTOR4_PIN": "M4_FC", "LED_STRIP_PIN": "LED_STRIP_FC", "LED0_PIN": "LED0",
    "UART1_TX_PIN": "UART1_TX", "UART1_RX_PIN": "UART1_RX", "UART2_TX_PIN": "UART2_TX", "UART2_RX_PIN": "UART2_RX",
    "UART3_TX_PIN": "UART3_TX", "UART3_RX_PIN": "UART3_RX", "I2C1_SCL_PIN": "I2C_SCL", "I2C1_SDA_PIN": "I2C_SDA",
    "SPI1_SCK_PIN": "GYRO_SCK", "SPI1_SDI_PIN": "GYRO_MISO", "SPI1_SDO_PIN": "GYRO_MOSI",
    "SPI2_SCK_PIN": "OSD_SCK", "SPI2_SDI_PIN": "OSD_MISO", "SPI2_SDO_PIN": "OSD_MOSI",
    "SPI3_SCK_PIN": "FLASH_SCK", "SPI3_SDI_PIN": "FLASH_MISO", "SPI3_SDO_PIN": "FLASH_MOSI",
    "ADC_VBAT_PIN": "VBAT_ADC", "ADC_CURR_PIN": "CURR_ADC", "FLASH_CS_PIN": "FLASH_CS",
    "MAX7456_SPI_CS_PIN": "OSD_CS", "GYRO_1_EXTI_PIN": "GYRO_INT", "GYRO_1_CS_PIN": "GYRO_CS",
    "RTC6705_CS_PIN": "VTX_LE", "RTC6705_SPI_SDO_PIN": "VTX_DATA", "RTC6705_SPICLK_PIN": "VTX_CLK",
    "RTC6705_POWER_PIN": "VTX_PWR_N",
}
HARDWARE_ONLY = {"3V3", "GND", "HSE_IN", "HSE_OUT", "NRST", "USB_DM", "USB_DP", "SWDIO", "SWCLK", "BOOT0"}


def main():
    cfg = (HERE.parent / "fw/BC46_G473/config.h").read_text()
    defs = dict(re.findall(r"^#define\s+(\w+_PIN)\s+(P[A-G]\d+)\b", cfg, re.M))
    errors = []
    for name, pin in defs.items():
        if name not in EXPECT:
            errors.append("%s %s: not in the gate's table" % (name, pin))
        elif bc46.MCU_PINS.get(pin) != EXPECT[name]:
            errors.append("%s = %s, but the netlist puts %s there" % (name, pin, bc46.MCU_PINS.get(pin)))
    for name in EXPECT:
        if name not in defs:
            errors.append("%s missing from config.h" % name)
    named = {bc46.MCU_PINS.get(p) for p in defs.values()}
    for pin, net in bc46.MCU_PINS.items():
        if net not in named and net not in HARDWARE_ONLY:
            errors.append("netlist pin %s (%s) is not driven by the config" % (pin, net))
    print("check_bf_config: %d defines, %s" % (len(defs), "PASS" if not errors else "FAIL"))
    for e in errors:
        print("  ", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
