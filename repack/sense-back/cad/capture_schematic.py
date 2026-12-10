"""Capture Rev B's documented circuits as an editable KiCad schematic."""

from copy import deepcopy
from pathlib import Path
import sys
import uuid

import sexpdata as sx

import build_layout as layout

S = sx.Symbol
ROOT = Path(__file__).resolve().parent
PROJECT = "Quad-FC-RevB"
NAMESPACE = uuid.UUID("859f741b-b94d-4a83-907a-1efa09271c69")
MODEL_LIB = "Quad_Logic"
SYMBOL_ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/symbols"
)

def uid(name):
    return str(uuid.uuid5(NAMESPACE, name))

def records(parent, name):
    return [v for v in parent if isinstance(v, list) and v and str(v[0]) == name]

def item(parent, name):
    return next(iter(records(parent, name)), None)

def prop(name, value, at, hidden=False):
    effects = [S("effects"), [S("font"), [S("size"), 1.27, 1.27]]]
    if hidden:
        effects.append([S("hide"), S("yes")])
    return [S("property"), name, value, [S("at"), *at], effects]

def snap(value):
    return round(round(value/1.27)*1.27, 4)

def dump(path, document):
    header = "(" + str(document[0])
    path.write_text(header + "\n" + "\n".join("  " + sx.dumps(entry) for entry in document[1:]) + "\n)\n")

def make_pin(number, name, electrical, x, y, angle, length=2.54):
    effects = [S("effects"), [S("font"), [S("size"), 1.016, 1.016]]]
    return [S("pin"), S(electrical), S("line"), [S("at"), x, y, angle],
            [S("length"), length], [S("name"), name, effects], [S("number"), str(number), effects]]

