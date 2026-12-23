"""Write a KiCad 10 schematic from a board netlist module (BC46 copy of hw/gen/schematic.py; bc46/gen/bc46.py).

Each symbol pin gets a short wire and a global label carrying its net, so the netlist is exact and
reviewable; unused pins get a no-connect flag. Pattern follows cad/capture_schematic.py (Rev B),
rewritten on hw/gen/sexp.py so it needs no third-party package.
"""
import copy
import uuid
from pathlib import Path

from sexp import Sym as S, loads, dumps, find, first

KICAD_SYMBOLS = next(p for p in (Path.home() / "Applications/KiCad.app/Contents/SharedSupport/symbols", Path("/Applications/KiCad.app/Contents/SharedSupport/symbols"), Path("/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/symbols")) if p.exists())
LOCAL_LIB = "BC46"


def snap(v):
    return round(round(v / 1.27) * 1.27, 4)


class Symbols:
    def __init__(self, local_defs):
        self.libs = {}
        self.flat = {}
        self.local = {name: box_symbol(name, *spec) for name, spec in local_defs.items()}

    def _stock(self, lib, name):
        if lib not in self.libs:
            self.libs[lib] = {d[1]: d for d in find(loads((KICAD_SYMBOLS / (lib + ".kicad_sym")).read_text()), "symbol")}
        d = copy.deepcopy(self.libs[lib][name])
        ext = first(d, "extends")
        if ext is None:
            return d
        base = self._stock(lib, ext[1])
        root = base[1]
        base[1] = name
        for sub in find(base, "symbol"):
            sub[1] = name + sub[1][len(root):]
        for prop in find(d, "property"):
            base = [x for x in base if not (isinstance(x, list) and x and x[0] == "property" and x[1] == prop[1])]
            base.append(prop)
        return base

    def require(self, key):
        if key not in self.flat:
            lib, name = key.split(":")
            d = copy.deepcopy(self.local[name]) if lib == LOCAL_LIB else self._stock(lib, name)
            d[1] = key
            self.flat[key] = d
        return self.flat[key]


def pins_of(defn):
    for sub in find(defn, "symbol"):
        for p in find(sub, "pin"):
            yield p


def prop(name, value, at, hidden=False):
    eff = [S("effects"), [S("font"), [S("size"), 1.27, 1.27]]]
    if hidden:
        eff.append([S("hide"), S("yes")])
    return [S("property"), name, value, [S("at"), *at], eff]


