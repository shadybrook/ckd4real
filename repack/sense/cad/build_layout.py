"""Build a four-layer placement and routing study using KiCad library footprints."""

from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys
import uuid

import sexpdata

ROOT = Path(__file__).resolve().parents[1]
FOOTPRINTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/footprints"
)
ORIGIN = (90, 70)
LOWER = -2
UPPER = 44
K = sexpdata.Symbol

LIB = {
    "mcu": "Package_QFP:LQFP-100_14x14mm_P0.5mm",
    "imu": "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
    "baro": "Quad_Libraries:BMP390_LGA-10_2x2mm",
    "flash": "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
    "ldo": "Quad_Libraries:AP7361C_UDFN3030-8E",
    "boost": "Quad_Libraries:TI_RNM0015A",
    "powerind": "Inductor_SMD:L_Coilcraft_XxL4020",
    "usb": "Quad_Libraries:USB_C_GCT_USB4105_B4_Guide_Clearance",
    "sh": "Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal",
    "gh6": "Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal",
    "gh4": "Connector_JST:JST_GH_SM04B-GHS-TB_1x04-1MP_P1.25mm_Horizontal",
    "r": "Resistor_SMD:R_0603_1608Metric",
    "c": "Capacitor_SMD:C_0603_1608Metric",
    "c0402": "Capacitor_SMD:C_0402_1005Metric",
    "c0805": "Capacitor_SMD:C_0805_2012Metric",
    "polar": "Capacitor_SMD:CP_Elec_6.3x7.7",
    "sot23": "Package_TO_SOT_SMD:SOT-23",
    "sot236": "Package_TO_SOT_SMD:SOT-23-6",
    "sc70": "Package_TO_SOT_SMD:SOT-363_SC-70-6",
    "sense_switch": "Quad_Libraries:ADI_CP-10-16",
    "sense_tvs": "Quad_Libraries:Nexperia_SOD882BD",
    "clock": "Crystal:Crystal_SMD_5032-4Pin_5.0x3.2mm",
    "hole": "MountingHole:MountingHole_4mm",
    "fuse2a": "Quad_Libraries:Bourns_SF-0603F",
    "polyfuse": "Quad_Libraries:Littelfuse_0603L",
    "sod123w": "Diode_SMD:Nexperia_CFP3_SOD-123W",
    "led": "LED_SMD:LED_0603_1608Metric",
    "tp": "TestPoint:TestPoint_Pad_D1.0mm",
    "powerpad": "TestPoint:TestPoint_Pad_D2.0mm",
}

def child(record, key):
    return next((item for item in record if isinstance(item, list) and item and str(item[0]) == key), None)

def transform(x, y, angle):
    cosine, sine = round(math.cos(math.radians(angle)), 8), round(math.sin(math.radians(angle)), 8)
    return x*cosine + y*sine, y*cosine - x*sine

def pos(x, y):
    return f"{ORIGIN[0]+x:.5f} {ORIGIN[1]+y:.5f}"

def stable_id(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "quad-controller-rev-b/" + key))

parts = []
pad_list = []
components = []

