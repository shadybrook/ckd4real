"""BC46 netlist: 2-4S 5-in-1 AIO (STM32G473 FC + 4 x AM32 ESC + ELRS 2.4 GHz + analog VTX + OSD).

The single source for the schematic, PCB and BOM, in Board C's netlist format (part(), passive(), pad()).
Every circuit value comes from study/PARTS_STAGE2.md, which names its datasheet or reference design.
Every part carries its LCSC number and the JLC stock read on 11 Dec 2026.

Net names: 3V3 = flight controller rail; 3V3_ESC, 3V3_VTX, 3V3_RF = the other LDO rails; VBAT_IN = battery
pad side of the shunt, VBAT = after it. ESC n nets are En_*; phases A, B, C follow AM32 SEQURE_4IN1_F421.
"""
import json
import os

BOARD = {
    "name": "BC46",
    "title": "BC46: 2-4S AIO (G473 FC, 4x AM32 ESC, ELRS 2.4 GHz, analog VTX, OSD) (generated)",
    "rev": "S4",
    "size": (46.0, 46.0),            # owner, 14 Dec 2026: 46 x 46 mm is the goal (BC46; 45 x 45 was BC45, study/STAGE5.md)
    "corner_r": 2.0,
    "holes": [(7.75, 7.75), (38.25, 7.75), (7.75, 38.25), (38.25, 38.25)],   # 30.5 mm square, M3, centred (as Board C)
    "hole_drill": 3.2,
    "hole_keepout_r": 3.3,
}

POWER_NETS = ["VBAT_IN", "VBAT", "V5", "LDO_IN", "VBUS", "BUCK_SW"] + \
    ["E%d_PH_%s" % (n, p) for n in range(1, 5) for p in "ABC"]
RAIL_NETS = ["3V3", "3V3_ESC", "3V3_VTX", "3V3_RF"]
# 6 layers, 2 oz on every layer (owner, 12 Dec 2026, study/STAGE5.md): In1 GND and In4 VBAT are solid planes
# (the ~40 A battery path), In2 and In3 carry signals.
COPPER_LAYERS = 6
# 1 oz outer / 2 oz inner (owner, 12 Dec 2026, study/STAGE5.md section 9): JLC multilayer minimums are 0.09 / 0.09 mm
# at 1 oz and 0.15 / 0.15 mm at 2 oz, so signals run 0.10 / 0.10 mm outside and 0.15 / 0.15 mm inside.
OUTER_RULES = {"track": 0.10, "clearance": 0.10,
               "class_clearance": 0.15,   # Power class keeps 0.15 mm outside too, as KiCad's net class asks
               "rail_as_signal": True}    # rails 0.06-0.10 A: signal width and clearance (section 14)
# Rails as copper islands on In3 (study/STAGE5.md section 11): each rail's pads, grouped where they lie within
# 6 mm of each other, get one rectangular pour 1.0 mm beyond the group; smaller islands win overlaps. Pads reach
# them through fan-out vias; the router only links islands. Other nets' vias may pass through (KiCad clears a
# hole), their tracks may not.
# Signal / rail via (dia, drill) mm. Default 0.35 / 0.20 (owner, 14 Dec 2026); BC46_SIGNAL_VIA="0.45,0.25" builds the old one
# (owner OK 14 Dec 2026, study/REFERENCE_LAYOUTS.md: JLC's preferred minimum for a 0.20 mm hole; hole-to-copper 0.25 kept).
SIGNAL_VIA = tuple(float(v) for v in os.environ.get("BC46_SIGNAL_VIA", "0.35,0.20").split(","))
QFN_ESCAPE = ["AT32F421K8U7"]
# Pads to pre-escape with a stub and via (Generation 2): gen/escape_pads.json, a list of "REF.PAD" (written from
# tools/escape_audit.py output). Absent file = none.
_EP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "escape_pads.json")
ESCAPE_PADS = json.load(open(_EP)) if os.path.exists(_EP) else None   # part values whose signal pins get a drawn dog-bone escape (STAGE5 section 17)
RAIL_POURS = None    # dropped 13 Dec 2026 (section 14): the islands closed In3 to other nets and did not help
# RAIL_POURS = {"layer": "In3.Cu", "nets": ["3V3", "3V3_ESC", "3V3_VTX", "3V3_RF", "V5"], "link": 6.0, "grow": 1.0}
PLANE_NETS = {"In1.Cu": "GND", "In4.Cu": "VBAT"}
POURS_AFTER = {"F.Cu": "GND", "B.Cu": "GND"}

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
L0402 = "Inductor_SMD:L_0402_1005Metric"

# value -> (MPN, manufacturer, LCSC, JLC class, stock seen 11 Dec 2026, footprint)
STOCK = {
    # capacitors
    "0.5pF":     ("GRM1555C1HR50BA01D", "Murata", "C77179", "Extended", 6037, C0402),
    "0.8pF":     ("GRM1555C1HR80BA01D", "Murata", "C76988", "Extended", 11231, C0402),
    "1.2pF":     ("GRM1555C1H1R2CA01D", "Murata", "C76955", "Extended", 38188, C0402),
    "3.3pF":     ("GRM1555C1H3R3CA01D", "Murata", "C76968", "Extended", 8455, C0402),
    "10pF":      ("GRM1555C1H100JA01D", "Murata", "C76946", "Extended", 323771, C0402),
    "15pF":      ("0402CG150J500NT", "FH", "C1548", "Basic", 1146652, C0402),
    "33pF":      ("0402CG330J500NT", "FH", "C1562", "Basic", 1629517, C0402),
    "100pF":     ("0402CG101J500NT", "FH", "C1546", "Basic", 3758404, C0402),
    "1nF":       ("CL05B102KB5NNNC", "Samsung", "C14442", "Extended", 1081592, C0402),
    "10nF":      ("CL05B103KB5NNNC", "Samsung", "C15195", "Basic", 5307290, C0402),
    "100nF":     ("CL05B104KO5NNNC", "Samsung", "C1525", "Basic", 36316284, C0402),
    "100nF 50V": ("CL05B104KB54PNC", "Samsung", "C307331", "Basic", 21864423, C0402),   # was 0603 (stage 4)
    "470nF":     ("CL05A474KP5NNNC", "Samsung", "C47339", "Extended", 491696, C0402),
    "1uF":       ("CL05A105KA5NQNC", "Samsung", "C52923", "Basic", 12531022, C0402),     # 25 V
    "4.7uF":     ("CL05A475MP5NRNC", "Samsung", "C23733", "Basic", 3612763, C0402),     # 10 V
    "10uF":      ("CL10A106KP8NNNC", "Samsung", "C19702", "Basic", 11530305, C0603),    # 10 V
    "10uF 25V":  ("CL21A106KAYNNNE", "Samsung", "C15850", "Basic", 9029954, C0805),
    "10uF 50V":  ("CL31A106KBHNNNE", "Samsung", "C13585", "Basic", 3943028, C1206),
    "22uF 25V":  ("CL31A226KAHNNNE", "Samsung", "C12891", "Basic", 2769069, C1206),
    # resistors (0402 1 %, UNI-ROYAL unless noted)
    "0R":        ("0402WGF0000TCE", "UNI-ROYAL", "C17168", "Basic", 14985621, R0402),
    "10R":       ("0402WGF100JTCE", "UNI-ROYAL", "C25077", "Basic", 2386506, R0402),
    "47R 0805":  ("0805W8F470JT5E", "UNI-ROYAL", "C17714", "Basic", 728677, R0805),
    "15R":       ("0402WGF150JTCE", "UNI-ROYAL", "C25083", "Extended", 109883, R0402),
    "51R":       ("0402WGF510JTCE", "UNI-ROYAL", "C25125", "Extended", 1298187, R0402),
    "56R":       ("0402WGF560JTCE", "UNI-ROYAL", "C25127", "Extended", 184943, R0402),
    "75R":       ("0402WGF750JTCE", "UNI-ROYAL", "C25133", "Extended", 756304, R0402),
    "220R":      ("0402WGF2200TCE", "UNI-ROYAL", "C25091", "Basic", 1606166, R0402),
    "300R":      ("0402WGF3000TCE", "UNI-ROYAL", "C25102", "Extended", 595601, R0402),
    "1k":        ("0402WGF1001TCE", "UNI-ROYAL", "C11702", "Basic", 24005021, R0402),
    "1.2k":      ("0402WGF1201TCE", "UNI-ROYAL", "C25862", "Extended", 593417, R0402),
    "2.0k":      ("0402WGF2001TCE", "UNI-ROYAL", "C4109", "Basic", 8736482, R0402),
    "2.2k":      ("0402WGF2201TCE", "UNI-ROYAL", "C25879", "Basic", 3062159, R0402),
    "3.3k":      ("0402WGF3301TCE", "UNI-ROYAL", "C25890", "Basic", 1481105, R0402),
    "5.1k":      ("0402WGF5101TCE", "UNI-ROYAL", "C25905", "Basic", 10090812, R0402),
    "10k":       ("0402WGF1002TCE", "UNI-ROYAL", "C25744", "Basic", 34789826, R0402),
    "24.9k":     ("0402WGF2492TCE", "UNI-ROYAL", "C25874", "Extended", 391969, R0402),
    "47k":       ("0402WGF4702TCE", "UNI-ROYAL", "C25792", "Basic", 4352722, R0402),
    "100k":      ("0402WGF1003TCE", "UNI-ROYAL", "C25741", "Basic", 14453826, R0402),
    "510k":      ("0402WGF5103TCE", "UNI-ROYAL", "C11616", "Extended", 821117, R0402),
    "560k":      ("0402WGF5603TCE", "UNI-ROYAL", "C132339", "Extended", 669807, R0402),
    # RF inductors (0402)
    "1.2nH":     ("LQG15HS1N2S02D", "Murata", "C77105", "Extended", 24679, L0402),
    "2.0nH":     ("LQG15HS2N0S02D", "Murata", "C18216", "Extended", 83388, L0402),
    "2.5nH":     ("LQW15AN2N5B00D", "Murata", "C237342", "Extended", 20894, L0402),
    "3.0nH":     ("LQW15AN3N0B00D", "Murata", "C269824", "Extended", 27122, L0402),
    "6.8nH":     ("LQG15HS6N8J02D", "Murata", "C77110", "Extended", 281782, L0402),
    "24nH":      ("LQW15AN24NJ00D", "Murata", "C341784", "Extended", 8759, L0402),
}

PARTS = []
_count = {}


def nxt(prefix):
    _count[prefix] = _count.get(prefix, 0) + 1
    return "%s%d" % (prefix, _count[prefix])


def part(ref, sym, value, fp, nets, lcsc, mpn, mfr, jlc, stock, place=None, alt="", critical=False,
         bom=True, note=""):
    if any(p["ref"] == ref for p in PARTS):
        raise ValueError("duplicate reference " + ref)
    PARTS.append(dict(ref=ref, sym=sym, value=value, fp=fp, nets=nets, lcsc=lcsc, mpn=mpn, mfr=mfr,
                      jlc=jlc, stock=stock, place=place, alt=alt, critical=critical, bom=bom, note=note))
    return ref


def passive(kind, value, a, b, place=None, dnp=False, note=""):
    """kind R, C or L; the reference is numbered automatically. dnp: footprint only, not in the BOM."""
    mpn, mfr, lcsc, jlc, stock, fp = STOCK[value]
    sym = {"R": "Device:R", "C": "Device:C", "L": "Device:L"}[kind]
    ref = nxt(kind)
    if dnp:
        return part(ref, sym, value + " DNP", fp, {"1": a, "2": b}, "", "", "", "", 0, place, bom=False,
                    note="not fitted: " + note)
    return part(ref, sym, value, fp, {"1": a, "2": b}, lcsc, mpn, mfr, jlc, stock, place, note=note)


def decouple(net, *values):
    for v in values:
        passive("C", v, net, "GND")


def pad(net, size="1.0x1.0", label=""):
    w, h = size.split("x")
    return part(nxt("P"), "Connector:TestPoint", net, "BC46:Pad_%gx%gmm" % (float(w), float(h)), {"1": net},
                "", "", "", "", 0, None, bom=False, note=label)


def ic(prefix, sym, value, fp, nets, lcsc, mpn, mfr, stock, **kw):
    return part(nxt(prefix), sym, value, fp, nets, lcsc, mpn, mfr, kw.pop("jlc", "Extended"), stock, **kw)


SOD323 = "Diode_SMD:D_SOD-323"

# ================================================================ battery input, current sense, TVS
SHUNT = ic("R", "Device:R", "0.25mR", "Resistor_SMD:R_2512_6332Metric", {"1": "VBAT_IN", "2": "VBAT"},
           "C5127850", "HoLRS2512-3W-0.25mR-1%", "Hongyuan (HoLRS)", 5775, critical=True,
           note="High-side battery shunt, 2-terminal 2512: the INA186 sense lines must leave from the inner pad "
                "edges (Kelvin, stage 5 check). 80 A burst = 1.6 W for 3 s, 3 W part")
ic("U", "BC46:INA186A3_DCK", "INA186A3", "Package_TO_SOT_SMD:SOT-363_SC-70-6",
   {"1": "GND", "2": "GND", "3": "3V3", "4": "VBAT_IN", "5": "VBAT", "6": "CURR_OUT"},
   "C2058245", "INA186A3IDCKR", "Texas Instruments", 454,
   note="Gain 100: 25 mV/A on 0.25 mOhm, 132 A full scale; Betaflight ibata_scale 250. REF = GND (one-way)")
decouple("3V3", "100nF")
passive("R", "1k", "CURR_OUT", "CURR_ADC")
passive("C", "100nF", "CURR_ADC", "GND")
ic("D", "Device:D_Zener", "SMBJ18A", "Diode_SMD:D_SMB", {"1": "VBAT", "2": "GND"},
   "C78412", "SMBJ18A/TR13", "Littelfuse", 6264,
   note="Stand-off 18 V (4S full 16.8 V), 29.2 V clamp at 20.6 A; transistors are 30 V")
passive("R", "10k", "VBAT", "VBAT_ADC")               # 1/11, Betaflight vbat_scale 110; 30 V spike -> 2.7 V
passive("R", "1k", "VBAT_ADC", "GND")
passive("C", "100nF", "VBAT_ADC", "GND")

# ================================================================ 5 V buck (Board C's proven LMR33630 stage)
decouple("VBAT", "10uF 50V", "10uF 50V", "100nF 50V")
ic("U", "Regulator_Switching:LMR33630BDDA", "LMR33630BDDAR", "Package_SO:TI_SO-PowerPAD-8_ThermalVias",
   {"1": "GND", "2": "VBAT", "3": "VBAT", "4": None, "5": "BUCK_FB", "6": "BUCK_VCC", "7": "BUCK_BOOT",
    "8": "BUCK_SW", "9": "GND"},
   "C544370", "LMR33630BDDAR", "Texas Instruments", 6585, critical=True,
   note="3.8-36 V in, 3 A, 1.4 MHz; EN tied to VIN (UVLO below 2S empty)")