def box_symbol(name, ref, left, right, width=20.32):
    ymax = max(len(left), len(right), 1) * 1.27
    body = [S("rectangle"), [S("start"), -width / 2, ymax], [S("end"), width / 2, -ymax],
            [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]
    pins = []
    eff = [S("effects"), [S("font"), [S("size"), 1.016, 1.016]]]
    for side, entries in enumerate((left, right)):
        for i, (num, label, typ) in enumerate(entries):
            x = (1 if side else -1) * (width / 2 + 2.54)
            y = round(ymax - 1.27 - i * 2.54, 4)
            pins.append([S("pin"), S(typ), S("line"), [S("at"), x, y, 180 if side else 0], [S("length"), 2.54],
                         [S("name"), label, eff], [S("number"), str(num), eff]])
    return [S("symbol"), name, [S("pin_names"), [S("offset"), 0.508]], [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
            prop("Reference", ref, (0, ymax + 2.54, 0)), prop("Value", name, (0, ymax + 5.08, 0)),
            [S("symbol"), name + "_0_1", body], [S("symbol"), name + "_1_1", *pins]]


class Schematic:
    def __init__(self, project, ns):
        self.project = project
        self.ns = ns
        self.root = self.uid("root")
        self.entries = []
        self.flags = 0

    def uid(self, key):
        return str(uuid.uuid5(self.ns, key))

    def label(self, ident, net, x, y, angle):
        facing = (angle + 180) % 360
        dx, dy = {0: (2.54, 0), 90: (0, -2.54), 180: (-2.54, 0), 270: (0, 2.54)}[facing]
        px, py = round(x + dx, 4), round(y + dy, 4)
        self.entries.append([S("wire"), [S("pts"), [S("xy"), x, y], [S("xy"), px, py]],
                             [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), self.uid(ident + "/w")]])
        self.entries.append([S("global_label"), net, [S("shape"), S("passive")], [S("at"), px, py, facing],
                             [S("effects"), [S("font"), [S("size"), 1.016, 1.016]],
                              [S("justify"), S("left" if facing in (0, 90) else "right")]],
                             [S("uuid"), self.uid(ident + "/l")],
                             prop("Intersheetrefs", "${INTERSHEET_REFS}", (px, py, 0), True)])

    def component(self, symbols, key, ref, value, footprint, x, y, nets, by_name=None, in_bom=True,
                  on_board=True, fields=()):
        x, y = snap(x), snap(y)
        defn = symbols.require(key)
        pins = list(pins_of(defn))
        numbers = {first(p, "number")[1] for p in pins}
        if by_name:
            for p in pins:
                name = first(p, "name")[1]
                if name in by_name:
                    nets[first(p, "number")[1]] = by_name[name]
        unknown = set(nets) - numbers
        if unknown:
            raise ValueError("%s: pins %s are not on symbol %s" % (ref, sorted(unknown), key))
        ident = self.uid("sym/" + ref)
        hide = ref.startswith("#")
        self.entries.append([S("symbol"), [S("lib_id"), key], [S("at"), x, y, 0], [S("unit"), 1],
                             [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes" if in_bom else "no")],
                             [S("on_board"), S("yes" if on_board else "no")], [S("dnp"), S("no")],
                             [S("uuid"), ident],
                             prop("Reference", ref, (x, y - 3.81, 0), hide),
                             prop("Value", value, (x, y + 3.81, 0), hide),
                             prop("Footprint", footprint, (x, y, 0), True),
                             *[prop(k, v, (x, y, 0), True) for k, v in fields],
                             *[[S("pin"), n, [S("uuid"), self.uid("pin/%s/%s" % (ref, n))]] for n in sorted(numbers)],
                             [S("instances"), [S("project"), self.project,
                                               [S("path"), "/" + self.root, [S("reference"), ref], [S("unit"), 1]]]]])
        seen = {}
        for p in pins:
            num = first(p, "number")[1]
            _, px, py, ang = first(p, "at")
            pt = (round(x + px, 4), round(y - py, 4))
            net = nets.get(num)
            if pt in seen:
                if seen[pt] != net:
                    raise ValueError("%s: stacked pins at %s carry different nets %s / %s" % (ref, pt, seen[pt], net))
                continue
            seen[pt] = net
            if net:
                self.label("%s/%s" % (ref, num), net, pt[0], pt[1], ang)
            else:
                self.entries.append([S("no_connect"), [S("at"), *pt], [S("uuid"), self.uid("nc/%s/%s" % (ref, num))]])
        return ident

    def power_flag(self, symbols, net, x, y):
        self.flags += 1
        self.component(symbols, "power:PWR_FLAG", "#FLG%02d" % self.flags, "PWR_FLAG", "", x, y, {"1": net},
                       in_bom=False, on_board=False)


def write(mod, outdir, project):
    ns = uuid.UUID("6f1c2d4e-9b8a-4c3d-a1e2-0c0ffee0c0de")
    symbols = Symbols(mod.LOCAL_SYMBOLS)
    sch = Schematic(project, ns)
    uuids = {}
    # A0 sheet (1189 x 841). Big symbols in rows sized to the tallest symbol in the row, so no two
    # symbols' pins or labels can touch (a touch would merge nets; build.py's net parity check catches it).
    big = [p for p in mod.PARTS if p["ref"].rstrip("0123456789") in ("U", "J", "Q", "FL", "AE", "Y")
           and not p["ref"].startswith("H")]
    small = [p for p in mod.PARTS if p not in big]
    cols, col_w = 12, 92.0
    y = 40.0
    for r in range(0, len(big), cols):
        row = big[r:r + cols]
        hs = [symbol_half_height(symbols, p) for p in row]
        y += max(hs) + 12
        for i, p in enumerate(row):
            uuids[p["ref"]] = place(sch, symbols, p, 40 + i * col_w, y)
        y += max(hs) + 12
    y += 20
    per_row = 40
    for i, p in enumerate(small):                     # passives and pads: dense grid
        uuids[p["ref"]] = place(sch, symbols, p, 25 + (i % per_row) * 28.0, y + (i // per_row) * 25.4)
    y += (len(small) // per_row + 1) * 25.4 + 10
    for i, net in enumerate(getattr(mod, "PWR_FLAG_NETS", ("GND", "VBAT", "V5", "LDO_IN", "VBUS"))):
        sch.power_flag(symbols, net, 30 + i * 22.86, y)
    if y > 820:
        raise SystemExit("schematic does not fit on A0: last row at y = %.0f mm" % y)
    doc = [S("kicad_sch"), [S("version"), 20250610], [S("generator"), "eeschema"], [S("generator_version"), "10.0"],
           [S("uuid"), sch.root], [S("paper"), "A0"],
           [S("title_block"), [S("title"), mod.BOARD.get("title", project)], [S("rev"), mod.BOARD.get("rev", "")],
            [S("comment"), 1, "Generated by bc46/gen/build.py from bc46/gen/bc46.py. Do not edit by hand."]],
           [S("lib_symbols"), *symbols.flat.values()], *sch.entries,
           [S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]]
    (outdir / (project + ".kicad_sch")).write_text(dumps(doc) + "\n")
    lib = [S("kicad_symbol_lib"), [S("version"), 20241209], [S("generator"), "kicad_symbol_editor"], *symbols.local.values()]
    (outdir / (LOCAL_LIB + ".kicad_sym")).write_text(dumps(lib) + "\n")
    used = sorted({k.split(":")[0] for k in symbols.flat} - {LOCAL_LIB})
    rows = ['(sym_lib_table', '  (version 7)',
            '  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")(options "")(descr "generated"))' % (LOCAL_LIB, LOCAL_LIB)]
    rows += ['  (lib (name "%s")(type "KiCad")(uri "${KICAD10_SYMBOL_DIR}/%s.kicad_sym")(options "")(descr ""))' % (n, n) for n in used]
    (outdir / "sym-lib-table").write_text("\n".join(rows + [")"]) + "\n")
    return sch.root, uuids


def symbol_half_height(symbols, p):
    d = symbols.require(p["sym"].replace("QFC:", LOCAL_LIB + ":"))
    ys = [abs(first(q, "at")[2]) for q in pins_of(d)]
    return max(ys + [5.0]) + 5.0


def place(sch, symbols, p, x, y):
    nets = {k: v for k, v in p["nets"].items() if k != "by_name"}
    by_name = p["nets"].get("by_name")
    fields = [("LCSC", p["lcsc"]), ("MPN", p["mpn"]), ("Manufacturer", p["mfr"])] if p["bom"] else []
    sym = p["sym"]
    return sch.component(symbols, sym, p["ref"], p["value"], p["fp"], x, y, nets, by_name,
                         in_bom=p["bom"], fields=fields)
