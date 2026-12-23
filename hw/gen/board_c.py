"""Board C (4", 2-6S, STM32F722) netlist: the single source for schematic, PCB and BOM.

Every part carries its JLC/LCSC number and stock as checked on jlcpcb.com on 11 Dec 2026
(VERIFIED for existence and stock that day; stock moves, so the BOM gate re-reads the date).
Pin maps follow fw/QUADFC_F722/config.h. Changing a pin here without changing config.h
breaks the parity check in hw/gen/build.py.

Placement hints (x, y in mm from the board's top-left corner, rotation in degrees) are targets;
hw/gen/pcb_build.py legalises them so courtyards never overlap.
"""

BOARD = {
    "name": "QFC-C",
    "size": (36.0, 36.0),
    "corner_r": 2.0,
    "holes": [(2.75, 2.75), (33.25, 2.75), (2.75, 33.25), (33.25, 33.25)],   # 30.5 mm square
    "hole_drill": 3.2,
    "hole_keepout_r": 3.3,
}

# Net classes. Power nets carry current (0.5 mm, outer layers). VDD (3.3 V, <300 mA) is routed at
# 0.3 mm on the outer layers so it is connected by copper, and also poured on In2 after routing.
POWER_NETS = ["VBAT", "V5", "LDO_IN", "VBUS", "BUCK_SW"]
RAIL_NETS = ["VDD"]
PLANE_NETS = {"In1.Cu": "GND"}            # solid reference plane, present while routing
POURS_AFTER = {"In2.Cu": "VDD", "F.Cu": "GND", "B.Cu": "GND"}

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"

# value -> (MPN, manufacturer, LCSC, JLC class, stock seen 11 Dec 2026)
STOCK = {
    "100nF":      ("CL05B104KO5NNNC", "Samsung", "C1525", "Basic", 36792134),
    "100nF 50V":  ("CC0603KRX7R9BB104", "Yageo", "C14663", "Basic", 36864120),
    "1uF":        ("CL05A105KA5NQNC", "Samsung", "C52923", "Basic", 12893502),
    "2.2uF":      ("CL05A225MQ5NSNC", "Samsung", "C12530", "Basic", 3081040),
    "4.7uF":      ("CL10A475KO8NNNC", "Samsung", "C19666", "Basic", 3955870),
    "10uF 50V":   ("CL31A106KBHNNNE", "Samsung", "C13585", "Basic", 3996947),
    "22uF 25V":   ("CL31A226KAHNNNE", "Samsung", "C12891", "Basic", 2821271),
    "15pF":       ("0402CG150J500NT", "FH", "C1548", "Basic", 1148721),
    "470R":       ("0402WGF4700TCE", "UNI-ROYAL", "C25117", "Basic", 2269977),
    "10R":        ("0402WGF100JTCE", "UNI-ROYAL", "C25077", "Basic", 2370067),
    "1k":         ("0402WGF1001TCE", "UNI-ROYAL", "C11702", "Basic", 24204430),
    "2.2k":       ("0402WGF2201TCE", "UNI-ROYAL", "C25879", "Basic", 3091192),
    "5.1k":       ("0402WGF5101TCE", "UNI-ROYAL", "C25905", "Basic", 5634794),
    "10k":        ("0402WGF1002TCE", "UNI-ROYAL", "C25744", "Basic", 31966672),
    "22k":        ("0402WGF2202TCE", "UNI-ROYAL", "C25768", "Basic", 2041912),
    "24.9k":      ("0402WGF2492TCE", "UNI-ROYAL", "C25874", "Extended", 393388),
    "100k":       ("0402WGF1003TCE", "UNI-ROYAL", "C25741", "Basic", 14505751),
}

PARTS = []


def part(ref, sym, value, fp, nets, lcsc, mpn, mfr, jlc, stock, place=None, alt="", critical=False,
         bom=True, note=""):
    PARTS.append(dict(ref=ref, sym=sym, value=value, fp=fp, nets=nets, lcsc=lcsc, mpn=mpn, mfr=mfr,
                      jlc=jlc, stock=stock, place=place, alt=alt, critical=critical, bom=bom, note=note))