def add(ref, typ, value, x, y, angle, nets):
    nets = {str(key): val for key, val in nets.items()}
    library, name = LIB[typ].split(":")
    root = ROOT / "cad" if library == "Quad_Libraries" else FOOTPRINTS
    path = root / f"{library}.pretty" / f"{name}.kicad_mod"
    with path.open() as source:
        footprint = sexpdata.load(source)
    footprint[1:] = [LIB[typ], *[
        item for item in footprint[2:] if not (isinstance(item, list) and str(item[0]) in
        ("version", "generator", "generator_version", "uuid", "property", "fp_text"))
    ]]
    footprint.insert(2, [K("uuid"), stable_id(ref)])
    footprint.insert(3, [K("at"), x + ORIGIN[0], y + ORIGIN[1], angle])
    for key, content in (("Reference", ref), ("Value", value)):
        footprint.append([K("property"), key, content, [K("at"), 0, 0, 0],
                          [K("layer"), "F.Fab"], [K("hide"), K("yes")],
                          [K("effects"), [K("font"), [K("size"), 0.8, 0.8], [K("thickness"), 0.12]]]])
    used = set()
    for pad in (record for record in footprint if isinstance(record, list) and str(record[0]) == "pad"):
        num = pad[1]
        net = nets.get(num, "")
        if net:
            used.add(num)
        # Board pad orientation is absolute. Position remains footprint-local.
        at = child(pad, "at")
        if len(at) == 3:
            at.append(0)
        at[3] += angle
        px, py = transform(at[1], at[2], angle)
        size = child(pad, "size")
        pw, ph = size[1:3]
        if at[3] % 180:
            pw, ph = ph, pw
        pad.append([K("uuid"), stable_id(f"{ref}/pad/{num}/{at[1]},{at[2]}")])
        pad_list.append(dict(ref=ref, pin=num, x=x+px, y=y+py, w=pw, h=ph, net=net,
                             kind=str(pad[2]), shape=str(pad[3]), record=pad))
    if used != set(nets):
        raise ValueError(f"{ref} has missing pad numbers {set(nets)-used}")
    parts.append(footprint)
    components.append((ref, value, typ, x, y, angle))

def pair(ref, typ, value, x, y, angle, a, b):
    add(ref, typ, value, x, y, angle, {"1": a, "2": b})

def tp(ref, x, y, net, power=False):
    add(ref, "powerpad" if power else "tp", net, x, y, 0, {"1": net})