passive("C", "100nF", "BUCK_BOOT", "BUCK_SW")
passive("C", "1uF", "BUCK_VCC", "GND")
passive("R", "100k", "V5", "BUCK_FB")                 # 1.0 V x (1 + 100k/24.9k) = 5.016 V
passive("R", "24.9k", "BUCK_FB", "GND")
ic("L", "Device:L", "3.3uH", "Inductor_SMD:L_Sunlord_MWSA0402S", {"1": "BUCK_SW", "2": "V5"},
   "C408336", "MWSA0402S-3R3MT", "Sunlord", 7900, alt="C39676071 FTC404020S3R3MGCA (different footprint)",
   note="Isat 3.5 A; V5 load about 1 A (model/power_budget.py)")
decouple("V5", "22uF 25V", "22uF 25V", "22uF 25V")

# ================================================================ 3.3 V rails
# USB powers LDO_IN (FC core + ELRS) through a diode OR; it never back-feeds V5, VBAT or the ESCs.
ic("D", "Device:D_Schottky", "B5819WS", SOD323, {"1": "LDO_IN", "2": "V5"},
   "C22624", "B5819WS", "CJ", 427148, note="SOD-323 (was SOD-123 B5819W; stage 4 shrink)")
ic("D", "Device:D_Schottky", "B5819WS", SOD323, {"1": "LDO_IN", "2": "VBUS"},
   "C22624", "B5819WS", "CJ", 427148, note="SOD-323 (stage 4 shrink)")
decouple("LDO_IN", "1uF")


def ldo33(vin, en, vout, note=""):
    # TLV75533PDRVR in WSON-6 2 x 2 mm (stage 4 shrink; was AP2112K SOT-23-5). TI TLV755P DS (ZHCSI89A):
    # DRV pins 1 OUT, 2 NC, 3 GND, 4 EN, 5 NC, 6 IN, pad GND; RthJA 100.2 C/W; VIN 5.5 V max (6.0 abs).
    ic("U", "Regulator_Linear:TLV75533PDRV", "TLV75533PDRVR", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
       {"1": vout, "2": None, "3": "GND", "4": en, "5": None, "6": vin, "7": "GND"}, "C2861750", "TLV75533PDRVR",
       "Texas Instruments", 11147, critical=True, note=note)


ldo33("LDO_IN", "LDO_IN", "3V3", "Flight controller, gyro, OSD, flash, baro")
decouple("3V3", "4.7uF")
ldo33("V5", "V5", "3V3_ESC", "Four AT32F421 ESC processors")
decouple("V5", "1uF")
decouple("3V3_ESC", "4.7uF", "4.7uF")
ldo33("V5", "VTX_EN", "3V3_VTX", "RTC6705 VTX; off in pit mode")
decouple("3V3_VTX", "4.7uF", "10uF")
ic("U", "Regulator_Linear:TLV75533PDRV", "TLV75533PDRVR", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
   {"1": "3V3_RF", "2": None, "3": "GND", "4": "LDO_IN", "5": None, "6": "LDO_IN", "7": "GND"},
   "C2861750", "TLV75533PDRVR", "Texas Instruments", 11147, note="ELRS ESP32-C3 + SX1281; works on USB")
decouple("3V3_RF", "10uF", "10uF")
# TPS7A20 DS (ZHCSKY8G) DQN: 1 OUT, 2 GND, 3 EN, 4 IN, 5 thermal pad (GND or floating); RthJA 166.1 C/W.
ic("U", "Regulator_Linear:TPS7A20xxxDQN", "TPS7A20285", "BC46:Texas_X2SON-4_1x1mm_P0.65mm_EP0.48mm",
   {"1": "VREF_PA", "2": "GND", "3": "VTX_EN", "4": "3V3_VTX", "5": None},
   "C3748388", "TPS7A20285PDQNR", "Texas Instruments", 708, critical=True,
   note="SE5004L VREF 2.80-2.90 V (2.85 V +-1.5 %); VREF draws 10 mA (internal 2 kOhm). Stock 170: order early")
decouple("VREF_PA", "1uF")

# VTX power switch. Betaflight RTC6705_POWER_PIN is active-low (rtc6705Enable = IOLo). PC4 high or floating
# (100k pull-up) turns Q on and holds VTX_EN low: the VTX stays off until Betaflight enables it.
ic("Q", "Transistor_FET:2N7002K", "2N7002KM", "Package_TO_SOT_SMD:SOT-723", {"1": "VTX_PWR_N", "2": "GND", "3": "VTX_EN"},
   "C5174641", "2N7002KM", "JSMSEMI", 7515, note="SOT-723 (stage 4 shrink): 1.7 ohm at 4.5 V, 200 mA")
passive("R", "100k", "VTX_PWR_N", "3V3")
passive("R", "10k", "VTX_EN", "3V3")

# ================================================================ flight controller STM32G473CEU6
MCU_PINS = {
    "VBAT": "3V3", "PC13": "FLASH_CS", "PC14": "GYRO_CS", "PC15": "GYRO_INT", "PF0": "HSE_IN", "PF1": "HSE_OUT",
    "PG10": "NRST", "PA0": "CURR_ADC", "PA1": "VTX_CLK", "PA2": "UART2_TX", "PA3": "UART2_RX", "PA4": "VBAT_ADC",
    "PA5": "GYRO_SCK", "PA6": "GYRO_MISO", "PA7": "GYRO_MOSI", "PC4": "VTX_PWR_N",
    "PB0": "M1_FC", "PB1": "M2_FC", "PB2": "LED_STRIP_FC", "VREF+": "3V3", "VDDA": "3V3",
    "PB10": "UART3_TX", "VDD": "3V3", "PB11": "UART3_RX",
    "PB12": "OSD_CS", "PB13": "OSD_SCK", "PB14": "OSD_MISO", "PB15": "OSD_MOSI",
    "PC6": "LED0", "PA8": "BEEPER", "PA9": "UART1_TX", "PA10": "UART1_RX", "PA11": "USB_DM", "PA12": "USB_DP",
    "PA13": "SWDIO", "PA14": "SWCLK", "PA15": "I2C_SCL", "PC10": "VTX_LE", "PC11": "VTX_DATA",
    "PB3": "FLASH_SCK", "PB4": "FLASH_MISO", "PB5": "FLASH_MOSI", "PB6": "M3_FC", "PB7": "I2C_SDA",
    "PB8": "BOOT0", "PB9": "M4_FC", "VSS": "GND",
}
FC = ic("U", "MCU_ST_STM32G4:STM32G473CEUx", "STM32G473CEU6", "Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm",
        {"by_name": MCU_PINS}, "C1342773", "STM32G473CEU6", "STMicroelectronics", 936, critical=True,
        note="Pin map: study/pinmap_fc.json (Betaflight BETAFPVG473_V3 + 5 BC46 changes)")
decouple("3V3", "100nF", "100nF", "100nF", "4.7uF")   # VBAT pin 1, VDD 23 / 35 / 48, bulk
decouple("3V3", "100nF", "1uF")                        # VDDA 21 + VREF+ 20
passive("C", "100nF", "NRST", "GND")
passive("R", "10k", "BOOT0", "GND")                   # PB8-BOOT0: short pad P(BOOT0) to 3V3 for DFU
ic("Y", "Device:Crystal_GND24", "8MHz 20pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
   {"1": "HSE_IN", "2": "GND", "3": "HSE_OUT", "4": "GND"}, "C5181477", "3225 8M 20PF 10PPM", "YXC", 63777)
passive("C", "33pF", "HSE_IN", "GND")                  # 2 x (20 pF - 4.5 pF stray) = 31 -> 33 pF
passive("C", "33pF", "HSE_OUT", "GND")
for i in range(1, 5):                                  # DShot lines to the four ESC processors
    passive("R", "220R", "M%d_FC" % i, "E%d_DSHOT" % i)
passive("R", "220R", "LED_STRIP_FC", "LED_STRIP")
passive("R", "1k", "LED0", "LED0_A")
ic("D", "Device:LED", "Green", "LED_SMD:LED_0603_1608Metric", {"1": "GND", "2": "LED0_A"},
   "C12624", "KT-0603G", "Hubei KENTO", 450901)
ic("Q", "Transistor_FET:2N7002K", "2N7002KM", "Package_TO_SOT_SMD:SOT-723", {"1": "BEEPER", "2": "GND", "3": "BZ_N"},
   "C5174641", "2N7002KM", "JSMSEMI", 7515, note="Low-side buzzer switch, as Board C; SOT-723 (stage 4 shrink)")
passive("R", "100k", "BEEPER", "GND")

# ---------------------------------------------------------------- USB-C (Board C's circuit)
ic("J", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
   {"A1": "GND", "A4": "VBUS", "A5": "CC1", "A6": "USB_DP", "A7": "USB_DM", "A8": None, "A9": "VBUS",
    "B1": "GND", "B4": "VBUS", "B5": "CC2", "B6": "USB_DP", "B7": "USB_DM", "B8": None, "B9": "VBUS",
    "SH": "GND", "A12": "GND", "B12": "GND"},
   "C165948", "TYPE-C-31-M-12", "HRO", 197574, alt="C5337088 TYPE-C-31-M-12A")
ic("U", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
   {"1": "USB_DP", "2": "GND", "3": "USB_DM", "4": "USB_DM", "5": "VBUS", "6": "USB_DP"},
   "C2687116", "USBLC6-2SC6", "UMW", 138850, alt="C2827654 TECH PUBLIC USBLC6-2SC6")
passive("R", "5.1k", "CC1", "GND")
passive("R", "5.1k", "CC2", "GND")

# ---------------------------------------------------------------- gyro, flash, baro
ic("U", "BC46:BMI270", "BMI270", "Package_LGA:Bosch_LGA-14_3x2.5mm_P0.5mm",
   {"1": "GYRO_MISO", "2": None, "3": None, "4": "GYRO_INT", "5": "3V3", "6": "GND", "7": "GND", "8": "3V3",
    "9": None, "10": None, "11": None, "12": "GYRO_CS", "13": "GYRO_SCK", "14": "GYRO_MOSI"},
   "C2836813", "BMI270", "Bosch Sensortec", 23666, critical=True,
   note="4-wire SPI per Bosch DS Rev 1.3 table 22: ASDx/ASCx/OCSB/OSDO/INT2 not connected")
decouple("3V3", "100nF", "100nF")                      # VDDIO pin 5, VDD pin 8
passive("R", "10k", "GYRO_CS", "3V3")
ic("U", "Memory_Flash:W25Q128JVP", "W25Q128JVPIQ", "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm",
   {"1": "FLASH_CS", "2": "FLASH_MISO", "3": "3V3", "4": "GND", "5": "FLASH_MOSI", "6": "FLASH_SCK",
    "7": "3V3", "8": "3V3", "9": "GND"}, "C190862", "W25Q128JVPIQ", "Winbond", 20374,
   note="WSON-8 6 x 5 mm (stage 4 shrink; was SOIC-8). Exposed pad to GND, ASSUME (check Winbond DS)")
decouple("3V3", "100nF")
passive("R", "10k", "FLASH_CS", "3V3")
# BMP581 on I2C1 exactly as Board C (CSB, SDO high = I2C 0x47; INT to GND; 10 ohm supply filter).
ic("U", "BC46:BMP581", "BMP581", "BC46:Bosch_LGA-10_2x2mm_P0.5mm_BMP581",
   {"1": "BARO_VDD", "2": "I2C_SCL", "3": "GND", "4": "I2C_SDA", "5": "BARO_VDD", "6": "BARO_VDD",
    "7": "GND", "8": "GND", "9": "GND", "10": "BARO_VDD"},
   "C5362283", "BMP581", "Bosch Sensortec", 18580, note="LGA: reflow only")
passive("R", "10R", "3V3", "BARO_VDD")
passive("C", "100nF", "BARO_VDD", "GND")
passive("R", "2.2k", "I2C_SCL", "3V3")
passive("R", "2.2k", "I2C_SDA", "3V3")

# ================================================================ OSD AT7456E (HTSSOP-28)
ic("U", "BC46:AT7456E", "AT7456E", "Package_SO:HTSSOP-28-1EP_4.4x9.7mm_P0.65mm_EP2.75x6.2mm",
   {"1": None, "2": None, "3": "3V3", "4": "GND", "5": "OSD_XI", "6": "OSD_XO", "7": None,
    "8": "OSD_CS", "9": "OSD_MOSI", "10": "OSD_SCK", "11": "OSD_MISO", "12": None,
    "13": None, "14": None, "15": None, "16": None, "17": None, "18": None, "19": "OSD_RST",
    "20": "GND", "21": "3V3", "22": "OSD_VIN", "23": "GND", "24": "3V3", "25": "OSD_VOUT",
    "26": "OSD_VOUT", "27": None, "28": None, "29": "GND"},
   "C82351", "AT7456E", "Zhongkewei", 15172, critical=True,
   note="Betaflight MAX7456 driver; SAG tied to VOUT (datasheet: unused SAG to VOUT)")
decouple("3V3", "100nF", "100nF", "100nF")             # DVDD 3, AVDD 21, PVDD 24
passive("R", "10k", "OSD_RST", "3V3")
ic("Y", "Device:Crystal_GND24", "27MHz 12pF", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
   {"1": "OSD_XI", "2": "GND", "3": "OSD_XO", "4": "GND"}, "C5210654", "X201627MOB4SI", "YXC", 34821,
   note="2016 (stage 4 shrink; was 3225 20 pF). DNP load pads kept for bench tuning")
passive("C", "33pF", "OSD_XI", "GND", dnp=True, note="AT7456E typical circuit has no load caps; fit if slow start")
passive("C", "33pF", "OSD_XO", "GND", dnp=True, note="as above")
passive("R", "75R", "CAM_VIDEO", "GND")                # camera line termination
passive("C", "100nF", "CAM_VIDEO", "OSD_VIN")          # AC coupling (datasheet 0.1 uF)
passive("R", "75R", "OSD_VOUT", "VID_OUT")             # back-termination, 75 ohm load below: 1 Vpp
passive("R", "75R", "VID_OUT", "GND")