def passive(ref, kind, value, a, b, place=None, fp=None):
    mpn, mfr, lcsc, jlc, stock = STOCK[value]
    if fp is None:
        fp = {"R": R0402, "C": C0402}[kind]
        if value in ("4.7uF", "100nF 50V"):
            fp = C0603
        if value in ("10uF 50V", "22uF 25V"):
            fp = C1206
    part(ref, "Device:" + kind, value, fp, {"1": a, "2": b}, lcsc, mpn, mfr, jlc, stock, place)


def pad(ref, net, x, y, size="1.5x1.5"):
    part(ref, "Connector:TestPoint", net, "QFC:Pad_%smm" % size, {"1": net},
         "", "", "", "", 0, (x, y, 0), bom=False)


# ---------------------------------------------------------------- MCU (shared core)
MCU_PINS = {
    "VBAT": "VDD", "PH0": "HSE_IN", "PH1": "HSE_OUT", "NRST": "NRST",
    "PC0": "VBAT_ADC", "PC1": "CURR_ADC", "VSSA": "GND", "VDDA": "VDD",
    "PA0": "UART4_TX", "PA1": "ESC_TLM", "PA2": "RX_TX", "PA3": "RX_RX",
    "VSS": "GND", "VDD": "VDD",
    "PA4": "IMU_INT", "PA5": "IMU_SCK", "PA6": "IMU_MISO", "PA7": "IMU_MOSI",
    "PB0": "M1_CPU", "PB1": "M2_CPU", "PB2": "IMU_CS", "PB10": "GPS_TX", "PB11": "GPS_RX",
    "VCAP_1": "VCAP", "PB12": "FLASH_CS", "PB13": "FLASH_SCK", "PB14": "FLASH_MISO", "PB15": "FLASH_MOSI",
    "PC6": "UART6_TX", "PC7": "UART6_RX", "PC8": "BEEP", "PC9": "USB_DET",
    "PA9": "VTX_TX", "PA10": "VTX_RX", "PA11": "USB_DM", "PA12": "USB_DP",
    "PA13": "SWDIO", "PA14": "SWCLK", "PD2": "LED", "PB4": "M3_CPU", "PB5": "M4_CPU",
    "BOOT0": "BOOT0", "PB8": "I2C_SCL", "PB9": "I2C_SDA",
}
part("U1", "MCU_ST_STM32F7:STM32F722RETx", "STM32F722RET6", "Package_QFP:LQFP-64_10x10mm_P0.5mm",
     {"by_name": MCU_PINS}, "C118207", "STM32F722RET6", "STMicroelectronics", "Extended", 79,
     place=(16.8, 16.6, 0), critical=True,
     alt="consign same MPN: element14 APAC 376, Verical 384 (authorized, findchips 2026-12-11); Mouser 0; DigiKey not checked (bot wall)",
     note="JLC stock 79: enough for a 5-10 board run only")
for i, ref in enumerate(["C1", "C2", "C3", "C4"]):
    passive(ref, "C", "100nF", "VDD", "GND")
passive("C5", "C", "100nF", "VDD", "GND")           # VDDA
passive("C6", "C", "1uF", "VDD", "GND")             # VDDA bulk
passive("C7", "C", "2.2uF", "VCAP", "GND")
passive("C8", "C", "4.7uF", "VDD", "GND")
passive("C9", "C", "100nF", "NRST", "GND")
passive("R1", "R", "10k", "BOOT0", "GND")
part("Y1", "Device:Crystal_GND24", "8MHz 12pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
     {"1": "HSE_IN", "2": "GND", "3": "HSE_OUT", "4": "GND"}, "C57131", "1C208000BC0R", "KDS",
     "Extended", 13516, alt="C403948 Yajingxin TAXM8M4RFDCET2T (12 pF, 18298)")
passive("C10", "C", "15pF", "HSE_IN", "GND")        # 2 x (12 pF - ~4.5 pF stray) = 15 pF
passive("C11", "C", "15pF", "HSE_OUT", "GND")