def box_symbol(name, ref, left, right, width=17.78):
    ymax = max(len(left), len(right), 1) * 1.27
    body = [S("rectangle"), [S("start"), -width/2, ymax],
            [S("end"), width/2, -ymax], [S("stroke"), [S("width"), .254], [S("type"), S("default")]],
            [S("fill"), [S("type"), S("background")]]]
    pins = []
    for side, entries in enumerate((left, right)):
        for i, (number, label, typ) in enumerate(entries):
            pins.append(make_pin(number, label, typ, (1 if side else -1)*(width/2+2.54),
                                 ymax-1.27-i*2.54, 180 if side else 0))
    return [S("symbol"), name, [S("pin_names"), [S("offset"), .508]],
            [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
            prop("Reference", ref, (0, ymax+2.54, 0)),
            prop("Value", name, (0, ymax+5.08, 0)),
            [S("symbol"), name+"_0_1", body], [S("symbol"), name+"_1_1", *pins]]

def symbol_pins(definition):
    for body in records(definition, "symbol"):
        yield from records(body, "pin")

class Symbols:
    def __init__(self):
        self.libraries = {}
        self.flat = {}
        self.local = {}

    def install_local(self, symbol):
        name = symbol[1]
        self.local[name] = symbol
        return f"{MODEL_LIB}:{name}"

    def stock(self, library, name):
        if library not in self.libraries:
            with (SYMBOL_ROOT / (library+".kicad_sym")).open() as source:
                self.libraries[library] = {d[1]:d for d in records(sx.load(source), "symbol")}
        definition = deepcopy(self.libraries[library][name])
        parent = item(definition, "extends")
        if parent is None:
            return definition
        base = self.stock(library, parent[1])
        root = base[1]
        base[1] = name
        for body in records(base, "symbol"):
            body[1] = name + body[1][len(root):]
        for override in records(definition, "property"):
            base = [r for r in base if not (isinstance(r, list) and str(r[0]) == "property" and r[1] == override[1])]
            base.append(override)
        return base

    def require(self, key):
        if key not in self.flat:
            library, name = key.split(":")
            definition = deepcopy(self.local[name]) if library == MODEL_LIB else self.stock(library, name)
            definition[1] = key
            self.flat[key] = definition
        return self.flat[key]

def local_devices(symbols):
    mcu = symbols.stock("MCU_ST_STM32H7", "STM32H743VITx")
    name = "STM32H743VITx_Common_VCAP"
    old = mcu[1]
    mcu[1] = name
    for sub in records(mcu, "symbol"):
        sub[1] = name + sub[1][len(old):]
    # AN4938 connects both pads externally to the same internal LDO rail.
    # Represent the rail with one power source and one parallel terminal.
    parallel = next(p for p in symbol_pins(mcu) if item(p,"number")[1]=="73")
    parallel[1] = S("passive")
    symbols.install_local(mcu)

    symbols.install_local(box_symbol("ICM-42688-P","U",[
        (14,"AP_SDI","input"),(1,"AP_SDO","tri_state"),(13,"AP_SCLK","input"),(12,"AP_CS","input"),
        (2,"RESV","passive"),(3,"RESV","passive"),(10,"RESV","passive"),(11,"RESV","passive"),
    ],[
        (8,"VDD","power_in"),(5,"VDDIO","power_in"),(6,"GND","power_in"),(7,"RESV_GND","passive"),
        (4,"INT1","output"),(9,"INT2_FSYNC_CLKIN","bidirectional"),
    ],25.4))
    symbols.install_local(box_symbol("BMP390","U",[
        (2,"SCK/SCL","input"),(4,"SDI/SDA","bidirectional"),(5,"SDO/SA0","bidirectional"),
        (6,"CSB","input"),(7,"INT","output"),
    ],[(10,"VDD","power_in"),(1,"VDDIO","power_in"),(3,"VSS","power_in"),
        (8,"VSS","power_in"),(9,"VSS","power_in")],20.32))
    symbols.install_local(box_symbol("AP7361C-33FGE-7","U",
        [(8,"IN","power_in"),(5,"EN","input"),(4,"GND","power_in"),(9,"EP","passive")],
        [(1,"OUT","power_out"),(2,"NC","no_connect"),(3,"NC","no_connect"),
         (6,"NC","no_connect"),(7,"NC","no_connect")],25.4))
    symbols.install_local(box_symbol("TPS630701RNMR","U",
        [(12,"VIN","power_in"),(13,"VIN","passive"),(14,"EN","input"),
         (1,"PS_SYNC","input"),(15,"VSEL","input"),(4,"GND","power_in"),(10,"PGND","passive"),
         (11,"L1","passive"),(9,"L2","passive")],
        [(7,"OUT","power_out"),(8,"OUT","passive"),(5,"FB","input"),(6,"FB2","open_collector"),
         (3,"VAUX","power_out"),(2,"PG","open_collector")],25.4))
    symbols.install_local(box_symbol("TPS2553DBVR","U",
        [(1,"IN","power_in"),(3,"EN","input"),(5,"ILIM","passive")],
        [(6,"OUT","power_out"),(4,"FAULT_N","open_collector"),(2,"GND","power_in")],20.32))
    symbols.install_local(box_symbol("ADG7421F","U",[
        (1,"S1","passive"),(2,"S2","passive"),(8,"IN1","input"),
        (7,"IN2","input"),(5,"VDD","power_in"),
    ],[
        (10,"D1","passive"),(9,"D2","passive"),(3,"FF","open_collector"),
        (4,"GND","power_in"),(6,"VSS","power_in"),
    ],25.4))
    symbols.install_local(box_symbol("BAV199S-Q","D",[
        (1,"A1","passive"),(2,"K2","passive"),(3,"K3/A4","passive"),
    ],[
        (6,"K1/A2","passive"),(5,"K4","passive"),(4,"A3","passive"),
    ],20.32))
    symbols.install_local(box_symbol("ESC_SH_6","J",[
        (1,"GND","passive"),(2,"M1","passive"),(3,"M2","passive"),(4,"M3","passive"),
        (5,"M4","passive"),(6,"ESC_TLM","passive"),("MP","ANCHORS","passive"),
    ],[]))
    symbols.install_local(box_symbol("CRSF_GH_4","J",[
        (1,"GND","passive"),(2,"5V_AUX","passive"),(3,"FC_TX","passive"),(4,"FC_RX","passive"),
        ("MP","ANCHORS","passive"),
    ],[]))
    symbols.install_local(box_symbol("GNSS_GH_6","J",[
        (1,"5V_AUX","passive"),(2,"FC_TX","passive"),(3,"FC_RX","passive"),(4,"SCL","passive"),
        (5,"SDA","passive"),(6,"GND","passive"),("MP","ANCHORS","passive"),
    ],[]))

PARTS = {
    "U1": f"{MODEL_LIB}:STM32H743VITx_Common_VCAP",
    "U2": f"{MODEL_LIB}:ICM-42688-P", "U3": f"{MODEL_LIB}:BMP390",
    "U4": "Memory_Flash:W25Q128JVS", "U5": f"{MODEL_LIB}:AP7361C-33FGE-7",
    "U6": "Power_Management:LM66100DCK", "U7": f"{MODEL_LIB}:TPS2553DBVR",
    "U9": f"{MODEL_LIB}:TPS630701RNMR", "U10": f"{MODEL_LIB}:TPS2553DBVR",
    "U11": f"{MODEL_LIB}:TPS2553DBVR", "L1": "Device:L",
    "U8": "Power_Protection:USBLC6-2SC6", "Q1": "Transistor_FET:AO3401A",
    "Q2": "Transistor_FET:2N7002", "J1": "Connector:USB_C_Receptacle_USB2.0_16P",
    "J2": f"{MODEL_LIB}:ESC_SH_6", "J3": f"{MODEL_LIB}:CRSF_GH_4", "J4": f"{MODEL_LIB}:GNSS_GH_6",
    "Y1": "Device:Crystal_GND24", "F1": "Device:Fuse",
    "D1": "Device:LED", "D2": "Device:D_Schottky",
    "Q3": "Transistor_FET:Q_NMOS_GSD", "F2": "Device:Polyfuse",
    "TP16": "Connector:TestPoint", "TP17": "Connector:TestPoint",
    "U20": f"{MODEL_LIB}:ADG7421F", "D20": f"{MODEL_LIB}:BAV199S-Q",
    "D21": "Device:D", "D22": "Device:D",
}

class Schematic:
    def __init__(self, symbols):
        self.symbols = symbols
        self.entries = []
        self.root = uid("root")
        self.flags = 0

    def text(self, content, x, y, size=2.54):
        self.entries.append([S("text"), content, [S("at"), snap(x), snap(y), 0],
                             [S("effects"), [S("font"), [S("size"), size, size]], [S("justify"), S("left")]],
                             [S("uuid"), uid(f"text/{x}/{y}")]])

    def named_pin(self, ident, net, x, y, angle):
        # KiCad angle is the direction in which the text is drawn from its anchor.
        facing = (angle + 180) % 360
        dx, dy = {0:(5.08,0), 90:(0,-5.08), 180:(-5.08,0), 270:(0,5.08)}[facing]
        px, py = round(x + dx, 4), round(y + dy, 4)
        self.entries.append([S("wire"), [S("pts"), [S("xy"), x, y], [S("xy"), px, py]],
                             [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), uid(ident+"/wire")]])
        self.entries.append([S("global_label"), net, [S("shape"), S("passive")], [S("at"), px, py, facing],
                             [S("effects"), [S("font"), [S("size"), 1.016, 1.016]], [S("justify"), S("left" if facing in (0,90) else "right")]],
                             [S("uuid"), uid(ident+"/label")], prop("Intersheetrefs", "${INTERSHEET_REFS}", (px, py, 0), True)])

    def component(self, key, ref, value, footprint, x, y, nets, on_board=True, in_bom=True,
                  title=None):
        x,y = snap(x),snap(y)
        definition = self.symbols.require(key)
        pins = list(symbol_pins(definition))
        names = {item(p, "number")[1] for p in pins}
        missing = set(nets) - names
        if missing:
            raise ValueError(f"{ref} has unrepresented board pads {sorted(missing)}")
        ident = uid("instance/"+ref)
        if title is None:
            title = (x+13, y+1.27) if key.startswith("Device:") else (x, y-6.35)
        tx,ty = title
        self.entries.append([S("symbol"), [S("lib_id"), key], [S("at"), x, y, 0], [S("unit"), 1],
                             [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes" if in_bom else "no")],
                             [S("on_board"), S("yes" if on_board else "no")], [S("dnp"), S("no")],
                             [S("uuid"), ident],
                             prop("Reference", ref, (tx,ty,0), ref.startswith("#")),
                             prop("Value", value, (tx,ty-2.54,0), ref.startswith("#")),
                             prop("Footprint", footprint, (x,y,0), True),
                             *[[S("pin"), n, [S("uuid"), uid(f"instance/{ref}/{n}")]] for n in sorted(names)],
                             [S("instances"), [S("project"), PROJECT, [S("path"), "/"+self.root,
                                                                     [S("reference"), ref], [S("unit"), 1]]]]])
        anchors = {}
        for pin in pins:
            pin_no = item(pin,"number")[1]
            _,px,py,angle = item(pin,"at")
            point = (round(x+px,4),round(y-py,4))
            net = nets.get(pin_no)
            if point in anchors:
                if anchors[point] != net:
                    raise ValueError(f"{ref} stacks conflicting nets at {point}")
                continue
            anchors[point] = net
            if net:
                self.named_pin(f"{ref}/{pin_no}",net,*point,angle)
            else:
                self.entries.append([S("no_connect"), [S("at"), *point], [S("uuid"), uid(f"{ref}/{pin_no}/nc")]])

    def power_flag(self, net, x, y):
        self.flags += 1
        self.component("power:PWR_FLAG",f"#FLG0{self.flags:02}","PWR_FLAG","",
                       x,y,{"1":net},on_board=False,in_bom=False)

def capture():
    layout.place()
    symbols = Symbols()
    local_devices(symbols)
    sch = Schematic(symbols)
    pins = {ref:{} for ref, *_ in layout.components}
    for pad in layout.pad_list:
        if pad["pin"] and pad["net"]:
            pins[pad["ref"]][pad["pin"]] = pad["net"]

    coords = {
        "U1":(75,108), "U2":(170,65), "U3":(240,65), "U4":(307,65), "Y1":(165,110),
        "U5":(157,224), "U6":(104,224), "U7":(53,224), "Q1":(50,265),
        "Q2":(402,105), "U8":(452,73), "J1":(397,65),
        "J2":(522,60), "J3":(522,102), "J4":(522,144),
        "F1":(100,265), "TP16":(44,299), "TP17":(84,299),
        "D1":(487,267), "R22":(437,267), "TP18":(275,377),
        "U9":(655,68), "U10":(658,120), "U11":(658,156), "L1":(755,68),
        "R23":(620,190), "R24":(671,190), "R25":(722,190), "R26":(773,190),
        "Q3":(662,354), "F2":(620,354), "D2":(709,354),
        "R27":(753,350), "R28":(791,350), "TP19":(720,391), "TP20":(768,391),
        **{f"TP{i+21}":(36+i*52,409) for i in range(5)},
        **{f"C{i+21}":(620+(i%4)*46,226+(i//4)*31) for i in range(12)},
    }
    for i in range(1,22):
        coords[f"R{i}"] = (165 + ((i-1)%7)*36, 153+((i-1)//7)*30)
    for i in range(2,21):
        coords[f"C{i}"] = (176 + ((i-2)%7)*38, 260+((i-2)//7)*29)
    for i in range(1,16):
        coords[f"TP{i}"] = (35 + ((i-1)%9)*40, 349+((i-1)//9)*28)
    for i in range(1,5):
        coords[f"H{i}"] = (410 + 35*((i-1)%4), 305)
    coords["U20"] = (40, 450)
    coords["D20"] = (100, 450)
    coords["D21"] = (150, 450)
    coords["D22"] = (190, 450)
    for index, ref in enumerate(("R45","R46","R47","R48","R49","R50","R51","R52","R53","R54","R55","R56","R57","R58")):
        coords[ref] = (250 + (index % 7) * 36, 450 + (index // 7) * 30)
    for index, ref in enumerate(("C45","C46","C47")):
        coords[ref] = (40 + index * 40, 500)
    sch.text("Flight controller and core clock", 22, 20)
    sch.text("SPI sensing and Blackbox", 135, 20)
    sch.text("USB data and vehicle interfaces", 369, 20)
    sch.text("Motor terminations, bus bias and input resistors", 145, 132)
    sch.text("Power input, isolation and off-board reservoir", 20, 200)
    sch.text("Decoupling and clock load capacitors", 165, 238)
    sch.text("Bring-up pads", 22, 332)
    sch.text("Status LED", 408, 250)
    sch.text("Accessory regulation and port current limits", 600, 32, 2.5)
    sch.text("External 5 V buzzer", 601, 324)
    sch.text("Board mounting", 408, 287)
    sch.text("C1 is fitted off board between the reservoir pads.", 21, 317, 1.6)
    sch.text("U1 VCAP pads share one internal-regulator rail. See ST AN4938.", 19, 193, 1.6)

    for ref,value,fp,*_ in layout.components:
        key = PARTS.get(ref)
        if key is None:
            key = {"R":"Device:R","C":"Device:C","T":"Connector:TestPoint","H":"Mechanical:MountingHole"}[ref[0]]
        title = None
        if ref=="U1":
            title = (75,27.5)
        if ref == "J1":
            title = (397,37)
        if ref in ("U2", "U3", "U4", "U7", "U9", "U10", "U11", "J2", "J3", "J4"):
            cx,cy=coords[ref]
            title=(cx,cy-15.24)
        if ref in ("Y1", "U5", "U6", "U8", "Q1", "Q2"):
            cx,cy=coords[ref]
            title=(cx,cy-11.43)
        sch.component(key,ref,value,layout.LIB[fp],*coords[ref],pins[ref],in_bom=not ref.startswith(("H","TP")),title=title)
    sch.component("Device:C_Polarized","C1","330 uF / 10 V off-board","",135,299,
                  {"1":"V5_CORE","2":"GND"},on_board=False)
    for at,net in enumerate(("GND","V5_IN","V5_AUX","USB_VBUS","VDDA","IMU_3V3")):
        sch.power_flag(net,430+(at%3)*40,202+(at//3)*24)

    dump(ROOT/(PROJECT+".kicad_sch"),[S("kicad_sch"),[S("version"),20250610],
         [S("generator"),"eeschema"],[S("uuid"),sch.root],[S("paper"),"A1"],
         [S("title_block"),[S("title"),"Quad-FC Rev B | core, sensing and vehicle interfaces"],[S("rev"),"B"]],
         [S("lib_symbols"),*symbols.flat.values()],*sch.entries])
    dump(ROOT/(MODEL_LIB+".kicad_sym"),[S("kicad_symbol_lib"),[S("version"),20231120],
         [S("generator"),"kicad_symbol_editor"],*symbols.local.values()])
    used_libraries = sorted({key.split(":")[0] for key in symbols.flat} - {MODEL_LIB})
    entries = ['(sym_lib_table', '  (version 7)',
               f'  (lib (name "{MODEL_LIB}")(type "KiCad")(uri "${{KIPRJMOD}}/{MODEL_LIB}.kicad_sym")(options "")(descr "Rev B exact pin maps"))']
    entries.extend(f'  (lib (name "{name}")(type "KiCad")(uri "${{KICAD10_SYMBOL_DIR}}/{name}.kicad_sym")(options "")(descr ""))'
                   for name in used_libraries)
    (ROOT/"sym-lib-table").write_text("\n".join([*entries, ")\n"]))


if __name__ == "__main__":
    capture()