def place():
    mcu = {
        1:"BEEP",2:"LED",4:"SENSE_EN",5:"SENSE_FAULT_N",6:"VDD",10:"GND",11:"VDD",12:"HSE_IN",13:"HSE_OUT",14:"NRST",
        15:"VMON_ADC",16:"IMON_ADC",19:"GND",20:"VDDA",21:"VDDA",26:"GND",27:"VDD",
        29:"IMU_SCK",30:"IMU_MISO",31:"IMU_MOSI",32:"IMU_CS",33:"IMU_INT",
        46:"MAG_SCL",47:"MAG_SDA",48:"VCAP",49:"GND",50:"VDD",51:"FLASH_CS",52:"FLASH_SCK",
        53:"FLASH_MISO",54:"FLASH_MOSI",55:"CRSF_TX",56:"CRSF_RX",59:"TIM4_SPARE",63:"M1_CPU",64:"M2_CPU",
        65:"M3_CPU",66:"M4_CPU",68:"VBUS_N",70:"USB_DM",71:"USB_DP",72:"SWDIO",73:"VCAP",
        74:"GND",75:"VDD",76:"SWCLK",78:"GPS_TX",79:"GPS_RX",83:"ESC_TLM",86:"AUX_TX",
        87:"AUX_RX",94:"BOOT0",95:"BARO_SCL",96:"BARO_SDA",99:"GND",100:"VDD"
    }
    add("U1","mcu","STM32H743VIT6",22.25,19.5,0,mcu)
    add("U2","imu","ICM-42688-P",21.0,31.5,0,{
        1:"IMU_MISO",4:"IMU_INT",5:"IMU_3V3",6:"GND",7:"GND",8:"IMU_3V3",
        9:"GND",12:"IMU_CS",13:"IMU_SCK",14:"IMU_MOSI"})
    add("U3","baro","BMP390",9,7.6,0,{
        1:"VDD",2:"BARO_SCL",3:"GND",4:"BARO_SDA",5:"GND",6:"VDD",8:"GND",9:"GND",10:"VDD"})
    add("U4","flash","W25Q128JVSIQ",33,29.0,90,{
        1:"FLASH_CS",2:"FLASH_MISO",3:"VDD",4:"GND",5:"FLASH_MOSI",6:"FLASH_SCK",7:"VDD",8:"VDD"})
    add("U5","ldo","AP7361C-33FGE-7",11.4,30.6,90,{1:"VDD",4:"GND",5:"V5_CORE",8:"V5_CORE",9:"GND"})
    add("U6","sc70","LM66100DCKR",12.6,37.5,0,{1:"V5_LIM",2:"GND",3:"V5_CORE",6:"V5_CORE"})
    add("U7","sot236","TPS2553DBVR",9.1,37.6,0,{1:"V5_AUX",2:"GND",3:"V5_AUX",5:"ILIM",6:"V5_LIM"})
    add("Q1","sot23","AO3401A",7.65,33.0,0,{1:"GND",2:"V5_AUX",3:"V5_FUSED"})
    add("Q2","sot23","2N7002",30.0,7.3,0,{1:"USB_VBUS",2:"GND",3:"VBUS_N"})
    add("U8","sot236","USBLC6-2SC6",32.6,14.8,90,{1:"USB_DP",2:"GND",3:"USB_DM",4:"USB_DM",5:"USB_VBUS",6:"USB_DP"})
    add("J1","usb","USB-C / DATA",40.9,15.65,90,{
        "A1":"GND","A4":"USB_VBUS","A5":"CC1","A6":"USB_DP","A7":"USB_DM","A9":"USB_VBUS","A12":"GND",
        "B1":"GND","B4":"USB_VBUS","B5":"CC2","B6":"USB_DP","B7":"USB_DM","B9":"USB_VBUS","B12":"GND","SH":"GND"})
    add("J2","sh","ESC / SIGNAL",27.0,40.65,0,{1:"GND",2:"M1",3:"M2",4:"M3",5:"M4",6:"ESC_TLM","MP":"GND"})
    add("J3","gh4","RX / CRSF",40.0,26.9,90,{1:"GND",2:"V5_RX",3:"CRSF_TX",4:"CRSF_RX","MP":"GND"})
    add("J4","gh6","GNSS / COMPASS",19.0,2.25,180,{1:"V5_GNSS",2:"GPS_TX",3:"GPS_RX",4:"MAG_SCL",5:"MAG_SDA",6:"GND","MP":"GND"})
    # Provisional positions are placeholders until the switch loops and surrounding parts are repacked.
    add("U9","boost","TPS630701RNMR",7.0,28.0,0,{
        1:"GND",2:"ACC_PG",3:"ACC_VAUX",4:"GND",5:"V5_ACC",7:"V5_ACC",8:"V5_ACC",
        9:"ACC_L2",10:"GND",11:"ACC_L1",12:"V5_AUX",13:"V5_AUX",14:"ACC_EN",15:"GND"})
    add("U10","sot236","TPS2553DBVR",38.0,30.0,0,
        {1:"V5_ACC",2:"GND",3:"ACC_PG",5:"ILIM_RX",6:"V5_RX"})
    add("U11","sot236","TPS2553DBVR",18.0,7.0,0,
        {1:"V5_ACC",2:"GND",3:"ACC_PG",5:"ILIM_GNSS",6:"V5_GNSS"})
    pair("L1","powerind","XFL4020-152MEC",11.8,28.0,90,"ACC_L1","ACC_L2")
    pair("R23","r","10k",4.8,25.0,0,"V5_AUX","ACC_EN")
    pair("R24","r","10k",4.8,27.0,0,"VDD","ACC_PG")
    pair("R25","r","88k7 1%",38.0,32.3,0,"ILIM_RX","GND")
    pair("R26","r","88k7 1%",17.8,9.3,0,"ILIM_GNSS","GND")
    pair("C21","c","100n VAUX",5.0,29.0,90,"ACC_VAUX","GND")
    pair("C22","c0805","GRM21BC71E106ME11L",8.0,25.5,0,"V5_AUX","GND")
    pair("C23","c0805","GRM21BC71E106ME11L",11.0,25.5,0,"V5_AUX","GND")
    pair("C24","c","TMK107BBJ106MA-T",9.0,24.2,0,"V5_AUX","GND")
    for ref,x in (("C25",8.0),("C26",11.0),("C27",14.0)):
        pair(ref,"c0805","GRM21BC81C226ME44L",x,30.0,0,"V5_ACC","GND")
    pair("C28","c","TMK107BBJ106MA-T",9.0,31.5,0,"V5_ACC","GND")
    pair("C29","c","100n",37.0,31.0,90,"V5_ACC","GND")
    pair("C30","c","100n",19.8,7.0,90,"V5_ACC","GND")
    pair("C31","c0805","10uF 16V",37.0,26.0,90,"V5_RX","GND")
    pair("C32","c0805","10uF 16V",17.0,4.1,0,"V5_GNSS","GND")
    add("Y1","clock","8 MHz / ABM3B",11.0,21.15,90,{1:"HSE_IN",2:"GND",3:"HSE_OUT",4:"GND"})

    # Motor line resistors are near their MCU escape.
    for index, y in enumerate((19.59,18.36,17.13,15.90), 1):
        pair(f"R{index}","r","33R",32.55,y+1.9,0,f"M{index}_CPU",f"M{index}")
        pair(f"R{index+4}","r","100k",25.0+index*1.5,34.75,90,f"M{index}","GND")
    pair("R9","r","5k1",33.0,18.1,90,"CC1","GND")
    pair("R10","r","5k1",35.2,18.65,90,"CC2","GND")
    pair("R11","r","100k",29.7,5.0,0,"VBUS_N","VDD")
    pair("R12","r","10k",22.6,33.2,0,"IMU_CS","IMU_3V3")
    pair("R13","r","4R7",18.2,31.2,0,"VDD","IMU_3V3")
    pair("R14","r","4k7",11.3,7.1,90,"BARO_SCL","VDD")
    pair("R15","r","4k7",12.65,7.1,90,"BARO_SDA","VDD")
    pair("R16","r","4k7",25.0,4.55,90,"MAG_SCL","VDD")
    pair("R17","r","4k7",26.2,4.55,90,"MAG_SDA","VDD")
    pair("R18","r","10k",15.8,7.0,0,"BOOT0","GND")
    pair("R19","r","10k",33,24.6,90,"FLASH_CS","VDD")
    pair("R20","r","30k1 / verify ILIM",7.3,39.4,0,"ILIM","GND")
    pair("R21","r","10R / optional",14.6,24.9,0,"VDD","VDDA")
    pair("R22","r","1k",1.4,14.65,0,"LED","LED_A")
    pair("D1","led","LTST-C190KRKT",1.4,16.35,0,"GND","LED_A")
    pair("F1","fuse2a","SF-0603F200-2",4.4,32.75,0,"V5_IN","V5_FUSED")
    pair("F2","polyfuse","0603L010YR",2,10,0,"V5_ACC","BUZ_5V")
    add("Q3","sot23","AO3400A",2,8,0,{1:"BUZ_GATE",2:"GND",3:"BUZ_SW"})
    pair("R27","r","100R",3,12,0,"BEEP","BUZ_GATE")
    pair("R28","r","100k",6,12,0,"BUZ_GATE","GND")
    pair("D2","sod123w","PMEG2010BER",3,6,0,"BUZ_5V","BUZ_SW")

    tp("TP16",16.0,38.3,"V5_CORE",power=True)
    tp("TP17",13.0,38.3,"GND",power=True)
    pair("C2","c0805","10 uF / LDO input",12.75,35.1,0,"V5_CORE","GND")
    pair("C3","c0805","10 uF / LDO output",11.4,27.1,0,"VDD","GND")
    pair("C4","c0805","2u2 VCAP",29.4,27.6,0,"VCAP","GND")
    pair("C5","c0805","2u2 VCAP",27.0,8.2,0,"GND","VCAP")
    for ref, x, y, angle in (("C6",14.7,16,90),("C7",16.8,26.7,180),("C8",27.1,27.8,90),
                            ("C9",30.4,7.7,0),("C10",18.1,8.25,180)):
        pair(ref,"c","100 nF",x,y,angle,"VDD","GND")
    pair("C11","c","100 nF",13.7,22.7,0,"VDDA","GND")
    pair("C12","c0805","1 uF",11.5,24.9,0,"VDDA","GND")
    pair("C13","c0805","4u7 IMU local",18.4,31.4,0,"IMU_3V3","GND")
    pair("C14","c0402","100 nF",23.4,31.3,90,"IMU_3V3","GND")
    pair("C15","c","100 nF",7,8.0,90,"VDD","GND")
    pair("C16","c","100 nF",34.1,30.9,0,"VDD","GND")
    pair("C17","c","HSE load / TBD",12.55,15.45,0,"HSE_IN","GND")
    pair("C18","c","HSE load / TBD",12.55,22.05,0,"HSE_OUT","GND")
    pair("C19","c0805","10 uF / accessory",4.2,28,0,"V5_AUX","GND")
    pair("C20","c","100 nF",10.8,39.05,0,"V5_LIM","GND")

    for ref,x,y,signal in (("TP1",7,30.9,"V5_IN"),("TP2",4.6,30.9,"GND"),
        ("TP3",24,38,"VDD"),("TP4",26,38,"V5_CORE"),("TP5",28,38,"GND"),
        ("TP6",24.5,6.9,"SWDIO"),("TP7",22.4,6.9,"SWCLK"),("TP8",13.1,22.4,"NRST"),
        ("TP9",15.1,9.5,"BOOT0"),("TP10",7.0,23.0,"VBAT_SENSE_IN"),("TP11",7.0,25.0,"ESC_CURR_IN"),
        ("TP12",28,5.3,"AUX_TX"),("TP13",30,5.3,"AUX_RX"),("TP14",9.4,15.1,"BEEP"),("TP15",9.4,17.1,"LED")):
        tp(ref,x,y,signal,power=ref in ("TP1","TP2"))
    tp("TP18",22.8,9.4,"TIM4_SPARE")
    # West-side sense repack. Coordinates are local to the 90,70 origin.
    # The switch sits on the back, with pad ends aimed at open copper.
    add("U20","sense_switch","ADG7421FBCPZ-RL7",9.2,20.2,0,{
        1:"VBAT_PRE",2:"IMON_PRE",3:"SENSE_FAULT_N",4:"GND",5:"VDD",
        6:"GND",7:"SENSE_EN",8:"SENSE_EN",9:"IMON_SW",10:"VMON_SW"})
    add("D20","sc70","BAV199S-QZ",2.8,16.2,0,{1:"VDD",3:"IMON_BIAS",4:"VDD",6:"VBAT_BIAS"})
    pair("D21","sense_tvs","PESD30VL1BLS-QYL",4.0,18.75,0,"VBAT_SENSE_IN","GND")
    pair("D22","sense_tvs","PESD30VL1BLS-QYL",0.6,21.1,0,"ESC_CURR_IN","GND")
    pair("R45","r","56k2 0.1%",2.8,12.5,90,"VBAT_SENSE_IN","VBAT_DIV_MID")
    pair("R46","r","56k2 0.1%",2.8,15.5,90,"VBAT_DIV_MID","VBAT_PRE")
    pair("R47","r","10k 0.1%",2.8,18.5,90,"VBAT_PRE","GND")
    pair("R49","r","15k 0.1%",5.6,12.5,90,"ESC_CURR_IN","IMON_PRE")
    pair("R50","r","27k4 0.1%",5.6,15.5,90,"IMON_PRE","GND")
    pair("R48","r","100k 1%",5.6,18.5,90,"VBAT_BIAS","VBAT_PRE")
    pair("R51","r","100k 1%",5.6,21.5,90,"IMON_BIAS","IMON_PRE")
    pair("R52","r","4k7 1%",12.2,18.6,0,"VMON_SW","VMON_ADC")
    pair("R53","r","4k7 1%",12.2,21.4,0,"IMON_SW","IMON_ADC")
    pair("R54","r","100k 1%",12.2,24.2,90,"VMON_ADC","GND")
    pair("R55","r","100k 1%",9.2,24.2,90,"IMON_ADC","GND")
    pair("R56","r","100k 1%",2.8,21.5,90,"SENSE_EN","GND")
    pair("R57","r","10k 1%",2.8,24.5,90,"VDD","SENSE_FAULT_N")
    pair("R58","r","1k 1%",5.6,24.5,0,"VDD","GND")
    pair("C45","c","100 nF",9.2,23.4,0,"VDD","GND")
    pair("C46","c","100 nF",14.6,18.6,0,"VMON_ADC","GND")
    pair("C47","c","100 nF",14.6,21.4,0,"IMON_ADC","GND")
    tp("TP19",5,8,"BUZ_5V")
    tp("TP20",5,11,"BUZ_SW")
    tp("TP21",17,32,"IMU_3V3")
    for i in range(1,5):
        tp(f"TP{21+i}",25+i*2,36,f"M{i}")
    for i,(x,y) in enumerate(((5.75,5.75),(36.25,5.75),(5.75,36.25),(36.25,36.25)),1):
        add(f"H{i}","hole","4 mm / M3 grommet",x,y,0,{})