# ---------------------------------------------------------------- IMU, flash
part("U2", "QFC:ICM-42688-P", "ICM-42688-P", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
     {"1": "IMU_MISO", "4": "IMU_INT", "5": "VDD", "6": "GND", "7": "GND", "8": "VDD", "9": "GND",
      "12": "IMU_CS", "13": "IMU_SCK", "14": "IMU_MOSI"},
     "C1850418", "ICM-42688-P", "TDK InvenSense", "Extended", 1631, place=(17.0, 27.4, 0), critical=True,
     alt="ICM-42605 TDK C2655099 (JLC 4725): same LGA-14 pads, same Betaflight driver, auto-detected; 14 Betaflight targets fit either")
passive("C12", "C", "100nF", "VDD", "GND")
passive("C13", "C", "1uF", "VDD", "GND")
passive("R2", "R", "10k", "IMU_CS", "VDD")
part("U3", "Memory_Flash:W25Q128JVS", "W25Q128JVSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
     {"1": "FLASH_CS", "2": "FLASH_MISO", "3": "VDD", "4": "GND", "5": "FLASH_MOSI", "6": "FLASH_SCK",
      "7": "VDD", "8": "VDD"}, "C97521", "W25Q128JVSIQ", "Winbond", "Basic", 0,
     place=(5.6, 26.0, 0), alt="C113767 W25Q128JVSIQ (Extended, 48)",
     note="JLC Basic part; stock count not shown on the search page")
passive("C14", "C", "100nF", "VDD", "GND")
passive("R3", "R", "10k", "FLASH_CS", "VDD")

# ---------------------------------------------------------------- power: VBAT -> 5 V buck -> 3.3 V LDO
part("D1", "Device:D_Zener", "SMBJ28A", "Diode_SMD:D_SMB", {"1": "VBAT", "2": "GND"},
     "C178227", "SMBJ28A", "Littelfuse", "Extended", 30146, place=(30.0, 12.0, 90),
     alt="C113997 MDD SMBJ28A (74596)", note="Model: BV 31.1 V min, 45.4 V at 13.3 A")
passive("C15", "C", "10uF 50V", "VBAT", "GND")
passive("C16", "C", "10uF 50V", "VBAT", "GND")
passive("C17", "C", "100nF 50V", "VBAT", "GND")
part("U4", "Regulator_Switching:LMR33630BDDA", "LMR33630BDDAR", "Package_SO:TI_SO-PowerPAD-8_ThermalVias",
     {"1": "GND", "2": "VBAT", "3": "VBAT", "4": None, "5": "BUCK_FB", "6": "BUCK_VCC", "7": "BUCK_BOOT",
      "8": "BUCK_SW", "9": "GND"},
     "C544370", "LMR33630BDDAR", "Texas Instruments", "Extended", 6590, place=(28.75, 19.0, 180),
     critical=True, alt="consign LMR33630BDDA (same die, tube): Mouser 2552 (findchips 2026-12-11)",
     note="3.8-36 V in, 3 A, 1.4 MHz; EN tied to VIN")
passive("C18", "C", "100nF", "BUCK_BOOT", "BUCK_SW")
passive("C19", "C", "1uF", "BUCK_VCC", "GND")
passive("R4", "R", "100k", "V5", "BUCK_FB")        # Vout = 1.0 V x (1 + 100k / 24.9k) = 5.016 V
passive("R5", "R", "24.9k", "BUCK_FB", "GND")
part("L1", "Device:L", "3.3uH", "Inductor_SMD:L_Sunlord_MWSA0402S", {"1": "BUCK_SW", "2": "V5"},
     "C408336", "MWSA0402S-3R3MT", "Sunlord", "Extended", 8276, place=(26.4, 24.85, 270),
     alt="C39676071 FTC404020S3R3MGCA (Isat 6.3 A, different footprint)",
     note="Isat 3.5 A against a 2 A design load (peak ~2.5 A at 6S)")