# ================================================================ VTX RTC6705 (QFN-40), pins per PARTS_STAGE2.md
RTC = {str(n): None for n in range(1, 42)}
RTC.update({"1": "VTX_SPISE", "5": "VTX_DATA_R", "6": "VTX_LE_R", "7": "VTX_CLK_R",
            "8": "3V3_VTX", "9": "3V3_VTX", "10": "VTX_MOD", "17": "VTX_AVDD65", "22": "3V3_VTX",
            "23": "VTX_REG18A", "24": "VTX_X1", "25": "VTX_X2", "26": "VTX_REG18B", "27": "VTX_CP",
            "28": "GND", "29": "VTX_VT", "30": "3V3_VTX", "31": "3V3_VTX", "32": "3V3_VTX", "33": "GND",
            "34": "VTX_PAOUT", "35": "VTX_PAOUT", "38": "GND", "39": "3V3_VTX", "40": "VTX_LDD", "41": "GND"})
ic("U", "BC46:RTC6705", "RTC6705", "Package_DFN_QFN:QFN-40-1EP_6x6mm_P0.5mm_EP4.6x4.6mm", RTC,
   "C913074", "RTC6705", "RichWave", 0, critical=True,
   alt="JLC pre-order (about 11 days, minimum 9); LCSC same number",
   note="0 in stock on 11 Dec 2026: pre-order before the board order. Betaflight USE_VTX_RTC6705_SOFTSPI")
passive("R", "1k", "VTX_SPISE", "3V3_VTX")             # SPI mode select
passive("R", "1k", "VTX_DATA", "VTX_DATA_R")
passive("R", "1k", "VTX_LE", "VTX_LE_R")
passive("R", "1k", "VTX_CLK", "VTX_CLK_R")
for _ in range(4):                                     # supply groups 8/9, 22, 30-32, 39
    decouple("3V3_VTX", "100nF", "100pF")
passive("C", "4.7uF", "VID_OUT", "VID_AC")             # video coupling
passive("R", "1.2k", "VID_AC", "VTX_MOD")              # sets FM deviation (bench)
passive("R", "510k", "VTX_MOD", "3V3_VTX")             # VT_Mod bias
passive("R", "560k", "VTX_MOD", "GND")
passive("R", "3.3k", "VTX_AVDD65", "3V3_VTX")
passive("C", "1uF", "VTX_AVDD65", "GND")
passive("C", "470nF", "VTX_REG18A", "GND")
passive("C", "470nF", "VTX_REG18B", "GND")             # tinyFINITY decouples pin 26 (OpenAIO leaves it open)
ic("Y", "Device:Crystal_GND24", "8MHz 20pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
   {"1": "VTX_X1", "2": "GND", "3": "VTX_X2", "4": "GND"}, "C5181477", "3225 8M 20PF 10PPM", "YXC", 63777)
passive("C", "33pF", "VTX_X1", "GND")
passive("C", "33pF", "VTX_X2", "GND")
passive("R", "100k", "VTX_CP", "VTX_VT")               # PLL loop filter (both references)
passive("C", "1uF", "VTX_VT", "GND")
passive("R", "47k", "VTX_VT", "VTX_LF")
passive("C", "4.7uF", "VTX_LF", "GND")
passive("R", "51R", "VTX_LDD", "3V3_VTX")
passive("C", "1uF", "VTX_LDD", "GND")
passive("L", "1.2nH", "VTX_PAOUT", "VTX_PAFEED")       # PA DC feed (tinyFINITY L1)
passive("R", "10R", "VTX_PAFEED", "3V3_VTX")
passive("C", "10pF", "VTX_PAFEED", "GND")
passive("C", "3.3pF", "VTX_PAOUT", "VTX_ATT_IN")       # DC block into the attenuator
passive("R", "56R", "VTX_ATT_IN", "GND", note="22 dB pi pad: sets VTX power, tuned on the bench")
passive("R", "300R", "VTX_ATT_IN", "VTX_ATT_OUT")
passive("R", "56R", "VTX_ATT_OUT", "GND")
passive("C", "10pF", "VTX_ATT_OUT", "PA_IN")           # SE5004L RFin needs a DC block

# ---------------------------------------------------------------- VTX amplifier SE5004L (QFN-20)
ic("U", "BC46:SE5004L", "SE5004L-R", "BC46:QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_Vias0.3",
   {"1": "GND", "2": "GND", "3": "PA_IN", "4": "GND", "5": "VREF_PA", "6": None, "7": None, "8": "V5",
    "9": "V5", "10": "PA_DET", "11": "GND", "12": "GND", "13": "PA_OUT", "14": "GND", "15": "GND",
    "16": "GND", "17": "GND", "18": "V5", "19": "V5", "20": "V5", "21": "GND"},
   "C210263", "SE5004L-R", "Skyworks", 995, critical=True,
   note="32 dB gain; -9 dBm in -> about +23 dBm (200 mW). SP1/SP2 (EVM caps) not needed for FM. NU pin 1 in GND metal")
for _ in range(5):                                     # VCC1 20, VCC2 8/19, VCC3 9/18
    decouple("V5", "100pF", "1nF")
decouple("V5", "10uF")
passive("R", "1k", "PA_DET", "PA_DET_TP")
ic("FL", "BC46:BPF_3P", "RFBPF1608060K98Q1C", "BC46:Walsin_BPF_1608_3pad", {"1": "PA_OUT", "2": "GND", "3": "VTX_ANT"},
   "C2442150", "RFBPF1608060K98Q1C", "Walsin", 7592, note="5.15-5.95 GHz band-pass (harmonics)")
ic("J", "Connector:Conn_Coaxial", "U.FL VTX", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical",
   {"1": "VTX_ANT", "2": "GND"}, "C88374", "U.FL-R-SMT-1(80)", "Hirose", 363529)

# ================================================================ ELRS: ESP32-C3FH4 + SX1281 (ExpressLRS "Generic C3 2400")
ic("U", "MCU_Espressif:ESP32-C3", "ESP32-C3FH4", "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm",
   {"1": "ESP_LNA", "2": "ESP_VDDPA", "3": "ESP_VDDPA", "4": None, "5": "SX_DIO1", "6": "SX_RST",
    "7": "ESP_EN", "8": "SX_BUSY", "9": "SX_MOSI", "10": "SX_MISO", "11": "3V3_RF", "12": "SX_SCK",
    "13": "SX_NSS", "14": "ESP_LED", "15": "ESP_BOOT", "16": None, "17": "3V3_RF", "18": "ESP_VDDSPI",
    "19": None, "20": None, "21": None, "22": None, "23": None, "24": None, "25": None, "26": None,
    "27": "UART3_TX", "28": "UART3_RX", "29": "ESP_XN", "30": "ESP_XP", "31": "3V3_RF", "32": "3V3_RF",
    "33": "GND"},
   "C2858491", "ESP32-C3FH4", "Espressif", 9485, critical=True,
   note="GPIO20 (pin 27) = CRSF RX from FC UART3 TX; GPIO21 (28) = TX. VDD_SPI is an output feeding the "
        "in-package flash (Espressif checklist: 1 uF at the pin); OpenRX ties it to 3V3 instead")
decouple("3V3_RF", "100nF", "100nF", "100nF", "1uF")   # 11, 17, 31/32, bulk
passive("C", "1uF", "ESP_VDDSPI", "GND")               # VDD_SPI output (in-package flash)
passive("L", "2.0nH", "3V3_RF", "ESP_VDDPA")
passive("C", "1uF", "ESP_VDDPA", "GND")
passive("R", "10k", "ESP_EN", "3V3_RF")
passive("C", "1uF", "ESP_EN", "GND")
passive("R", "10k", "SX_RST", "3V3_RF")
passive("R", "10k", "ESP_LED", "3V3_RF")               # GPIO8 strap high
passive("R", "10k", "ESP_BOOT", "3V3_RF")              # GPIO9: short pad to GND at power-up for download
ic("Y", "Device:Crystal_GND24", "40MHz 10pF", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
   {"1": "ESP_XP2", "2": "GND", "3": "ESP_XN", "4": "GND"}, "C49158180", "Y201640MEBCX", "YXC", 2142,
   alt="C2875272 CJ17-400001010B20 (1612, needs another footprint)", note="Land to check against the YXC drawing")
passive("L", "24nH", "ESP_XP", "ESP_XP2")
passive("C", "15pF", "ESP_XP2", "GND")
passive("C", "15pF", "ESP_XN", "GND")
# No Wi-Fi antenna (owner, 12 Dec 2026: USB-only budget, and its 6 x 6 mm copper-free corner). ELRS is
# updated through Betaflight passthrough on UART3. The ESP32-C3 RF pin ends in a DC-blocked 51 ohm load so an
# accidental Wi-Fi start does not drive an open pin. Firmware rule: ELRS built with auto Wi-Fi off (stage 7).
passive("C", "100pF", "ESP_LNA", "ESP_TERM")
passive("R", "51R", "ESP_TERM", "GND")
ic("D", "BC46:SK6805-EC15", "SK6805-EC15", "LED_SMD:LED_SK6812_EC15_1.5x1.5mm",
   {"1": "ESP_LED", "2": "LED_5V", "3": None, "4": "GND"}, "C2890035", "SK6805-EC15", "OPSCO", 252589,
   note="ELRS status LED (GRB). Top view: 1 DIN BL, 2 VDD BR, 3 DOUT TR, 4 GND TL = KiCad EC15 pads")
ic("D", "Device:D", "1N4148WS", SOD323, {"1": "LED_5V", "2": "V5"}, "C2128", "1N4148WS", "CJ", 4908478, jlc="Basic",
   note="V5 - 0.7 V = 4.3 V: VIH 0.7 x 4.3 = 3.0 V, met by 3.3 V GPIO")
passive("C", "100nF", "LED_5V", "GND")

SX = {str(n): None for n in range(1, 26)}
SX.update({"1": "SX_VRPA", "2": "SX_DCC_FB", "3": "SX_RST", "4": "SX_XTA", "5": "GND", "7": "SX_BUSY",
           "8": "SX_DIO1", "11": "3V3_RF", "12": "SX_DCC_FB", "13": "GND", "14": "SX_DCC_SW", "15": "3V3_RF",
           "16": "SX_MISO", "17": "SX_MOSI", "18": "SX_SCK", "19": "SX_NSS", "20": "GND", "21": "GND",
           "22": "SX_RFIO", "23": "GND", "24": "GND", "25": "GND"})
ic("U", "BC46:SX1281", "SX1281IMLTRT", "Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm", SX,
   "C2151551", "SX1281IMLTRT", "Semtech", 11054, critical=True,
   note="Pins per Semtech DS Rev 3.2 table 2-1; pin 5 GND tied (OpenRX leaves it open); XTB open with TCXO")
passive("C", "10nF", "SX_VRPA", "GND")
ic("L", "Device:L", "15uH", "Inductor_SMD:L_0805_2012Metric", {"1": "SX_DCC_SW", "2": "SX_DCC_FB"},
   "C383402", "MLZ2012M150WT000", "TDK", 27982, note="SX1281 DC-DC (Semtech reference)")
passive("C", "470nF", "SX_DCC_FB", "GND")
passive("C", "10nF", "SX_DCC_FB", "GND")
decouple("3V3_RF", "100nF", "100nF")                   # VBAT_IO 11, VBAT 15
ic("Y", "BC46:TCXO_4P", "52MHz TCXO", "BC46:YXC_TCXO_2016", {"1": None, "2": "GND", "3": "SX_TCXO", "4": "3V3_RF"},
   "C22434896", "OW7EL89CENUNFAYLC-52M", "YXC", 9058, note="Clipped sine, 3.3 V; pin 1 NC must stay open")
decouple("3V3_RF", "100nF")
passive("C", "1nF", "SX_TCXO", "SX_XTA")
# Semtech SX1280/1 DS Rev 3.2 section 15.1 RF match (replaces the 0-stock 2450FM07D0034T).
passive("C", "0.8pF", "SX_RFIO", "GND")
passive("L", "3.0nH", "SX_RFIO", "SX_RF1")
passive("C", "1.2pF", "SX_RF1", "GND")
passive("L", "2.5nH", "SX_RF1", "SX_RF2")
passive("C", "0.5pF", "SX_RF1", "SX_RF2")
passive("C", "1.2pF", "SX_RF2", "GND")
passive("C", "100pF", "SX_RF2", "SX_ANT")
ic("J", "Connector:Conn_Coaxial", "U.FL ELRS", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical",
   {"1": "SX_ANT", "2": "GND"}, "C88374", "U.FL-R-SMT-1(80)", "Hirose", 363529)