def courtyard_box(footprint, angle):
    geometry = []
    for record in footprint:
        if not isinstance(record, list) or not str(record[0]).startswith("fp_"):
            continue
        layer=child(record,"layer")
        if not layer or layer[1]!="F.CrtYd":
            continue
        if str(record[0])=="fp_circle":
            center=child(record,"center")
            end=child(record,"end")
            radius=math.dist(center[1:3],end[1:3])
            for dx in (-radius,radius):
                for dy in (-radius,radius):
                    geometry.append(transform(center[1]+dx,center[2]+dy,angle))
        else:
            for name in ("start","mid","end"):
                pt=child(record,name)
                if pt:
                    geometry.append(transform(*pt[1:3],angle))
    if not geometry:
        return -.6,-.6,.6,.6
    xs,ys=zip(*geometry)
    return min(xs),min(ys),max(xs),max(ys)

def repack():
    fixed = {"U1","J1","J2","J3","J4","H1","H2","H3","H4"}
    boxes = {c[0]:courtyard_box(f,c[-1]) for c,f in zip(components,parts)}
    occupied=[]
    for i,(ref,value,kind,x,y,angle) in enumerate(components):
        if ref in fixed:
            ax,ay,bx,by=boxes[ref]
            occupied.append((ax+x,ay+y,bx+x,by+y))
    priority={"U8":0,"U2":1,"U3":2,"U4":3,"U5":4,"C1P":5,"C1N":5,"Y1":6,"U6":7,"U7":8}
    movable = sorted((i for i,c in enumerate(components) if c[0] not in fixed),key=lambda i:(
        priority.get(components[i][0],15),-((boxes[components[i][0]][2]-boxes[components[i][0]][0])*
                                   (boxes[components[i][0]][3]-boxes[components[i][0]][1]))))
    for i in movable:
        ref,value,kind,x,y,angle=components[i]
        ax,ay,bx,by=boxes[ref]
        candidates=[(0,x,y)]
        candidates.extend((math.hypot(dx,dy),x+dx*.25,y+dy*.25) for dx in range(-84,85) for dy in range(-84,85))
        for _,nx,ny in sorted(candidates):
            box=(ax+nx,ay+ny,bx+nx,by+ny)
            if min(box[:2])<LOWER+.65 or max(box[2:])>UPPER-.65:
                continue
            if any(box[0] < b[2]+.18 and b[0] < box[2]+.18 and box[1] < b[3]+.18 and b[1] < box[3]+.18 for b in occupied):
                continue
            occupied.append(box)
            pin_children = [pad for pad in pad_list if pad["ref"]==ref]
            for pad in pin_children:
                pad["x"]+=nx-x
                pad["y"]+=ny-y
            at=child(parts[i],"at")
            at[1:3]=[nx+ORIGIN[0],ny+ORIGIN[1]]
            components[i]=(ref,value,kind,nx,ny,angle)
            break
        else:
            raise ValueError(f"No legal placement for {ref}")