passive("C20", "C", "22uF 25V", "V5", "GND")
passive("C21", "C", "22uF 25V", "V5", "GND")
# C27-C29: TI LMR33630 datasheet Eq. 6 (SNVSAN3F 9.2.2.5) for a 0->2 A step at the worst case (VFB 0.985 V,
# fSW 1.2 MHz, 6S) needs 47.8 uF effective. Samsung's DC-bias curve gives 13.5 uF per 22 uF part at 5.17 V,
# 10.9 uF after tolerance and temperature, so five are fitted (54.7 uF; model/bec_6s.py gates it).
passive("C27", "C", "22uF 25V", "V5", "GND")
passive("C28", "C", "22uF 25V", "V5", "GND")
passive("C29", "C", "22uF 25V", "V5", "GND")         # fifth: Samsung's DC-bias curve (-38 % at 5 V), see model
part("D2", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {"1": "LDO_IN", "2": "V5"},
     "C8598", "B5819W SL", "CJ", "Basic", 1723103, alt="C64885 MDD B5819W")
part("D3", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {"1": "LDO_IN", "2": "VBUS"},
     "C8598", "B5819W SL", "CJ", "Basic", 1723103, alt="C64885 MDD B5819W",
     note="USB powers the 3.3 V core only; it never back-feeds V5, VBAT or the ESC")
part("U5", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3TRG1", "Package_TO_SOT_SMD:SOT-23-5",
     {"1": "LDO_IN", "2": "GND", "3": "LDO_IN", "4": None, "5": "VDD"},
     "C51118", "AP2112K-3.3TRG1", "Diodes Inc", "Extended", 13079, place=(26.0, 7.5, 0), critical=True,
     alt="C23380830 TECH PUBLIC AP2112K-3.3TRG1 (97263)")
passive("C22", "C", "1uF", "LDO_IN", "GND")
passive("C23", "C", "4.7uF", "VDD", "GND")

# ---------------------------------------------------------------- USB
part("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
     {"A1": "GND", "A4": "VBUS", "A5": "CC1", "A6": "USB_DP", "A7": "USB_DM", "A8": None, "A9": "VBUS",
      "B1": "GND", "B4": "VBUS", "B5": "CC2", "B6": "USB_DP", "B7": "USB_DM", "B8": None, "B9": "VBUS",
      "SH": "GND", "A12": "GND", "B12": "GND"},
     "C165948", "TYPE-C-31-M-12", "HRO", "Extended", 200736, place=(0.0, 17.0, 270),
     alt="C5337088 TYPE-C-31-M-12A")
part("U6", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
     {"1": "USB_DP", "2": "GND", "3": "USB_DM", "4": "USB_DM", "5": "VBUS", "6": "USB_DP"},
     "C2687116", "USBLC6-2SC6", "UMW", "Extended", 142874,
     alt="C2827654 TECH PUBLIC USBLC6-2SC6 (170639)")
passive("R6", "R", "5.1k", "CC1", "GND")
passive("R7", "R", "5.1k", "CC2", "GND")
passive("R8", "R", "10k", "VBUS", "USB_DET")       # 5.0 V -> 3.44 V, safe even if PC9 were not 5 V tolerant
passive("R9", "R", "22k", "USB_DET", "GND")

# ---------------------------------------------------------------- motors, sense, status
for i in range(1, 5):
    passive("R%d" % (9 + i), "R", "470R", "M%d_CPU" % i, "M%d" % i)   # locked 470 ohm (lead <= 150 pF)
passive("R14", "R", "10k", "VBAT", "VBAT_ADC")      # 1/11 divider, Betaflight vbat_scale 110
passive("R15", "R", "1k", "VBAT_ADC", "GND")
passive("C24", "C", "100nF", "VBAT_ADC", "GND")
part("D4", "Diode:BAT54S", "BAT54S", "Package_TO_SOT_SMD:SOT-23", {"1": "GND", "2": "VDD", "3": "VBAT_ADC"},
     "C8592", "BAT54S", "CJ", "Extended", 241085, alt="C12765 LRC LBAT54SLT1G")