# ================================================================ ESC x4: AT32F421K8U7 + FD6288Q + 3 x SiZ340DT
# AM32 target SEQURE_4IN1_F421: HIN A/B/C = PA10/PA9/PA8, LIN = PB1/PB0/PA7, BEMF PA0/PA4/PA5, neutral PA1,
# VBAT PA6 (10k/1k), current PA2 (no shunt: 10k to GND), NTC PA3 (2.0k pull-up fits its table), DShot PB4.
_ESC_BLOCK = {}                                         # ESC n: (first, end) index in PARTS (study/STAGE5.md s14)
for n in range(1, 5):
    e = "E%d_" % n
    _ESC_BLOCK[n] = [len(PARTS), None]
    ic("U", "BC46:AT32F421K8U7", "AT32F421K8U7", "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm",
       {"1": "3V3_ESC", "2": None, "3": None, "4": e + "NRST", "5": e + "VDDA", "6": e + "FBA", "7": e + "FBN",
        "8": e + "CUR", "9": e + "NTC", "10": e + "FBB", "11": e + "FBC", "12": e + "VBAT", "13": e + "LC",
        "14": e + "LB", "15": e + "LA", "16": None, "17": "3V3_ESC", "18": e + "HC", "19": e + "HB",
        "20": e + "HA", "21": None, "22": None, "23": e + "SWDIO", "24": e + "SWCLK", "25": None, "26": None,
        "27": e + "DSHOT", "28": None, "29": None, "30": None, "31": e + "BOOT0", "32": None, "33": "GND"},
       "C2965611", "AT32F421K8U7", "Artery", 4194, critical=True,
       note="AM32 SEQURE_4IN1_F421; pins per Artery DS v2.02 fig. 4 / table 5 (QFN32)")
    decouple("3V3_ESC", "100nF", "100nF", "1uF")       # VDD 1, VDD 17, bulk
    passive("R", "10R", "3V3_ESC", e + "VDDA")
    passive("C", "100nF", e + "VDDA", "GND")
    passive("C", "100nF", e + "NRST", "GND")
    passive("R", "10k", e + "BOOT0", "GND")
    passive("R", "10k", e + "CUR", "GND")
    passive("R", "10k", "VBAT", e + "VBAT")
    passive("R", "1k", e + "VBAT", "GND")
    passive("R", "2.0k", "3V3_ESC", e + "NTC")
    ic("TH", "Device:Thermistor_NTC", "10k B3380", "Resistor_SMD:R_0402_1005Metric", {"1": e + "NTC", "2": "GND"},
       "C77131", "NCP15XH103F03RC", "Murata", 295744, note="Next to the hottest half-bridge")
    for ph in "ABC":                                   # back-EMF: phase -10k- FBx -1k- GND, FBx -10k- neutral
        passive("R", "10k", e + "PH_" + ph, e + "FB" + ph)
        passive("R", "1k", e + "FB" + ph, "GND")
        passive("R", "10k", e + "FB" + ph, e + "FBN")
    # Gate driver supply: VBAT -47R- VDRV, 18 V Zener clamp, 10 uF + 1 uF. 47 ohm (not 10, STAGE1) keeps the
    # gates under +20 V in a 30 V braking spike (model/power_sim.py: 18.2 V vs 20.2 V with 10 ohm).
    passive("R", "47R 0805", "VBAT", e + "VDRV")
    # 500 mW rating (onsemi MM5Z18VT1G): at 4S LiHV (17.4 V) a low-tolerance zener (16.8 V) conducts
    # continuously, about 0.11 W (model/power_tree.py zener_steady). 200 mW parts fail that derated.
    ic("D", "Device:D_Zener", "MM5Z18VT1G", "Diode_SMD:D_SOD-523", {"1": e + "VDRV", "2": "GND"},
       "C327501", "MM5Z18VT1G", "onsemi", 7471)
    passive("C", "10uF 25V", e + "VDRV", "GND")
    passive("C", "1uF", e + "VDRV", "GND")
    ic("U", "BC46:FD6288Q", "FD6288Q", "Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.65x2.65mm",
       {"1": e + "LA", "2": e + "LB", "3": e + "LC", "4": e + "VDRV", "5": None, "6": "GND", "7": None, "8": None,
        "9": e + "LOC", "10": e + "LOB", "11": e + "LOA", "12": e + "PH_C", "13": e + "HOC", "14": e + "VB_C",
        "15": e + "PH_B", "16": e + "HOB", "17": e + "VB_B", "18": e + "PH_A", "19": e + "HOA", "20": e + "VB_A",
        "21": None, "22": e + "HA", "23": e + "HB", "24": e + "HC", "25": "GND"},
       "C328453", "FD6288Q", "Fortior Tech", 4396, critical=True,
       note="Non-inverting, VIH 2.7 V, VCC 5-20 V; EP tied to COM")
    for ph in "ABC":
        passive("R", "15R", e + "HO" + ph, e + "GH_" + ph)
        passive("R", "15R", e + "LO" + ph, e + "GL_" + ph)
        ic("D", "Device:D_Schottky", "NSR0340V2T1G", "Diode_SMD:D_SOD-523", {"1": e + "VB_" + ph, "2": e + "VDRV"},
           "C94388", "NSR0340V2T1G", "onsemi", 1995, alt="C52754608 NSR0240V2T1G-HXY (40 V, 5950)",
           note="Bootstrap diode (FD6288 has none inside); 40 V 250 mA SOD-523 (stage 4 shrink; was B0540WS)")
        passive("C", "1uF", e + "VB_" + ph, e + "PH_" + ph)   # bootstrap: model/power_tree.py (2S, AM32 full duty)
        ic("Q", "BC46:SiZ340DT", "SiZ340DT", "BC46:Vishay_PowerPAIR-3x3_SiZ340DT",
           {"1": e + "GH_" + ph, "2": "VBAT", "5": e + "GL_" + ph, "6": "GND", "9": e + "PH_" + ph},
           "C269268", "SIZ340DT-T1-GE3", "Vishay", 4027, critical=True,
           note="30 V half-bridge, 5.1 / 9.5 mOhm max; 12 A continuous, 20 A for 3 s (model/esc_thermal.py)")
        passive("C", "100nF 50V", "VBAT", "GND")      # per half-bridge, at its D1 and S2 pads
    decouple("VBAT", "10uF 50V", "10uF 50V")          # ESC bulk ceramics; an electrolytic goes on the battery leads
    _ESC_BLOCK[n][1] = len(PARTS)

# ================================================================ pads
pad("VBAT_IN", "3.0x4.0", "BAT+")
pad("GND", "3.0x4.0", "BAT-")
for n in range(1, 5):
    for ph in "ABC":
        pad("E%d_PH_%s" % (n, ph), "1.6x2.4", "M%d%s" % (n, ph))
for net, label in [("V5", "5V"), ("GND", "G"), ("CAM_VIDEO", "CAM"), ("V5", "5V"), ("GND", "G"),
                   ("UART1_TX", "T1"), ("UART1_RX", "R1"), ("UART2_TX", "T2"), ("UART2_RX", "R2"),
                   ("I2C_SCL", "SCL"), ("I2C_SDA", "SDA"), ("LED_STRIP", "LED"), ("BZ_N", "BZ-"),
                   ("SWDIO", "DIO"), ("SWCLK", "CLK"), ("NRST", "RST"), ("BOOT0", "BT0"), ("3V3", "3V3")]:
    pad(net, "1.0x1.0", label)
for n in range(1, 5):
    pad("E%d_SWDIO" % n, "1.0x1.0", "E%dD" % n)
    pad("E%d_SWCLK" % n, "1.0x1.0", "E%dC" % n)
pad("3V3_ESC", "1.0x1.0", "E3V3")
pad("ESP_BOOT", "1.0x1.0", "RXB")
pad("PA_DET_TP", "1.0x1.0", "DET")
# Bring-up test pads (22 Dec 2026, owner OK; loop/check_programming.py, study/BRINGUP.md section 0). Added last, so no
# earlier reference moves. ERX / ETX are named from the ESP32-C3's side: UART3_TX (from the MCU) feeds its U0RXD.
_TP_FC = {pad("UART3_TX", "1.0x1.0", "ERX"): (35.6, 22.8, 0, "F"), pad("UART3_RX", "1.0x1.0", "ETX"): (35.6, 24.6, 0, "F"),
          pad("VBAT", "1.0x1.0", "VB"): (6.8, 16.6, 0, "F"), pad("3V3_RF", "1.0x1.0", "3RF"): (29.8, 27.4, 0, "F")}
# ESC: each reset pad on the face of that ESC's SWD pads (E1 / E2 top, E3 / E4 bottom).
_TP_ESC = {pad("E1_NRST", "1.0x1.0", "E1R"): (27.0, 33.0, 0, "F"), pad("E2_NRST", "1.0x1.0", "E2R"): (26.8, 7.6, 0, "F"),
           pad("E3_NRST", "1.0x1.0", "E3R"): (14.8, 44.8, 0, "B"), pad("E4_NRST", "1.0x1.0", "E4R"): (10.4, 11.0, 0, "B"),
           pad("VBAT", "1.0x1.0", "VB"): (2.2, 40.4, 0, "F"), pad("V5", "1.0x1.0", "5V"): (25.8, 25.6, 0, "F")}
for i, (x, y) in enumerate(BOARD["holes"], 1):
    part("H%d" % i, "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, "", "", "",
         "", 0, (x, y, 0), bom=False)

# ================================================================ checks and hints for the tools
PWR_FLAG_NETS = ("GND", "VBAT", "VBAT_IN", "V5", "LDO_IN", "VBUS", "BARO_VDD", "ESP_VDDPA",
                 "E1_VDRV", "E2_VDRV", "E3_VDRV", "E4_VDRV", "E1_VDDA", "E2_VDDA", "E3_VDDA", "E4_VDDA",
                 "LED_5V")

# ================================================================ stage 4 shrink: 0402 -> 0201
# Owner decision 12 Dec 2026: keep 32 x 32 mm, shrink hard (study/STAGE4_FIT.md). A passive moves to 0201
# only if (1) the voltage across it stays under 0201's ratings (resistors 25 V; capacitors as listed),
# (2) it is not in an RF path, a thermistor or an inductor, and (3) a stocked 0201 part exists (JLC, 12 Dec 2026).
R0201 = "Resistor_SMD:R_0201_0603Metric"
C0201 = "Capacitor_SMD:C_0201_0603Metric"
STOCK_0201 = {   # value -> (MPN, maker, LCSC, class, stock, footprint); every one is JLC Extended
    "10R": ("RC0201FR-0710RL", "YAGEO", "C106226", "Extended", 309612, R0201),
    "15R": ("RC0201FR-0715RL", "YAGEO", "C138173", "Extended", 12929, R0201),
    "51R": ("RC0201FR-0751RL", "YAGEO", "C163499", "Extended", 100263, R0201),
    "75R": ("RC0201FR-0775RL", "YAGEO", "C274878", "Extended", 150916, R0201),
    "220R": ("0201WMF2200TEE", "UNI-ROYAL", "C270356", "Extended", 25605, R0201),
    "1k": ("RC0201FR-071KL", "YAGEO", "C138165", "Extended", 1474309, R0201),
    "1.2k": ("RTT011201FTH", "RALEC", "C102691", "Extended", 9949, R0201),
    "2.0k": ("AF0201FR-072KL", "YAGEO", "C143987", "Extended", 28588, R0201),
    "2.2k": ("RC0201FR-072K2L", "YAGEO", "C142018", "Extended", 1042506, R0201),
    "3.3k": ("0201WMF3301TEE", "UNI-ROYAL", "C270350", "Extended", 262989, R0201),
    "5.1k": ("AF0201FR-075K1L", "YAGEO", "C143995", "Extended", 9202, R0201),
    "10k": ("RC0201FR-0710KL", "YAGEO", "C106225", "Extended", 3423314, R0201),
    "24.9k": ("RC-01W2492FT", "FOJAN", "C320784", "Extended", 14007, R0201),
    "47k": ("RC0201FR-0747KL", "YAGEO", "C138139", "Extended", 311829, R0201),
    "100k": ("RC0201FR-07100KL", "YAGEO", "C106224", "Extended", 1249388, R0201),
    "510k": ("RC0201FR-07510KL", "YAGEO", "C295805", "Extended", 41258, R0201),
    "560k": ("RTT015603FTH", "RALEC", "C158450", "Extended", 49560, R0201),
    "100nF": ("CC0201KRX5R6BB104", "YAGEO", "C190183", "Extended", 1714016, C0201),   # 10 V
    "1uF": ("CL03A105MQ3CSNC", "Samsung", "C170152", "Extended", 289468, C0201),     # 6.3 V
    "470nF": ("CC0201KRX5R5BB474", "YAGEO", "C326573", "Extended", 79050, C0201),    # 6.3 V
    "1nF": ("CC0201KRX7R9BB102", "YAGEO", "C505464", "Extended", 234258, C0201),     # 50 V
    "100pF": ("CC0201JRNPO9BN101", "YAGEO", "C272870", "Extended", 458903, C0201),   # 50 V
    "33pF": ("CC0201JRNPO9BN330", "YAGEO", "C277477", "Extended", 178761, C0201),
    "15pF": ("CC0201JRNPO9BN150", "YAGEO", "C277480", "Extended", 140910, C0201),
}
CAP_0201_VMAX = {"100nF": 10.0, "1uF": 6.3, "470nF": 6.3, "1nF": 50.0, "100pF": 50.0, "33pF": 50.0, "15pF": 50.0}
RF_NETS = {"VTX_PAOUT", "VTX_PAFEED", "VTX_ATT_IN", "VTX_ATT_OUT", "PA_IN", "PA_OUT", "ESP_LNA", "ESP_TERM",
           "SX_RFIO", "SX_RF1", "SX_RF2", "SX_ANT", "VTX_ANT"}


def net_vmax(net):
    """Highest steady or spike voltage a net reaches, from model/power_sim.py (VBAT 24.2 V in a 30 V spike)."""
    import re
    if net in ("VBAT", "VBAT_IN") or re.match(r"E\d_PH_", net) or net.startswith("BUCK_SW"):
        return 26.0
    if re.match(r"E\d_(VDRV|VB_|HO|GH_)", net):
        return 26.0 + 19.0                       # high side rides on the phase
    if net == "BUCK_FB":
        return 3.6
    if net.startswith("BUCK_"):
        return 26.0
    if net in ("V5", "LDO_IN", "VBUS", "LED_5V", "BZ_N") or net.startswith("E") and net.endswith("_LO"):
        return 5.5
    return 3.6


def across(a, b):
    import re
    va, vb = net_vmax(a), net_vmax(b)
    same_side = lambda n: re.match(r"(E\d)_(VB_|HO|GH_)", n)
    if same_side(a) and same_side(b):
        return 0.0                               # resistor between driver HO and gate: same domain
    if re.match(r"E\d_(LO|GL_)", a) and re.match(r"E\d_(LO|GL_)", b):
        return 0.0
    if "GND" in (a, b):
        return max(va, vb)
    return max(va, vb) if min(va, vb) < 4 else abs(va - vb) + 3.6


SHRUNK = []
for _p in PARTS:
    if _p["fp"] not in (R0402, C0402) or _p["value"].replace(" DNP", "") not in STOCK_0201:
        continue
    _a, _b = _p["nets"]["1"], _p["nets"]["2"]
    if {_a, _b} & RF_NETS:
        continue
    if "BUCK_BOOT" in (_a, _b):
        continue                                 # LMR33630 bootstrap: TI asks for 100 nF 16 V or more
    _v = _p["value"].replace(" DNP", "")
    _lim = 25.0 if _p["ref"].startswith("R") else CAP_0201_VMAX[_v]
    if across(_a, _b) > _lim * (1.0 if _p["ref"].startswith("R") else 0.8):
        continue
    mpn, mfr, lcsc, jlc, stock, fp = STOCK_0201[_v]
    _p["fp"] = fp
    if _p["bom"]:
        _p.update(mpn=mpn, mfr=mfr, lcsc=lcsc, jlc=jlc, stock=stock)
    SHRUNK.append(_p["ref"])