def write_board(traces, vias, net_ids):
    # Keep the critical return on In1.Cu and the logic rail on In2.Cu.
    layers = '(0 "F.Cu" signal) (1 "In1.Cu" power) (2 "In2.Cu" power) (31 "B.Cu" signal) '
    layers += ' '.join(f'({i} "{name}" user)' for i,name in (
        (32,"B.Adhes"),(33,"F.Adhes"),(34,"B.Paste"),(35,"F.Paste"),(36,"B.SilkS"),(37,"F.SilkS"),
        (38,"B.Mask"),(39,"F.Mask"),(40,"Dwgs.User"),(41,"Cmts.User"),(42,"Eco1.User"),(43,"Eco2.User"),
        (44,"Edge.Cuts"),(45,"Margin"),(46,"B.CrtYd"),(47,"F.CrtYd"),(48,"B.Fab"),(49,"F.Fab")))
    net_strings = [f'(net {i} "{name}")' for name,i in net_ids.items()]
    for pad in pad_list:
        if pad["net"]:
            pad["record"].append([K("net"), net_ids[pad["net"]], pad["net"]])
    lines = ['(kicad_pcb (version 20241229) (generator "pcbnew")',
             '(general (thickness 1.6)) (paper "A4")',
             '(title_block (title "Quadcopter flight controller - routing study") (rev "B"))',
             f'(layers {layers})','(setup (pad_to_mask_clearance 0))', *net_strings]
    lines.extend(sexpdata.dumps(part) for part in parts)
    lines.append(f'(gr_rect (start {pos(LOWER,LOWER)}) (end {pos(UPPER,UPPER)}) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{stable_id("outline")}"))')
    for label,x,y in (("FC / REV B",28,40.2),("GNSS",19.0,1.0),("CRSF",38.6,23.2),
                      ("ESC",30.4,41.15),("5 V IN",9.2,30.9),("FRONT",23,2.0)):
        lines.append(f'(gr_text "{label}" (at {pos(x,y)} 0) (layer "Dwgs.User") (uuid "{stable_id(label)}") (effects (font (size 0.8 0.8) (thickness 0.13))))')
    for plane,net in (("In1.Cu","GND"),("In2.Cu","VDD")):
        polygon = " ".join(f'(xy {pos(x,y)})' for x,y in ((LOWER+.45,LOWER+.45),(UPPER-.45,LOWER+.45),(UPPER-.45,UPPER-.45),(LOWER+.45,UPPER-.45)))
        lines.append(f'(zone (net {net_ids[net]}) (net_name "{net}") (layer "{plane}") '
                     f'(uuid "{stable_id(plane)}") (hatch edge 0.5) (connect_pads (clearance 0.21)) '
                     f'(min_thickness 0.2) (fill yes (thermal_gap 0.25) (thermal_bridge_width 0.35)) '
                     f'(polygon (pts {polygon})))')
    for index,(net,layer,start,end,width) in enumerate(traces):
        name = ("F.Cu","B.Cu")[layer]
        lines.append(f'(segment (start {pos(*start)}) (end {pos(*end)}) (width {width}) (layer "{name}") '
                     f'(net {net_ids[net]}) (uuid "{stable_id("track/"+str(index))}"))')
    for index,(net,point) in enumerate(vias):
        lines.append(f'(via (at {pos(*point)}) (size 0.55) (drill 0.3) (layers "F.Cu" "B.Cu") '
                     f'(net {net_ids[net]}) (uuid "{stable_id("via/"+str(index))}"))')
    lines.append(')')
    save = ROOT/"cad"/"Quad-FC-RevB.kicad_pcb"
    save.write_text("\n".join(lines) + "\n")

def main():
    place()
    repack()
    net_ids = {name:index+1 for index,name in enumerate(sorted({pad["net"] for pad in pad_list if pad["net"]}))}
    from route_layout import route
    traces, vias, findings = route(pad_list)
    write_board(traces, vias, net_ids)
    with (ROOT/"cad"/"layout-pads.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("reference","pad","net","x_mm","y_mm","width_mm","height_mm","kind"))
        writer.writerows([p[key] for key in ("ref","pin","net","x","y","w","h","kind")] for p in pad_list if p["net"])
    with (ROOT/"cad"/"placement.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("reference","part","footprint_key","x_mm","y_mm","rotation_deg"))
        writer.writerows(components)
    (ROOT/"evidence"/"layout-routes.json").write_text(json.dumps(findings,indent=2)+"\n")
    print(f"{len(components)} footprints, {len(traces)} track segments, {len(vias)} vias.")

if __name__ == "__main__":
    main()