passive("R16", "R", "1k", "CURR", "CURR_ADC")
passive("C25", "C", "100nF", "CURR_ADC", "GND")
part("D5", "Diode:BAT54S", "BAT54S", "Package_TO_SOT_SMD:SOT-23", {"1": "GND", "2": "VDD", "3": "CURR_ADC"},
     "C8592", "BAT54S", "CJ", "Extended", 241085, alt="C12765 LRC LBAT54SLT1G")
part("D6", "Device:LED", "Green", "LED_SMD:LED_0603_1608Metric", {"1": "GND", "2": "LED_A"},
     "C12624", "KT-0603G", "Hubei KENTO", "Extended", 454376, alt="any 0603 green, 3.1 V")
passive("R17", "R", "1k", "LED", "LED_A")
part("Q1", "Transistor_FET:2N7002", "2N7002", "Package_TO_SOT_SMD:SOT-23", {"1": "BEEP", "2": "GND", "3": "BZ_N"},
     "C8545", "2N7002", "CJ", "Basic", 4987469, alt="C12779 LRC L2N7002LT1G")
passive("R18", "R", "100k", "BEEP", "GND")
# Barometer on I2C1 (BST-BMP581-DS004-13 section 6): CSB and SDO high = I2C at 0x47, Betaflight's first probe.
# INT unused (driver only enables it with a baro interrupt pin) -> GND, as Bosch recommends. 10 ohm supply
# resistor per Fig. 28 (inrush limit). Keep it away from the buck and under foam: light and prop wash read as
# pressure noise (BRINGUP step 6).
part("U7", "QFC:BMP581", "BMP581", "QFC:Bosch_LGA-10_2x2mm_P0.5mm_BMP581",
     {"1": "BARO_VDD", "2": "I2C_SCL", "3": "GND", "4": "I2C_SDA", "5": "BARO_VDD", "6": "BARO_VDD",
      "7": "GND", "8": "GND", "9": "GND", "10": "BARO_VDD"},
     "C5362283", "BMP581", "Bosch Sensortec", "Extended", 18609,
     # Own corner, top-left, clear of U1's pin rows and decoupling (g08-g11 and b2: SCL pin 2 walled in
     # next to U1). About 20 mm from the buck; right of the UART solder pads so iron heat stays off it.
     place=(11.8, 2.9, 0),
     alt="same MPN from DigiKey/Mouser for an Indian assembler or home reflow (hot air / hotplate); "
         "or leave it off and wire any BMP280/BMP388/DPS310/SPL06 breakout to P7/P8/P11/P12",
     note="LGA: reflow only (hot air or hotplate), not an iron")
passive("R21", "R", "10R", "VDD", "BARO_VDD")
passive("C26", "C", "100nF", "BARO_VDD", "GND")
passive("R19", "R", "2.2k", "I2C_SCL", "VDD")
passive("R20", "R", "2.2k", "I2C_SDA", "VDD")

# ---------------------------------------------------------------- connectors and pads
# ESC 8-pin JST-SH. Owner must match the ESC harness before first power (BRINGUP step 1).
part("J2", "Connector_Generic_MountingPin:Conn_01x08_MountingPin", "ESC", "Connector_JST:JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal",
     {"1": "GND", "2": "VBAT", "3": "CURR", "4": "ESC_TLM", "5": "M1", "6": "M2", "7": "M3", "8": "M4", "MP": "GND"},
     "C160407", "SM08B-SRSS-TB(LF)(SN)", "JST", "Extended", 85162, place=(18.6, 36.0, 0),
     note="Pin order GND VBAT CUR TLM M1-M4: check the ESC cable")
# HD VTX 6-pin JST-SH, DJI order: VBAT GND TX RX GND SBUS(NC)
part("J3", "Connector_Generic_MountingPin:Conn_01x06_MountingPin", "VTX", "Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal",
     {"1": "VBAT", "2": "GND", "3": "VTX_TX", "4": "VTX_RX", "5": "GND", "6": None, "MP": "GND"},
     "C160405", "SM06B-SRSS-TB(LF)(SN)", "JST", "Extended", 59089, place=(18.0, 0.0, 180),
     note="VBAT straight to the VTX (HD units take battery)")