# Model-to-board parity: what model/power_sim.py, power_tree.py and esc_worst.py assumed. Checked by
# loop/check_model_parity.py on the netlist now and on the PCB later (Board C lesson L2).
MODEL_PARITY = {
    "net_capacitance_min_uF": {
        "V5": [66.0, "power_sim: 3 x 22 uF 25 V 1206 (32.8 uF effective on Samsung's DC-bias curve; TI Eq. 6 needs 28.9)"],
        "VBAT": [100.0, "power_sim: 10 x 10 uF 50 V (ASSUME 4 uF effective each at 17 V) + 100 nF at each half-bridge"],
        "E1_VDRV": [11.0, "power_sim: 10 uF 25 V + 1 uF per gate supply"], "E2_VDRV": [11.0, "as E1"],
        "E3_VDRV": [11.0, "as E1"], "E4_VDRV": [11.0, "as E1"],
        "3V3": [4.7, "TLV75533 output capacitor"], "3V3_RF": [10.0, "power_sim: 12 uF effective, Wi-Fi bursts"]},
    "part_on_net": [["SMBJ18A/TR13", "VBAT", "power_sim TVS: VBR 22.1 V max, 0.34 ohm"],
                    ["LMR33630BDDAR", "VBAT", "power_sim buck"],
                    ["TPS7A20285PDQNR", "VREF_PA", "power_tree SE5004L VREF 2.85 V"],
                    ["0805W8F470JT5E", "E1_VDRV", "power_sim: 47 ohm gate-supply resistor (30 V spike -> 18.2 V)"],
                    ["0805W8F470JT5E", "E4_VDRV", "as E1"],
                    ["MM5Z18VT1G", "E1_VDRV", "power_sim: 18 V clamp; power_tree zener_steady: 500 mW part"],
                    ["CL05A105KA5NQNC", "E1_VB_A", "power_tree: 1 uF bootstrap (2S, AM32 full duty from 50 k eRPM)"],
                    ["CL05A105KA5NQNC", "E4_VB_C", "as E1_VB_A"],
                    ["SIZ340DT-T1-GE3", "E1_PH_A", "esc_worst: SiZ340DT max RDS(on) 9.5 / 5.1 mOhm"],
                    ["RC0201FR-0715RL", "E1_GH_A", "esc_worst: 15 ohm gate resistor (dead time 123 ns of 200)"]],
    "ref_values": {},
}

SILK = {"title": "BC46 S2  2-4S AIO", "front": "up", "labels": {p["ref"]: p["note"] for p in PARTS
                                                               if p["ref"].startswith("P") and p["note"]}}

# Local symbols: (reference prefix, left pins, right pins), pins (number, name, electrical type).
P, I, O, B, PI, PO, NC, T = "passive", "input", "output", "bidirectional", "power_in", "power_out", "no_connect", "tri_state"
LOCAL_SYMBOLS = {
    "BMI270": ("U", [("14", "SDx", I), ("13", "SCx", I), ("12", "CSB", I), ("1", "SDO", T), ("2", "ASDx", P),
                     ("3", "ASCx", P), ("10", "OCSB", P), ("11", "OSDO", P)],
               [("8", "VDD", PI), ("5", "VDDIO", PI), ("6", "GNDIO", PI), ("7", "GND", PI), ("4", "INT1", O),
                ("9", "INT2", P)]),
    "BMP581": ("U", [("2", "SCK", I), ("4", "SDI", B), ("5", "SDO", P), ("6", "CSB", I), ("7", "INT", P)],
               [("10", "VDD", PI), ("1", "VDDIO", PI), ("3", "VSS", PI), ("8", "VSS", PI), ("9", "VSS", PI)]),
    "INA186A3_DCK": ("U", [("4", "IN+", I), ("5", "IN-", I), ("1", "REF", I)],
                     [("3", "VS", PI), ("2", "GND", PI), ("6", "OUT", O)]),
    "AT7456E": ("U", [("8", "CS", I), ("9", "SDIN", I), ("10", "SCLK", I), ("11", "SDOUT", T), ("19", "~{RESET}", I),
                      ("5", "CLKIN", I), ("6", "XFB", O), ("7", "CLKOUT", O), ("12", "~{LOS}", O),
                      ("17", "~{VSYNC}", O), ("18", "~{HSYNC}", O), ("22", "VIN", I), ("25", "SAG", I),
                      ("26", "VOUT", O)],
                ([("3", "DVDD", PI), ("21", "AVDD", PI), ("24", "PVDD", PI), ("4", "DGND", PI), ("20", "AGND", PI),
                  ("23", "PGND", PI), ("29", "EP", P)] +
                 [(str(n), "NC", NC) for n in (1, 2, 13, 14, 15, 16, 27, 28)])),
    "RTC6705": ("U", [("1", "SPI_SE", I), ("5", "SPIDATA", I), ("6", "SPILE", I), ("7", "SPICLK", I),
                      ("10", "VT_MOD", I), ("24", "XTAL1", P), ("25", "XTAL2", P), ("27", "CP", P), ("29", "VT", P),
                      ("17", "AVDD_6.5", P), ("23", "REG1D8_1", P), ("26", "REG1D8", P), ("40", "LDD2V5", P),
                      ("34", "PAOUT2", P), ("35", "PAOUT1", P), ("3", "S", P), ("4", "BX", P), ("11", "RF_VT2", P)],
                ([(n, "VDD", PI) for n in ("8", "9", "22", "30", "31", "32", "39")] +
                 [(n, "GND", PI) for n in ("28", "33", "38", "41")] +
                 [(str(n), "NC", P) for n in (2, 12, 13, 14, 15, 16, 18, 19, 20, 21, 36, 37)])),
    "SE5004L": ("U", [("3", "RFIN", I), ("5", "VREF", PI), ("6", "SP1", P), ("7", "SP2", P), ("10", "DET", O),
                      ("13", "RFOUT", O), ("1", "NU", P)],
                [(n, "VCC", PI) for n in ("20", "8", "19", "9", "18")] +
                [(n, "GND", PI) for n in ("2", "4", "11", "12", "14", "15", "16", "17", "21")]),
    "SX1281": ("U", [("19", "NSS", I), ("18", "SCK", I), ("17", "MOSI", I), ("16", "MISO", T), ("3", "~{NRESET}", I),
                     ("7", "BUSY", O), ("8", "DIO1", B), ("9", "DIO2", B), ("10", "DIO3", B), ("4", "XTA", P),
                     ("6", "XTB", P), ("22", "RFIO", P)],
               [("15", "VBAT", PI), ("11", "VBAT_IO", PI), ("2", "VDD_IN", P), ("12", "DCC_FB", P),
                ("14", "DCC_SW", P), ("1", "VR_PA", P)] +
               [(n, "GND", PI) for n in ("5", "13", "20", "21", "23", "24", "25")]),
    "TCXO_4P": ("Y", [("1", "NC", NC), ("3", "OUT", O)], [("4", "VDD", PI), ("2", "GND", PI)]),
    "BPF_3P": ("FL", [("1", "IN", P), ("3", "OUT", P)], [("2", "GND", P)]),
    "SK6805-EC15": ("D", [("1", "DIN", I), ("3", "DOUT", O)], [("2", "VDD", PI), ("4", "GND", PI)]),
    "AT32F421K8U7": ("U",
                     [("4", "NRST", I), ("31", "BOOT0", I), ("2", "PF0", B), ("3", "PF1", B)] +
                     [(str(n), name, B) for n, name in ((6, "PA0"), (7, "PA1"), (8, "PA2"), (9, "PA3"), (10, "PA4"),
                                                         (11, "PA5"), (12, "PA6"), (13, "PA7"), (18, "PA8"),
                                                         (19, "PA9"), (20, "PA10"), (21, "PA11"), (22, "PA12"))],
                     [(str(n), name, B) for n, name in ((23, "PA13"), (24, "PA14"), (25, "PA15"), (14, "PB0"),
                                                         (15, "PB1"), (16, "PB2"), (26, "PB3"), (27, "PB4"),
                                                         (28, "PB5"), (29, "PB6"), (30, "PB7"), (32, "PB8"))] +
                     [("1", "VDD", PI), ("17", "VDD", PI), ("5", "VDDA", PI), ("33", "VSS", PI)]),
    "FD6288Q": ("U", [("22", "HIN1", I), ("23", "HIN2", I), ("24", "HIN3", I), ("1", "LIN1", I), ("2", "LIN2", I),
                      ("3", "LIN3", I), ("4", "VCC", PI), ("6", "COM", PI), ("25", "EP", P)] +
                [(n, "NC", NC) for n in ("5", "7", "8", "21")],
                [("20", "VB1", P), ("19", "HO1", O), ("18", "VS1", P), ("17", "VB2", P), ("16", "HO2", O),
                 ("15", "VS2", P), ("14", "VB3", P), ("13", "HO3", O), ("12", "VS3", P), ("11", "LO1", O),
                 ("10", "LO2", O), ("9", "LO3", O)]),
    "SiZ340DT": ("Q", [("1", "G1", I), ("5", "G2", I)], [("2", "D1", P), ("9", "S1/D2", P), ("6", "S2", P)]),
}

# ================================================================ stage 4 floorplan (40 x 40 mm, study/STAGE4.md)
# Top view, y down, front edge y = 0. ESCs on the bottom, one cell per corner, power stage along the side edge;
# motor pads on the top directly above their transistors. ELRS front-right, VTX rear-left (opposite corners),
# gyro at the centre. ESC n drives Betaflight motor n: 1 rear-right, 2 front-right, 3 rear-left, 4 front-left.
_ROWS = {"front": (10.2, 13.9, 17.6), "rear": (29.8, 26.1, 22.4)}       # phase A, B, C; A nearest the corner
_CELL = {1: ("R", "rear"), 2: ("R", "front"), 3: ("L", "rear"), 4: ("L", "front")}
PLACE = {
    # top
    "J1": (20.0, 0.0, 180), "P1": (17.5, 40.0, 0), "P2": (22.5, 40.0, 0), "R1": (20.0, 33.2, 0),
    "U1": (14.6, 30.5, 0), "U2": (28.0, 34.2, 90), "L1": (34.0, 28.5, 0), "U3": (12.8, 14.0, 0),
    "U5": (15.8, 26.2, 0), "U6": (33.0, 17.8, 0), "U8": (19.5, 14.5, 0), "U10": (20.0, 21.5, 0),
    "U11": (11.4, 4.6, 90), "U13": (27.0, 25.0, 0), "U14": (10.6, 21.5, 180), "U15": (11.0, 32.2, 0),
    "J2": (13.85, 40.0, 0), "U16": (27.5, 16.5, 0), "U17": (28.5, 5.2, 180), "J3": (33.5, 10.9, 0),
    # bottom
    "D1": (20.0, 21.2, 0, "B"), "U4": (20.0, 25.8, 0, "B"),
}
_EXPECT = {"J1": "USB-C", "R1": "0.25mR", "U2": "LMR33630BDDAR", "U8": "STM32G473CEU6", "U10": "BMI270",
           "U13": "AT7456E", "U14": "RTC6705", "U15": "SE5004L-R", "U16": "ESP32-C3FH4", "U17": "SX1281IMLTRT",
           "D1": "SMBJ18A", "U11": "W25Q128JVPIQ"}
_by_ref = {p["ref"]: p for p in PARTS}
for _r, _v in _EXPECT.items():
    if not _by_ref[_r]["value"].startswith(_v):
        raise ValueError("floorplan reference %s is now %s, not %s: renumbered?" % (_r, _by_ref[_r]["value"], _v))
# ESC cells: one hand-placed pattern (ESC 1, rear right, bottom side), moved rigidly to the other three.
# A mirror image would swap pinouts, so the cells are a translation and two 180-degree rotations:
#   ESC 2 = ESC 1 moved 12.2 mm toward the front (phase rows reversed: C nearest the corner; phase order
#           on a BLDC is only a label, direction is set in firmware); ESC 4 = ESC 1 turned 180 degrees about
#           the board centre; ESC 3 = ESC 2 turned 180 degrees.
# Pattern (study/STAGE4.md): FETs in a column at the edge, gate drive in the 2.3 mm strip between them and the
# FD6288: bootstrap caps x 32.05 beside the VB/PH pins, high-side gate resistors x 33.2 at each gate pad;
# low-side gate resistors in a row in front of the LO pins; bootstrap diodes behind / in front of the driver;
# VDRV decoupling left of the VDRV pin. Keeps clear of D1 / U4 (centre spine) and U2's thermal vias in every
# cell (gen/check below).
ESC_PATTERN = {                       # role: (x, y, rot) for ESC 1, bottom side unless noted
    "FET_A": (35.6, 29.8, 0), "FET_B": (35.6, 26.1, 0), "FET_C": (35.6, 22.4, 0),
    "PAD_A": (40.0, 29.8, 90, "F"), "PAD_B": (40.0, 26.1, 90, "F"), "PAD_C": (40.0, 22.4, 90, "F"),
    "DRV": (28.8, 26.1, 0),
    "C_BOOT_A": (32.05, 28.4, 90), "C_BOOT_B": (32.05, 26.35, 90), "C_BOOT_C": (32.05, 24.3, 90),
    "R_HO_A": (33.2, 28.6, 90), "R_HO_B": (33.2, 25.0, 90), "R_HO_C": (33.2, 21.4, 90),
    "R_LO_C": (28.6, 22.6, 90), "R_LO_B": (29.5, 22.6, 90), "R_LO_A": (30.4, 22.6, 90),
    "D_BOOT_A": (30.1, 29.6, 0), "D_BOOT_B": (27.4, 29.6, 0), "D_BOOT_C": (26.8, 22.6, 0),
    "C_VDRV_1U": (25.55, 25.85, 90), "C_VDRV_10U": (23.6, 26.1, 90),
}
_CELL_XFORM = {1: lambda x, y: (x, y, 0), 2: lambda x, y: (x, y - 12.2, 0),
               3: lambda x, y: (40.0 - x, 52.2 - y, 180), 4: lambda x, y: (40.0 - x, 40.0 - y, 180)}
_MCU_XY = {1: (22.4, 35.4), 3: (15.9, 35.4),       # rear strip, either side of centre
           2: (28.5, 4.5), 4: (11.5, 4.5)}          # front: between the hole and the USB-C shell


def _nets_of(p):
    return {v for k, v in p["nets"].items() if k != "by_name" and v}


def _esc_role_ref(n, role):
    E = "E%d_" % n
    one = lambda f: [p["ref"] for p in PARTS if f(p, _nets_of(p))]
    if role.startswith(("FET_", "PAD_", "R_HO_", "R_LO_", "D_BOOT_", "C_BOOT_")):
        ph = role[-1]
        f = {"FET": lambda p, s: p["mpn"] == "SIZ340DT-T1-GE3" and p["nets"].get("9") == E + "PH_" + ph,
             "PAD": lambda p, s: p["value"] == E + "PH_" + ph,
             "R_HO": lambda p, s: s == {E + "GH_" + ph, E + "HO" + ph},
             "R_LO": lambda p, s: s == {E + "GL_" + ph, E + "LO" + ph},
             "D_BOOT": lambda p, s: p["value"].startswith("NSR0340") and E + "VB_" + ph in s,
             "C_BOOT": lambda p, s: s == {E + "PH_" + ph, E + "VB_" + ph}}[role.rsplit("_", 1)[0]]
    elif role == "DRV":
        f = lambda p, s: p["value"] == "FD6288Q" and p["nets"].get("4") == E + "VDRV"
    elif role == "C_VDRV_1U":
        f = lambda p, s: p["ref"][0] == "C" and p["value"] == "1uF" and s == {E + "VDRV", "GND"}
    elif role == "C_VDRV_10U":
        f = lambda p, s: p["ref"][0] == "C" and p["value"].startswith("10uF") and s == {E + "VDRV", "GND"}
    refs = one(f)
    if len(refs) != 1:
        raise ValueError("ESC %d pattern role %s matches %s (want exactly one part)" % (n, role, refs))
    return refs[0]