# 1.6 mm pitch (1.55 on the receiver row, which sits between H3 and J2): a 1.0 mm pad has a 1.49 mm courtyard, and at 1.5 mm pitch the placer pushed ten pads off
# their spots (P6 and P9 1.75 mm inside the edge; review of a2bae3d).
PADS = [
    ("P1", "VBAT", 34.9, 8.0, "2.0x2.0"), ("P2", "GND", 34.9, 10.6, "2.0x2.0"),       # direct battery option
    ("P3", "V5", 7.05, 35.1, "1.0x1.0"), ("P4", "GND", 8.6, 35.1, "1.0x1.0"),          # receiver (bottom edge)
    ("P5", "RX_TX", 10.15, 35.1, "1.0x1.0"), ("P6", "RX_RX", 11.7, 35.1, "1.0x1.0"),
    ("P7", "V5", 35.1, 18.5, "1.0x1.0"), ("P8", "GND", 35.1, 20.1, "1.0x1.0"),        # GNSS + I2C (right edge)
    ("P9", "GPS_TX", 35.1, 21.7, "1.0x1.0"), ("P10", "GPS_RX", 35.1, 23.3, "1.0x1.0"),
    ("P11", "I2C_SCL", 35.1, 24.9, "1.0x1.0"), ("P12", "I2C_SDA", 35.1, 26.5, "1.0x1.0"),
    ("P13", "UART6_TX", 7.5, 0.9, "1.0x1.0"), ("P14", "UART6_RX", 9.1, 0.9, "1.0x1.0"),
    ("P15", "UART4_TX", 10.7, 0.9, "1.0x1.0"),
    ("P16", "V5", 26.5, 0.9, "1.0x1.0"), ("P17", "BZ_N", 28.1, 0.9, "1.0x1.0"),       # buzzer
    ("P18", "SWDIO", 0.9, 7.0, "1.0x1.0"), ("P19", "SWCLK", 0.9, 8.6, "1.0x1.0"),
    ("P20", "NRST", 0.9, 10.2, "1.0x1.0"),
    ("P22", "BOOT0", 25.6, 31.5, "1.0x1.0"), ("P23", "VDD", 27.2, 31.5, "1.0x1.0"),  # short to enter DFU; P23 is also SWD 3V3
]
for ref, net, x, y, size in PADS:
    pad(ref, net, x, y, size)
for i, (x, y) in enumerate(BOARD["holes"], 1):
    part("H%d" % i, "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, "", "", "",
         "", 0, (x, y, 0), bom=False)

# Model-to-board parity (LESSONS L2): values the power model assumed.
MODEL_PARITY = {
    "net_capacitance_min_uF": {
        "VBAT": [20.0, "model/bec_6s.py input bulk: 2 x 10 uF 50 V, about 4.7 uF effective at 25 V"],
        "V5": [110.0, "model/bec_6s.py buck output: 5 x 22 uF rated (54.6 uF effective on Samsung's bias curve, warm)"],
        "VDD": [4.7, "LDO output capacitor (AP2112K needs >= 1 uF)"]},
    "part_on_net": [["SMBJ28A", "VBAT", "model TVS: BV 31.1 V, 45.4 V clamp"],
                    ["LMR33630BDDAR", "VBAT", "model buck: 36 V operating / 38 V absolute"],
                    ["AP2112K-3.3TRG1", "VDD", "model 3.3 V LDO"]],
    "ref_values": {"R10": "470R", "R11": "470R", "R12": "470R", "R13": "470R"},
}

# Local symbols (not in the KiCad library): pins as (number, name, type), left then right.
# Silkscreen (pcb_build.py silk, after routing): pad labels from the FC's side (T2 = FC UART2 TX), a forward
# arrow toward the VTX connector J3 (the top edge, -Y), and the board name. BRINGUP step 6 aligns the gyro to it.
SILK = {
    "title": "QFC-C r1  2-6S",
    "front": "up",
    "labels": {"P1": "BAT+", "P2": "GND", "P3": "5V", "P4": "G", "P5": "T2", "P6": "R2", "P7": "5V", "P8": "G",
               "P9": "T3", "P10": "R3", "P11": "SCL", "P12": "SDA", "P13": "T6", "P14": "R6", "P15": "T4",
               "P16": "5V", "P17": "BZ-", "P18": "DIO", "P19": "CLK", "P20": "RST", "P22": "BT0", "P23": "3V3"},
}