for _n in (1, 2, 3, 4):
    for _role, _h in ESC_PATTERN.items():
        _x, _y, _rot = _CELL_XFORM[_n](_h[0], _h[1])
        _side = _h[3] if len(_h) > 3 else "B"
        PLACE[_esc_role_ref(_n, _role)] = (round(_x, 3), round(_y, 3), (_h[2] + _rot) % 360, _side)
    _mcu = next(p["ref"] for p in PARTS if p["value"] == "AT32F421K8U7" and "E%d_NRST" % _n in p["nets"].values())
    PLACE[_mcu] = (_MCU_XY[_n][0], _MCU_XY[_n][1], 0, "B")
# RF paths and the last tight parts, hand-placed (study/STAGE4.md). Top side. Each role is found by its exact
# net set (and value), and the build stops if that matches anything but one part.
#  VTX: RTC6705 U14 turned 180 so its PA output faces the SE5004L U15; between them (y 25.1-29.6) the PA feed
#       (L2 bias inductor, C58 bypass, R39 feed) in a row under the output pins, and the DC block C59, the pi
#       attenuator R40/R41/R42 and the coupling cap C60 in a column down to PA_IN. FL1 at PA_OUT, U.FL J2 on
#       the rear edge behind FL1.
#  ELRS: SX1281 U17 turned 180 so RFIO faces down; ESP32 U16 moved 3 mm inward, opening four rows
#       (y 8.45 / 9.75 / 11.05 / 12.35) between them. The match runs RFIO -> L6 -> RF1 (C91 shunt) -> L7 || C92
#       -> RF2 (C93 shunt) -> C94 -> J3. C90 (RFIO shunt) beside L6; C83 (VR_PA bypass) at the VR_PA pin; the
#       ESP32 LNA termination C81 + R48 in the last row at the LNA pin.
#  U3 (MCU LDO) input / output caps either side of it; HSE_IN load cap C29 between Y1 and U8.
RF_PATTERN = {   # role: (value, nets, x, y, rot)
    "VTX_C_DCBLOCK": ("3.3pF", {"VTX_PAOUT", "VTX_ATT_IN"}, 7.6, 26.25, 90),
    "VTX_R_ATT_SER": ("300R", {"VTX_ATT_IN", "VTX_ATT_OUT"}, 7.6, 28.25, 90),
    "VTX_C_PAIN": ("10pF", {"VTX_ATT_OUT", "PA_IN"}, 7.6, 30.6, 90),
    "VTX_R_ATT_IN": ("56R", {"VTX_ATT_IN", "GND"}, 9.3, 26.95, 0),
    "VTX_R_ATT_OUT": ("56R", {"VTX_ATT_OUT", "GND"}, 9.3, 28.95, 0),
    "VTX_L_FEED": ("1.2nH", {"VTX_PAOUT", "VTX_PAFEED"}, 10.9, 25.75, 0),
    "VTX_C_FEED": ("10pF", {"VTX_PAFEED", "GND"}, 12.95, 25.75, 0),
    "VTX_R_FEED": ("10R", {"3V3_VTX", "VTX_PAFEED"}, 12.95, 27.0, 0),
    "VTX_FILTER": ("RFBPF1608060K98Q1C", {"PA_OUT", "GND", "VTX_ANT"}, 14.9, 34.2, 180),
    "SX_L_RFIO": ("3.0nH", {"SX_RFIO", "SX_RF1"}, 27.75, 8.45, 0),
    "SX_C_VRPA": ("10nF", {"SX_VRPA", "GND"}, 29.8, 8.45, 0),
    "SX_C_RF1": ("1.2pF", {"SX_RF1", "GND"}, 25.95, 9.0, 90),
    "SX_L_RF12": ("2.5nH", {"SX_RF1", "SX_RF2"}, 27.6, 9.75, 0),
    "SX_C_RF2": ("1.2pF", {"SX_RF2", "GND"}, 29.65, 9.75, 0),
    "SX_C_RFIO": ("0.8pF", {"SX_RFIO", "GND"}, 25.5, 11.05, 0),
    "SX_C_RF12": ("0.5pF", {"SX_RF1", "SX_RF2"}, 27.6, 11.05, 0),
    "SX_C_ANT": ("100pF", {"SX_RF2", "SX_ANT"}, 29.65, 11.05, 0),
    "ESP_C_LNA": ("100pF", {"ESP_LNA", "ESP_TERM"}, 25.0, 12.35, 0),
    "ESP_R_TERM": ("51R", {"ESP_TERM", "GND"}, 27.05, 12.35, 0),
    "U3_C_IN": ("1uF", {"LDO_IN", "GND"}, 14.75, 14.0, 90),
    "U3_C_OUT": ("4.7uF", {"3V3", "GND"}, 10.85, 14.0, 90),
    "HSE_C_IN": ("33pF", {"HSE_IN", "GND"}, 14.85, 11.2, 90),
    "ESP_L_XTAL": ("24nH", {"ESP_XP", "ESP_XP2"}, 29.1, 12.35, 0),     # ESP32 XTAL_P series L, last ELRS row
}
# Bottom side: 3V3_RF bulk under the ESP32, in the strip ESC 2's cell leaves free (ESC 1 gives it to U2's vias).
RF_PATTERN_B = {"RF_C_BULK": ("10uF", {"3V3_RF", "GND"}, 28.4, 19.05, 0)}
for _role, (_val, _nets, _x, _y, _rot) in RF_PATTERN.items():
    _m = [p["ref"] for p in PARTS if p["value"] == _val and _nets_of(p) == _nets and not p["place"]]
    if _role.startswith("U3_") and len(_m) > 1:   # shared rails: the IC's own cap is written right after it
        _iu3 = [i for i, p in enumerate(PARTS) if p["ref"] == "U3"][0]
        _m = [min((i, r) for i, r in ((i, p["ref"]) for i, p in enumerate(PARTS)) if r in _m and i > _iu3)[1]]
    if len(_m) != 1:
        raise ValueError("RF pattern role %s (%s %s) matches %s (want exactly one part)" % (_role, _val, sorted(_nets), _m))
    PLACE[_m[0]] = (_x, _y, _rot, "F")
for _role, (_val, _nets, _x, _y, _rot) in RF_PATTERN_B.items():
    _m = [p["ref"] for p in PARTS if p["value"] == _val and _nets_of(p) == _nets and not p["place"]]
    if _role == "RF_C_BULK" and len(_m) == 2:    # a pair of identical 3V3_RF bulk caps: the first stays at
        _m = _m[1:]                              # U6 (auto-placed), the second goes under the ESP32
    if len(_m) != 1:
        raise ValueError("pattern role %s (%s %s) matches %s (want exactly one part)" % (_role, _val, sorted(_nets), _m))
    PLACE[_m[0]] = (_x, _y, _rot, "B")
# ---- 45 x 45 (owner, 12 Dec 2026, study/STAGE5.md). The floorplan above is drawn in the 40 x 40 frame of stage 4;
# here it moves to the 45 x 45 board: the ESC cells go out to the new side edges (cells 1-2 x + 5, cells 3-4 stay,
# which mirrors them about the new centre), y + 2.5 for all; everything else moves (+2.5, +2.5). The battery pads,
# the shunt behind them stay on the rear edge (y + 5). One part moves further to free the battery
# entry's other side:
# ESC 1's MCU (was under the shunt) goes right of it, behind the buck U2's thermal vias.
_ESC_REFS = {_esc_role_ref(_n, _role) for _n in (1, 2, 3, 4) for _role in ESC_PATTERN}
_MCU_1 = next(p["ref"] for p in PARTS if p["value"] == "AT32F421K8U7" and "E1_NRST" in p["nets"].values())
_MOVE45 = {_MCU_1: (23.1, 32.85, 0, "B")}           # bottom centre, beside its 3V3_ESC LDO U4 (STAGE5 section 16)


def _to45(ref, h):
    if ref in _MOVE45:
        return _MOVE45[ref]
    x, y = h[0], h[1]
    if ref in _ESC_REFS:
        x, y = x + (5.0 if x > 20.0 else 0.0), y + 2.5
    elif ref == "J2":                           # stage 4 snapped it flush to the rear edge (centre y 37.45)
        x, y = x + 2.5, 37.45 + 2.5
    elif ref in ("P1", "P2", "R1"):             # battery pads stay on the rear edge, the shunt behind them
        x, y = x + 2.5, y + 5.0
    else:
        x, y = x + 2.5, (y + 2.5 if y > 0.01 else y)
    return (round(x, 3), round(y, 3)) + tuple(h[2:])


PLACE = {_r: _to45(_r, _h) for _r, _h in PLACE.items()}

# ---- BC46 rigid ESC cells (owner, 13 Dec 2026, study/STAGE5.md section 14). Every ESC's power stage (24 parts:
# driver, gate drive, FETs, their caps; gen/esc_band.json) is one template, so one routed power stage can be
# copied to the other three. Translation and 180-degree turns only: a mirror image would swap pinouts. The MCU
# group (MCU, passives, NTC, back-EMF dividers) and one bulk cap are placed per cell.
_BAND = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "esc_band.json")))["esc1"]
_BAND_XFORM = {1: lambda x, y, r: (x, y, r), 2: lambda x, y, r: (x, y - 12.2, r),
               3: lambda x, y, r: (W45_ - x, W45_ - (y - 12.2), (r + 180) % 360),
               4: lambda x, y, r: (W45_ - x, W45_ - y, (r + 180) % 360)}
W45_ = 45.0                      # the 45 mm frame these hints are drawn in; _to46 maps it to the board below
for _n, (_a, _e) in _ESC_BLOCK.items():
    for _off, (_x, _y, _r, _s) in _BAND.items():
        _bx, _by, _br = _BAND_XFORM[_n](_x, _y, _r)
        PLACE[PARTS[_a + int(_off)]["ref"]] = (round(_bx, 3), round(_by, 3), round(_br) % 360, _s)
    _ESC_REFS |= {PARTS[_a + int(_off)]["ref"] for _off in _BAND}
# ESC 2's MCU group sat under the SX1281's supply parts (C86, C88, TCXO Y5 at y 1.5-3.3): its passives filled
# the bottom side there, so 3V3_RF had no via site and could not connect even on an empty board (section 13).
# The MCU stays in its strip (the USB-C shell legs and pegs block the area under J1; H2 blocks the right), and
# a bottom-side via landing is kept free under those parts (SX_VIA_LANDING, added to POWER_KEEPOUT below).
_MCU_2 = next(p["ref"] for p in PARTS if p["value"] == "AT32F421K8U7" and "E2_NRST" in p["nets"].values())
PLACE[_MCU_2] = (31.0, 7.3, 0, "B")
# ESC 1's VBAT bulk cap (template offset 46) gives way to ESC 1's MCU in the bottom centre and takes the MCU's
# old corner (STAGE5 section 16).
PLACE[PARTS[_ESC_BLOCK[1][0] + 46]["ref"]] = (30.0, 42.4, 0, "B")
SX_VIA_LANDING = ("B", 28.2, 0.3, 30.9, 3.75)
# Two MCU-group caps the placer left over 4 mm from their pin after the ESC template went in (13 Dec 2026):
# placed by hand in the nearest free spot (pad gap under 4 mm, gate placement_local); "nudge" lets the
# builder move one up to 0.6 mm to clear its 0.05 mm margin.
for _n, _net, _h in ((3, "E3_VDDA", (14.76, 38.95, 90, "B", "nudge")),
                       (4, "E4_NRST", (11.56, 11.0, 90, "B", "nudge"))):   # E4: test pad P41's old spot
    _c = [p["ref"] for p in PARTS[_ESC_BLOCK[_n][0]:_ESC_BLOCK[_n][1]]
          if p["ref"][0] == "C" and _nets_of(p) == {_net, "GND"}]
    if len(_c) != 1:
        raise ValueError("ESC %d cap on %s matches %s" % (_n, _net, _c))
    PLACE[_c[0]] = _h

# ---- 46 x 46 (owner, 14 Dec 2026, BC46). Everything above is drawn in the 45 x 45 frame. Per axis: inside the
# mounting-hole square (7.25-37.75) shift 0.5 mm with the holes; outside it stretch 7.25 -> 7.75 mm so the edges stay
# edges. Slope >= 1 (gaps only grow) and symmetric about the centre (the four ESC cells stay exact copies).
def _m46(v):
    if v <= 7.25:
        return v * 7.75 / 7.25
    if v >= 37.75:
        return 38.25 + (v - 37.75) * 7.75 / 7.25
    return v + 0.5


PLACE = {_r: (round(_m46(_h[0]), 3), round(_m46(_h[1]), 3)) + tuple(_h[2:]) for _r, _h in PLACE.items()}
SX_VIA_LANDING = (SX_VIA_LANDING[0],) + tuple(round(_m46(v), 3) for v in SX_VIA_LANDING[1:])

# ---- power copper (study/STAGE5.md section 4). All in board mm on the 45 x 45 board.
# Per FET (SiZ340DT, bottom): through vias in the VBAT and GND lead rows to the In4 / In1 planes, one via in the
# low-side gate pad (GL leaves on an inner layer), and the phase copper: the FET's switch pad joins a 3.1 mm block
# that runs to the board edge on B.Cu and F.Cu (the motor pad), stitched by a via field.
# The top side over each FET's VBAT and GND rows and the bottom phase strip are kept free of other parts.
# Battery entry (top): P1 -> R1 on a VBAT_IN pour; R1's VBAT pad feeds the In4 plane through a via field under
# it; the battery GND pad P2 feeds In1 through a via field. Both sides stay free of other parts there.
W45 = BOARD["size"][0]
POWER_KEEPOUT = [SX_VIA_LANDING]   # (side, x0, y0, x1, y1): no auto-placed part may overlap
POWER_ZONES = []            # (layer, net, [rects], priority): copper pours, union of rects
VIA_FIELDS = []             # (net, x0, y0, x1, y1, drill, dia): as many vias as fit legally
# ESC power copper variant (20 Dec 2026, study/SPLIT.md "esc2"): BC46_ESC_COPPER or a one-line gen/esc_copper file.
# esc1 = the copper above, unchanged (default). esc2, for esc_current's 14 failures on esc1:
# - FET GND terminal: 0.3 mm vias fit 3-5 in the 0.48 mm gap between one FET's GND row and the next FET's VBAT
#   row (the gate wants 10 A / 15 A = 6 of them). esc2 uses 0.4 / 0.6 mm vias (2.37 A / 3.20 A each by the gate's
#   IPC barrel model, so 5 carry 11.8 A / 16.0 A) at five fixed sites 0.66 mm apart (0.65 is the hole rule; a
#   0.05 mm grid with a strict test lands 0.70 apart and loses the fifth), the first 0.24 mm further out than esc1
#   (still inside the gate's terminal box), and the top-side keepout widened to match.
#   The next FET's VBAT row starts 0.1 mm lower (0.02 mm short of the 0.7 mm via spacing otherwise); its terminal
#   keeps >= 6 vias. Two top-side parts sat over GND rows: the buck inductor L1 (0.75 mm down) and J4 (1 mm right,
#   4.1 mm from the FC's J4 instead of 3.1).
# - plane spreading: In2 GND and In3 VBAT pours after routing (see POURS_AFTER in the split section).
_ESC_COPPER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "esc_copper")
ESC_COPPER = os.environ.get("BC46_ESC_COPPER") or (open(_ESC_COPPER_FILE).read().strip()
                                                   if os.path.exists(_ESC_COPPER_FILE) else "esc1")
if ESC_COPPER not in ("esc1", "esc2"):
    raise ValueError("BC46_ESC_COPPER must be esc1 or esc2")


def _fet_rect(fx, fy, flip, u0, v0, u1, v1):
    """FET-local rect (u along the row toward the motor pad, v down the column in ESC 1's frame) to board mm."""
    if not flip:
        return (round(fx + u0, 3), round(fy + v0, 3), round(fx + u1, 3), round(fy + v1, 3))
    return (round(fx - u1, 3), round(fy - v1, 3), round(fx - u0, 3), round(fy - v0, 3))


for _n in (1, 2, 3, 4):
    for _ph in "ABC":
        _q = _esc_role_ref(_n, "FET_" + _ph)
        _fx, _fy, _frot = PLACE[_q][0], PLACE[_q][1], PLACE[_q][2]
        _flip = _frot % 360 == 180
        _net = "E%d_PH_%s" % (_n, _ph)
        R = lambda u0, v0, u1, v1: _fet_rect(_fx, _fy, _flip, u0, v0, u1, v1)
        _edge = W45 - _fx if not _flip else _fx                     # distance to the near side edge
        _gu0, _gvia, _gko = (-2.1, (0.3, 0.45), -2.3) if ESC_COPPER == "esc1" else (-2.35, (0.4, 0.6), -2.9)
        POWER_KEEPOUT += [("F",) + R(-1.35, -1.8, 1.4, -0.4), ("F",) + R(_gko, 0.95, 1.4, 1.85),
                          ("B",) + R(1.45, -1.55, _edge, 1.55)]
        VIA_FIELDS += [("VBAT",) + R(-1.25, -1.62 if ESC_COPPER == "esc1" else -1.52, 1.3, -0.38) + (0.3, 0.45),
                       ] + ([("GND",) + R(_gu0, 1.15, 0.45, 1.62) + _gvia] if ESC_COPPER == "esc1" else
                            [("GND",) + R(_u, 1.15, _u, 1.62) + _gvia for _u in (-2.36, -1.70, -1.04, -0.38, 0.28)]) + [
                       ("E%d_GL_%s" % (_n, _ph),) + R(0.75, 1.16, 1.2, 1.61) + (0.3, 0.45),
                       (_net,) + R(1.75, -1.3, _edge - 0.65, 1.3) + (0.3, 0.45)]   # 0.425 mm copper to edge (DSN keepout 0.35)
        POWER_ZONES += [("B.Cu", _net, [R(0.6, -0.08, 1.7, 0.95), R(1.45, -1.55, _edge, 1.55)], 2),
                        ("F.Cu", _net, [R(1.45, -1.55, _edge, 1.55)], 2)]
_r1x, _r1y = PLACE["R1"][0], PLACE["R1"][1]
_p2x = PLACE["P2"][0]
POWER_KEEPOUT += [("B", _r1x - 0.1, _r1y - 2.6, _p2x + 2.4, W45), ("F", _r1x - 0.1, _r1y - 2.6, _p2x + 2.4, W45)]
POWER_ZONES += [("F.Cu", "VBAT_IN", [(PLACE["P1"][0] - 1.5, _r1y - 1.7, _r1x - 0.3, W45)], 2),
                ("F.Cu", "VBAT", [(_r1x + 0.1, _r1y - 2.4, _p2x + 2.2, _r1y + 2.0)], 2)]
VIA_FIELDS += [("VBAT", _r1x + 0.3, _r1y - 2.2, _m46(23.5), _r1y - 1.6, 0.3, 0.45),     # top row, with a gap under ESC 1's
               ("VBAT", _m46(24.7), _r1y - 2.2, _p2x + 2.0, _r1y - 1.6, 0.3, 0.45),      # MCU DShot pin for its via (S5 s16)
               ("VBAT", _r1x + 0.3, _r1y - 1.6, _p2x + 2.0, _r1y + 1.8, 0.3, 0.45),
               ("GND", _p2x - 1.4, _r1y + 2.4, _p2x + 1.4, W45 - 0.4, 0.3, 0.45)]

for _r, _h in PLACE.items():
    _by_ref[_r]["place"] = _h


def _auto_near():
    """Every part without a hint is pulled toward the pad of the IC it serves: the part's non-GND net with the
    fewest pins, on the IC defined most recently before it in this file (so a decoupling capacitor lands at
    the IC it was written next to). Pads are named '@NET' and resolved to that IC's pad by pcb_build.py."""
    pins = {}
    for p in PARTS:
        for k, v in p["nets"].items():
            if k == "by_name":
                for _pin, _net in v.items():
                    pins.setdefault(_net, []).append(p["ref"])
            elif v:
                pins.setdefault(v, []).append(p["ref"])
    big = [i for i, p in enumerate(PARTS) if p["ref"][0] in "UJQY" or p["ref"].startswith(("FL", "AE", "L1"))]
    near = {}
    for i, p in enumerate(PARTS):
        if p["place"] or p["ref"].startswith("H"):
            continue
        nets = {v for k, v in p["nets"].items() if k != "by_name" and v and v != "GND"}
        if "by_name" in p["nets"]:
            nets |= {v for v in p["nets"]["by_name"].values() if v and v != "GND"}
        best = None
        for net in sorted(nets, key=lambda n: (len(pins.get(n, [])), n)):
            cands = [j for j in big if j != i and PARTS[j]["ref"] in pins.get(net, [])]
            if not cands:
                continue
            before = [j for j in cands if j < i]
            j = max(before) if before else min(cands)
            best = (PARTS[j]["ref"], net)
            break
        if best:
            near[p["ref"]] = [best[0], "@" + best[1]]
    return near


# Placement order by how tightly a part is bound to its IC (gate placement_local): RF paths and crystals,
# then ESC gate drive (gate resistors, bootstrap, driver supply), then decoupling, then the rest by size.
_FIRST_NETS = RF_NETS | {"HSE_IN", "HSE_OUT", "OSD_XI", "OSD_XO", "VTX_X1", "VTX_X2", "ESP_XP", "ESP_XP2", "ESP_XN",
                         "SX_TCXO", "SX_XTA", "PA_OUT", "VTX_ANT"}


def _tier(p):
    import re
    nets = {v for k, v in p["nets"].items() if k != "by_name" and v}
    if nets & _FIRST_NETS:
        return 0
    if any(s in p["fp"] for s in ("1206", "0805", "2512", "SMB", "Inductor", "L_", "SOD-323", "SOT-")):
        return 1                                 # large parts before the gaps fragment
    if any(re.match(r"E\d_(HO|LO|GH_|GL_|VB_|VDRV)", n) for n in nets):
        return 2
    if p["ref"][0] == "C" and "GND" in nets and len(nets) == 2 and not nets & {"VBAT", "VBAT_IN"}:
        return 3
    return 4


def _derive_tables():
    """NEAR, PLACE_FIRST, SAME_SIDE and LOCAL_LIMIT from PARTS. A function so the FC / ESC split below can rerun it
    on its own part set; the all-in-one result is unchanged."""
    near = _auto_near()
    refs = {p["ref"] for p in PARTS}
    near.update({r: a for r, a in {"C4": ["U2", "@VBAT"], "C5": ["U2", "@VBAT"]}.items()   # buck input capacitors
                 if r in refs and "U2" in refs})                                             # at the buck, not the INA
    # Anchors without a hint must be placed before anything that is pulled toward them (else the part aims at
    # the board centre and fragments it).
    anchors = sorted({v[0] for v in near.values()} - {p["ref"] for p in PARTS if p["place"]})
    first = anchors + [p["ref"] for p in sorted((p for p in PARTS if not p["place"] and not p["ref"].startswith("H")
                                                 and p["ref"] not in anchors and _tier(p) in (0, 2)), key=_tier)]
    same = [p["ref"] for p in PARTS if not p["place"] and _tier(p) in (0, 2)]
    # Parts that must end near their anchor pad (centre to pad, mm) and whether they must share its side.
    # Search radius for the eviction pass (gate placement_local decides what is out of place): RF/crystal 4 mm same
    # side, gate drive 5 mm same side, decoupling 4.5 mm either side (a via through to the IC).
    local = {p["ref"]: {0: (4.0, True), 2: (5.0, True), 3: (4.5, False)}[_tier(p)]
             for p in PARTS if not p["place"] and not p["ref"].startswith("H") and _tier(p) in (0, 2, 3)
             and p["ref"] in near}
    return near, anchors, first, same, local


NEAR, _ANCHORS, PLACE_FIRST, SAME_SIDE, LOCAL_LIMIT = _derive_tables()

# ================================================================ FC / ESC split (owner, 15 Dec 2026, study/SPLIT.md)
# BC46_PART (or a one-line gen/board_part file) picks the board: aio = the all-in-one record (default, unchanged),
# fc = flight controller, esc = 4-in-1 ESC. Both 46 x 46 mm, same 30.5 mm holes and 6-layer stack; joined by J4,
# an 8-pin JST-SH 1.0 in the standard 4-in-1 pinout. References stay as on the all-in-one, for traceability.
_PART_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_part")
BOARD_PART = os.environ.get("BC46_PART") or (open(_PART_FILE).read().strip() if os.path.exists(_PART_FILE) else "aio")
if BOARD_PART not in ("aio", "fc", "esc"):
    raise ValueError("BC46_PART must be aio, fc or esc, not %r" % BOARD_PART)
SH8_PINS = {"1": "VBAT", "2": "GND", "3": "CURR_OUT", "4": None,          # 4 = TLM, reserved: AM32 telemetry
            "5": "E1_DSHOT", "6": "E2_DSHOT", "7": "E3_DSHOT", "8": "E4_DSHOT",   # rides on bidirectional DShot
            "MP": "GND"}
LOCAL_SYMBOLS["SH8_ESC"] = ("J", [("1", "VBAT", P), ("2", "GND", P), ("3", "CURR", P), ("4", "TLM", NC),
                                  ("5", "M1", P), ("6", "M2", P), ("7", "M3", P), ("8", "M4", P)],
                            [("MP", "MP", P)])