PLACE_FIRST = ["C17", "C18", "C15", "C16", "C19", "C21", "C20", "C27", "C28", "C29", "R4", "R5"]

PWR_FLAG_NETS = ("GND", "VBAT", "V5", "LDO_IN", "VBUS", "BARO_VDD")   # BARO_VDD is fed through R21

LOCAL_SYMBOLS = {
    "ICM-42688-P": ("U", [("14", "AP_SDI", "input"), ("1", "AP_SDO", "tri_state"), ("13", "AP_SCLK", "input"),
                          ("12", "AP_CS", "input"), ("2", "RESV", "no_connect"), ("3", "RESV", "no_connect"),
                          ("10", "RESV", "no_connect"), ("11", "RESV", "no_connect")],
                    [("8", "VDD", "power_in"), ("5", "VDDIO", "power_in"), ("6", "GND", "power_in"),
                     ("7", "RESV_GND", "passive"), ("4", "INT1", "output"), ("9", "INT2", "passive")]),
    "BMP581": ("U", [("2", "SCK", "input"), ("4", "SDI", "bidirectional"), ("5", "SDO", "passive"),
                     ("6", "CSB", "input"), ("7", "INT", "passive")],
               [("10", "VDD", "power_in"), ("1", "VDDIO", "power_in"), ("3", "VSS", "power_in"),
                ("8", "VSS", "power_in"), ("9", "VSS", "power_in")]),
}

# Placement anchors for small parts: (part, pad) whose position the part is pulled toward.
NEAR = {
    "C1": ("U1", "19"), "C2": ("U1", "32"), "C3": ("U1", "48"), "C4": ("U1", "64"), "C5": ("U1", "13"),
    "C6": ("U1", "13"), "C7": ("U1", "30"), "C8": ("U1", "1"), "C9": ("U1", "7"), "R1": ("U1", "60"),
    "Y1": ("U1", "5"), "C10": ("Y1", "1"), "C11": ("Y1", "3"),
    "C12": ("U2", "8"), "C13": ("U2", "5"), "R2": ("U2", "12"), "C14": ("U3", "8"), "R3": ("U3", "1"),
    # buck hot loop (review of a2bae3d): input caps aim between VIN (2) and PGND (1), boot cap between BOOT (7)
    # and SW (8); placed before any other passive (PLACE_FIRST) so they get the closest spots.
    "C17": ("U4", "2", "1"), "C15": ("U4", "2", "1"), "C16": ("U4", "2", "1"), "C18": ("U4", "7", "8"), "C19": ("U4", "6"),
    "R4": ("U4", "5"), "R5": ("U4", "5"), "C20": ("L1", "2"), "C21": ("L1", "2"), "C27": ("L1", "2"), "C28": ("L1", "2"), "C29": ("L1", "2"),
    "D2": ("U5", "1"), "D3": ("U5", "1"), "C22": ("U5", "1"), "C23": ("U5", "5"),
    "U6": ("J1", "A6"), "R6": ("J1", "A5"), "R7": ("J1", "B5"), "R8": ("U1", "40"), "R9": ("U1", "40"),
    "R10": ("U1", "25"), "R11": ("U1", "26"), "R12": ("U1", "56"), "R13": ("U1", "57"),
    "R14": ("U1", "8"), "R15": ("U1", "8"), "C24": ("U1", "8"), "D4": ("U1", "8"),
    "R16": ("U1", "9"), "C25": ("U1", "9"), "D5": ("U1", "9"),
    "D6": ("U1", "54"), "R17": ("U1", "54"), "Q1": ("U1", "39"), "R18": ("U1", "39"),
    "R19": ("U1", "61"), "R20": ("U1", "62"),
    "R21": ("U7", "10"), "C26": ("U7", "10"),
}