if BOARD_PART != "aio":
    _by_ref = {p["ref"]: p for p in PARTS}
    # Battery entry, current sense and the ESC logic supply go with the ESCs; the LMR33630 buck block is on both
    # boards (the standard 8-pin carries no 5 V, and U4 makes 3V3_ESC from V5). Checked by value, as _EXPECT is.
    _ESC_SET = {"R1": "0.25mR", "U1": "INA186A3", "C1": "100nF", "D1": "SMBJ18A", "U4": "TLV75533PDRVR",
                "C14": "1uF", "C15": "4.7uF", "C16": "4.7uF"}
    _BOTH_SET = {"C4": "10uF 50V", "C5": "10uF 50V", "C6": "100nF 50V", "U2": "LMR33630BDDAR", "C7": "100nF",
                 "C8": "1uF", "R5": "100k", "R6": "24.9k", "L1": "3.3uH", "C9": "22uF 25V", "C10": "22uF 25V",
                 "C11": "22uF 25V"}
    for _r, _v in list(_ESC_SET.items()) + list(_BOTH_SET.items()):
        if _by_ref[_r]["value"] != _v:
            raise ValueError("split: %s is now %s, not %s: renumbered?" % (_r, _by_ref[_r]["value"], _v))
    if _by_ref["U4"]["nets"]["1"] != "3V3_ESC" or _by_ref["C14"]["nets"]["1"] != "V5":
        raise ValueError("split: U4 / C14 no longer the 3V3_ESC LDO and its input cap")
    _esc_refs = set(_ESC_SET) | {PARTS[i]["ref"] for _a, _e in _ESC_BLOCK.values() for i in range(_a, _e)}
    _esc_refs |= {p["ref"] for p in PARTS if p["ref"].startswith("P") and (
        p["value"] in ("VBAT_IN", "3V3_ESC") or p["note"] == "BAT-" or
        any(p["value"].startswith("E%d_" % n) for n in range(1, 5)))}
    _esc_refs |= set(_TP_ESC)                    # its VBAT and V5 pads carry the same net names as the FC's
    _both = set(_BOTH_SET) | {p["ref"] for p in PARTS if p["ref"].startswith("H")}
    _keep = (_esc_refs | _both) if BOARD_PART == "esc" else ({p["ref"] for p in PARTS} - _esc_refs)
    PARTS[:] = [p for p in PARTS if p["ref"] in _keep]
    if BOARD_PART == "esc":                      # the INA186 runs from the ESC logic rail, with its bypass cap
        _by_ref["U1"]["nets"]["3"] = "3V3_ESC"
        _by_ref["C1"]["nets"]["1"] = "3V3_ESC"
    # J4 spot (15 Dec 2026): the closest pair of free spots on the placed boards (ESC top, FC bottom, 0.3 mm
    # margin, clear of the holes' 3.3 mm keepout) is ESC (9.4, 17.7) and FC (6.3, 17.7), 3.1 mm apart; both
    # with the cable entry toward the left edge, so the cable leaves the stack sideways.
    _J4_PLACE = {"esc": (9.4, 17.7, 90, "F"), "fc": (6.3, 17.7, 270, "B")}[BOARD_PART]   # 270 on the bottom: entry to the left
    if BOARD_PART == "esc" and ESC_COPPER == "esc2":     # off ESC 4's FET GND rows (Q13, Q14), see ESC_COPPER
        _J4_PLACE = (10.4, 17.7, 90, "F")
        if PLACE.get("L1") != (37.0, 31.5, 0):
            raise ValueError("esc2: L1 is at %s, not (37.0, 31.5, 0)" % (PLACE.get("L1"),))
        PLACE["L1"] = _by_ref["L1"]["place"] = (37.0, 32.25, 0)        # off Q4's GND row (ESC 1)
        # Plane spreading (esc_current check 4): In4 alone cannot carry 40 A / 60 A at r 5 mm round the VBAT entry
        # (that circle is 36 mm; In4 would need 48 mm), and the GND entry's circles cross the VBAT entry field. Like
        # the outer GND pours, the inner signal layers are flooded after routing (no routing cost): In2 GND, In3 VBAT.
        # On esc1's routed board (fin2) this took VBAT spreading 27.6 -> 53.6 A and GND 32.7 -> 47.9 A (need 40 A /
        # 60 A burst), with 0 new DRC violations and 22 -> 22 unconnected.
        POURS_AFTER = dict(POURS_AFTER, **{"In2.Cu": "GND", "In3.Cu": "VBAT"})
    part("J4", "BC46:SH8_ESC", "SH8_ESC", "Connector_JST:JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal",
         dict(SH8_PINS), "C160407", "SM08B-SRSS-TB(LF)(SN)", "JST", "Extended", 42952, place=_J4_PLACE,
         alt="C54582896 XY-SM08B-SRSS-TB (XYECONN, 1790)",
         note="FC-ESC link, standard 4-in-1 pinout: VBAT GND CURR TLM M1 M2 M3 M4; 1 A per pin")
    _nets = set()
    for p in PARTS:
        _nets |= _nets_of(p)
    POWER_NETS = [n for n in POWER_NETS if n in _nets]
    RAIL_NETS = [n for n in RAIL_NETS if n in _nets]
    PWR_FLAG_NETS = tuple(n for n in PWR_FLAG_NETS if n in _nets)
    PLACE = {r: h for r, h in PLACE.items() if r in _keep}
    for _r, _h in (_TP_ESC if BOARD_PART == "esc" else _TP_FC).items():      # spots: tools/pad_sites.py on fc8 / esc2
        PLACE[_r] = _by_ref[_r]["place"] = _h
    if ESCAPE_PADS:
        ESCAPE_PADS = [s for s in ESCAPE_PADS if s.split(".")[0] in _keep]
    # Power copper: the FET, battery-entry and shunt pours, fields and keepouts are all ESC copper. The FC keeps
    # only the 3V3_RF via landing under the ELRS supply parts (POWER_KEEPOUT[0]).
    if BOARD_PART == "fc":
        POWER_KEEPOUT, POWER_ZONES, VIA_FIELDS = POWER_KEEPOUT[:1], [], []
        # fc1 (16 Dec 2026): V5 was 21 of 75 opens (the all-in-one: 22 of 153). Power-class tracks cannot reach
        # every V5 pad, while the In4 VBAT plane fed only the buck (0.82 A, model/split_link.py). On the FC In4
        # carries V5 (the PA, LDOs, camera, LED); VBAT is one Power-class track from J4 to the buck. Same stack-up.
        # BC46_FC_IN4=VBAT builds the fc1 layout.
        PLANE_NETS = {"In1.Cu": "GND", "In4.Cu": os.environ.get("BC46_FC_IN4", "V5")}
        # fc3 floorplan (16 Dec 2026, study/SPLIT.md): fc2's 40 opens all sit in the band between the MCU, the
        # ESP32 and the SX1281, while the area the ESC MCUs left (top, below the gyro) is empty. BC46_FC_FLOOR=fc3
        # (or a one-line gen/fc_floor file) moves, in board mm: the OSD U13 into that area; the ESP32 U16 with its
        # pin parts (LNA termination C81 / R48, XTAL_P inductor L4, bulk C20 under it) 0.8 right and 3.5 down,
        # opening a channel under the SX1281 match; the gyro U10 1.5 down. Courtyards clear; rf_isolation
        # minimums kept (ESP32 to gyro 8.8 mm, min 8; PA to gyro 12.9 mm, min 12). Default: fc2 unchanged.
        _FLOOR_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fc_floor")
        FC_FLOOR = os.environ.get("BC46_FC_FLOOR") or (open(_FLOOR_FILE).read().strip()
                                                       if os.path.exists(_FLOOR_FILE) else "fc2")
        # fc4 (16 Dec 2026): fc3 plus, for its 29 opens (all round the MCU): the MCU U8 with its HSE load cap C29
        # 1.0 down (room above it for the baro, USB and the top-pin VTX resistors), the gyro U10 a further 1.0
        # down (the MCU-gyro gap stays 2.7 mm; PA to gyro 12.2 mm, min 12; ESP32 to gyro 9.2 mm, min 8), and the
        # VTX LDO U5 1.0 down (fc2 / fc3's DRC error: the router's V5 via 0.138 mm from U5 pad 7, min 0.15).
        # fc5 (16 Dec 2026): fc4 plus the ESP32 crystal row repacked. placement_local now measures a crystal to its
        # IC (not its own load caps): Y4 failed at 3.5 mm from U16 (min 3.0) on fc2-fc4 because C81 / R48 / L4 sat
        # between it and the XTAL pins. R48 stands above C81, L4 stands between pin 30 (ESP_XP) and Y4, and Y4 is
        # placed by hand above pins 29 / 30 (a search over spots where Y4, L4, R48 and C81 all pass, no overlap).
        # fc6 (16 Dec 2026): fc5 plus the 16 wire and test pads that the placer had packed on the bottom round the
        # MCU (UART1/2, SWD, NRST, BOOT0, I2C, BZ-, LED, CAM, PA_DET, 2 GND) moved to the top-side board edges: they
        # filled the B.Cu escape area of the QFN, where most of fc5's last 26 opens end (study/SPLIT.md). Right edge:
        # UART1, SWD, BZ-, I2C (all on the MCU's right and top rows); left edge: UART2, NRST, BOOT0 (left row);
        # bottom edge: CAM, LED, PA_DET, GND (towards the OSD and VTX). Pads on top are also the side a wire is
        # soldered from once the FC sits on BC46-ESC. Spots checked clear of fc5's courtyards and holes.
        # fc7 (16 Dec 2026): fc6 plus, for its 17 opens: the MCU crystal Y1 (with its load caps C29 / C30) and the 3V3
        # LDO U3 (with C12 in, C13 out) swap places. On fc6 the LDO sat right against the MCU's HSE pins 5 / 6 and
        # the crystal 4 mm up behind it, so HSE_IN and HSE_OUT were opens; now Y1 stands beside pins 5 / 6 and the
        # LDO takes the crystal's old spot above. The LED-strip pad P26 comes in from the bottom edge (fc6: a 22 mm
        # open) to between the VTX and the gyro, 4 mm from the 5 V pads P15 / P18. The DShot series resistors
        # R10-R13 stay at J4: moving them to the MCU only moves the long run from M*_FC to E*_DSHOT.
        if FC_FLOOR not in ("fc2", "fc3", "fc4", "fc5", "fc6", "fc7", "fc8"):
            raise ValueError("BC46_FC_FLOOR must be fc2 to fc8, not %r" % FC_FLOOR)
        if FC_FLOOR in ("fc3", "fc4", "fc5", "fc6", "fc7", "fc8"):
            _want = [("U13", "AT7456E"), ("U16", "ESP32-C3FH4"), ("U10", "BMI270"), ("C81", "100pF"), ("R48", "51R"),
                     ("L4", "24nH"), ("C20", "10uF")]
            _moves = dict(U16=(0.8, 3.5), C81=(0.8, 3.5), R48=(0.8, 3.5), L4=(0.8, 3.5), C20=(0.8, 3.5),
                          U10=(0.0, 1.5))
            if FC_FLOOR in ("fc4", "fc5", "fc6", "fc7", "fc8"):
                _want += [("U8", "STM32G473CEU6"), ("C29", "33pF"), ("U5", "TLV75533PDRVR")]
                _moves.update(U8=(0.0, 1.0), C29=(0.0, 1.0), U10=(0.0, 2.5), U5=(0.0, 1.0))
            _by_val = {(p["ref"], p["value"]) for p in PARTS}
            for _r, _v in _want:
                if (_r, _v) not in _by_val or _r not in PLACE:
                    raise ValueError("%s floorplan: %s is not the placed %s" % (FC_FLOOR, _r, _v))
            PLACE["U13"] = (24.15, 36.2) + tuple(PLACE["U13"][2:])
            _abs = {}
            if FC_FLOOR in ("fc5", "fc6", "fc7", "fc8"):
                _y4 = [p["ref"] for p in PARTS if p["ref"] == "Y4" and p["value"].startswith("40MHz")]
                if not _y4 or "Y4" in PLACE:
                    raise ValueError("fc5 floorplan: Y4 is not the auto-placed 40 MHz ESP32 crystal")
                _abs = {"L4": (30.4, 18.8, 90, "F"), "R48": (28.3, 17.05, 90, "F"), "Y4": (32.4, 17.5, 90, "F")}
                for _r in ("L4", "R48"):
                    _moves.pop(_r)
            for _r, (_dx, _dy) in _moves.items():
                _h = PLACE[_r]
                PLACE[_r] = (round(_h[0] + _dx, 3), round(_h[1] + _dy, 3)) + tuple(_h[2:])
            if FC_FLOOR in ("fc6", "fc7", "fc8"):
                _pads = {"P20": ("UART1_TX", 43.4, 14.0), "P21": ("UART1_RX", 43.4, 15.75),
                         "P28": ("SWDIO", 43.4, 17.5), "P29": ("SWCLK", 43.4, 19.25), "P27": ("BZ_N", 43.4, 21.0),
                         "P24": ("I2C_SCL", 43.4, 22.75), "P25": ("I2C_SDA", 43.4, 24.5),
                         "P22": ("UART2_TX", 1.6, 12.5), "P23": ("UART2_RX", 1.6, 14.25),
                         "P30": ("NRST", 1.6, 16.0), "P31": ("BOOT0", 1.6, 17.75),
                         "P17": ("CAM_VIDEO", 21.0, 44.0), "P16": ("GND", 22.75, 44.0),
                         "P26": ("LED_STRIP", 24.5, 44.0), "P19": ("GND", 26.25, 44.0),
                         "P43": ("PA_DET_TP", 28.0, 44.0)}
                for _r, (_net, _x, _y) in _pads.items():
                    if _r not in _by_ref or _by_ref[_r]["value"] != _net or _r in PLACE:
                        raise ValueError("fc6 floorplan: %s is not the auto-placed %s pad" % (_r, _net))
                    _abs[_r] = (_x, _y, 0, "F")
            if FC_FLOOR in ("fc7", "fc8"):
                _swap = {"Y1": ("8MHz", (16.3, 18.0, 90, "F")), "C29": ("33pF", (13.6, 17.0, 90, "F")),
                         "C30": ("33pF", (13.6, 19.0, 90, "F")), "U3": ("TLV75533PDRVR", (15.6, 13.4, 0, "F")),
                         "C13": ("4.7uF", (13.4, 13.4, 90, "F")), "C12": ("1uF", (17.75, 13.0, 90, "F")),
                         "P26": ("LED_STRIP", (18.25, 28.0, 0, "F"))}
                for _r, (_v, _h) in _swap.items():
                    if _r not in _by_ref or not _by_ref[_r]["value"].startswith(_v):
                        raise ValueError("fc7 floorplan: %s is not the %s" % (_r, _v))
                    _abs[_r] = _h
            if FC_FLOOR == "fc8":
                # fc8 (21 Dec 2026, study/FAB_FACTS.md, owner choice "RF template + re-route"): the 5.8 GHz VTX
                # chain as a straight line, so every RF net is short or a true 50 ohm line (loop/check_rf_feed.py).
                #  - The pi attenuator column C59 / R41 / C60 stood upside down (rot 90: pad 1 at the bottom), so each
                #    net jumped round its own part (VTX_ATT_IN 5.1 mm for a 0.5 mm hop). Turned 180: PAOUT -> C59 ->
                #    ATT_IN -> R41 -> ATT_OUT -> C60 -> PA_IN top to bottom, pad to neighbouring pad.
                #  - Output: FL1 stood east of the PA with its PA_OUT pad away from U15, and J2's signal pad faced
                #    west, so VTX_ANT hooked back under the PA (fc7: two layer changes after the PA). Now FL1 stands
                #    vertical (rot 270, pad 1 up) beside U15 pin 13 and J2 below it, signal pad up (rot 270):
                #    PA_OUT ~1.8 mm, VTX_ANT ~1.9 mm, one straight F.Cu line (J2 at y 41.1: the placer keeps a gap to FL1). Courtyards checked by hand against U15,
                #    Y2, R26, U13 and U7 (fc7 placed board).
                _rf8 = {"C59": ("3.3pF", (10.6, 29.25, 270, "F")), "R41": ("300R", (10.6, 31.25, 270, "F")),
                        "C60": ("10pF", (10.6, 33.6, 270, "F")),
                        "FL1": ("RFBPF1608060K98Q1C", (17.3, 37.15, 270, "F")),
                        "J2": ("U.FL VTX", (17.3, 41.1, 270, "F"))}
                for _r, (_v, _h) in _rf8.items():
                    if _r not in _by_ref or not _by_ref[_r]["value"].startswith(_v):
                        raise ValueError("fc8 floorplan: %s is not the %s" % (_r, _v))
                    _abs[_r] = _h
            PLACE.update(_abs)
            for _r in ["U13"] + list(_moves) + list(_abs):     # the placer reads each part's hint
                _by_ref[_r]["place"] = PLACE[_r]
    else:
        POWER_KEEPOUT = POWER_KEEPOUT[1:]
    _mpns = {p["mpn"] for p in PARTS}
    _caps = {n: v for n, v in MODEL_PARITY["net_capacitance_min_uF"].items() if n in _nets}
    if BOARD_PART == "fc":                       # the 100 uF ESC bulk moves with the ESCs; the FC's VBAT feeds
        _caps["VBAT"] = [20.0, "split: LMR33630 input only, 2 x 10 uF 50 V as on Board C (ESC bulk is on BC46-ESC)"]
    MODEL_PARITY = {"net_capacitance_min_uF": _caps,
                    "part_on_net": [r for r in MODEL_PARITY["part_on_net"] if r[0] in _mpns and r[1] in _nets],
                    "ref_values": MODEL_PARITY["ref_values"]}
    BOARD = dict(BOARD, title={"fc": "BC46-FC: 2-4S flight controller (G473, ELRS 2.4 GHz, analog VTX, OSD) "
                                     "(generated)",
                               "esc": "BC46-ESC: 2-4S 4-in-1 AM32 ESC (generated)"}[BOARD_PART], rev="F1" if
                 BOARD_PART == "fc" else "E1")
    SILK = {"title": {"fc": "BC46-FC F1  2-4S FC", "esc": "BC46-ESC E1  4in1 AM32"}[BOARD_PART], "front": "up",
            "labels": {p["ref"]: p["note"] for p in PARTS if p["ref"].startswith("P") and p["note"]}}
    NEAR, _ANCHORS, PLACE_FIRST, SAME_SIDE, LOCAL_LIMIT = _derive_tables()
