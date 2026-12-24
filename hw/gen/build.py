"""Regenerate a board's KiCad project from its Python netlist.

    python3 hw/gen/build.py --board c [--out DIR] [--stage sch|pcb|route|silk|all] [--router freerouting|own]

Stages: sch writes the schematic and runs ERC; pcb places parts and fans out planes (KiCad Python);
route autoroutes with Freerouting and merges the result. Output defaults to hw/board-<id>/cad.
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import schematic  # noqa: E402

APP = Path("/Volumes/KiCad/KiCad/KiCad.app/Contents")
KICAD_CLI = APP / "MacOS/kicad-cli"
KICAD_PY = APP / "Frameworks/Python.framework/Versions/Current/bin/python3"
FREEROUTING = Path.home() / "100xDevs/flight-computer/tools/freerouting-2.6.0/freerouting-cli"


def netlist_json(mod, uuids, root):
    parts = []
    for p in mod.PARTS:
        q = {k: p[k] for k in ("ref", "value", "fp", "place", "lcsc", "mpn", "mfr", "bom")}
        q["uuid"] = uuids[p["ref"]]
        parts.append(q)
    return {"root": root, "board": mod.BOARD, "parts": parts, "power_nets": mod.POWER_NETS,
            "plane_nets": mod.PLANE_NETS, "near": getattr(mod, "NEAR", {}), "place_first": getattr(mod, "PLACE_FIRST", []),
            "rail_nets": getattr(mod, "RAIL_NETS", []), "pours_after": getattr(mod, "POURS_AFTER", {})}


def local_footprints(out):
    """Bare solder pads with a courtyard of pad + 0.2 mm and no silk box (they hold no part)."""
    from sexp import loads, dumps, Sym
    lib = out / "QFC.pretty"
    lib.mkdir(exist_ok=True)
    for size in ("1.0x1.0", "2.0x2.0"):
        src = APP / ("SharedSupport/footprints/TestPoint.pretty/TestPoint_Pad_%smm.kicad_mod" % size)
        fp = loads(src.read_text())
        name = "Pad_%smm" % size
        fp[1] = name
        keep = []
        for x in fp:
            if isinstance(x, list) and x and x[0] in ("fp_line", "fp_rect", "fp_circle"):
                lay = [y for y in x if isinstance(y, list) and y and y[0] == "layer"]
                if lay and lay[0][1] in ("F.SilkS", "F.CrtYd"):
                    continue
            if isinstance(x, list) and x and x[0] == "property" and x[1] == "Reference":
                for y in x:
                    if isinstance(y, list) and y and y[0] == "layer":
                        y[1] = "F.Fab"
            keep.append(x)
        h = float(size.split("x")[0]) / 2 + 0.2
        keep.append([Sym("fp_rect"), [Sym("start"), -h, -h], [Sym("end"), h, h],
                     [Sym("stroke"), [Sym("width"), 0.05], [Sym("type"), Sym("solid")]],
                     [Sym("fill"), Sym("no")], [Sym("layer"), "F.CrtYd"]])
        (lib / (name + ".kicad_mod")).write_text(dumps(keep) + "\n")
    (lib / "Bosch_LGA-10_2x2mm_P0.5mm_BMP581.kicad_mod").write_text(bmp581_footprint())
    (out / "fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "QFC")(type "KiCad")'
                                     '(uri "${KIPRJMOD}/QFC.pretty")(options "")(descr "generated pads"))\n)\n')


def bmp581_footprint():
    """Bosch BMP581, LGA-10 2.0 x 2.0 mm, from BST-BMP581-DS004-13 section 8 (Fig. 30 pad positions, Fig. 32
    land pattern = package pad + 25 um per side). Top view, pin 1 top-left, counter-clockwise. Bosch asks for no
    vias or traces under the sensor and no solder mask under it: a 2.2 mm mask opening, no copper pour or vias
    inside the body, and no tracks or vias in the centre between the pads."""
    c, r = 0.7625, 0.5
    side, row = (0.325, 0.30), (0.30, 0.325)          # (x, y) mm
    pads = {"1": (-c, -0.25, side), "2": (-c, 0.25, side), "3": (-r, c, row), "4": (0, c, row), "5": (r, c, row),
            "6": (c, 0.25, side), "7": (c, -0.25, side), "8": (r, -c, row), "9": (0, -c, row), "10": (-r, -c, row)}

    def rect(layer, h, width=0.05, fill="no"):
        return ('  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (fill %s) '
                '(layer "%s"))\n' % (-h, -h, h, h, width, fill, layer))

    def keepout(h, tracks, vias):
        pts = " ".join("(xy %.3f %.3f)" % p for p in ((-h, -h), (h, -h), (h, h), (-h, h)))
        return ('  (zone (layers "F.Cu") (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n'
                '    (keepout (tracks %s) (vias %s) (pads allowed) (copperpour not_allowed) (footprints allowed))\n'
                '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) (polygon (pts %s)))\n'
                % (tracks, vias, pts))

    t = ['(footprint "Bosch_LGA-10_2x2mm_P0.5mm_BMP581"\n  (version 20260206)\n  (generator "qfc-gen")\n'
         '  (layer "F.Cu")\n  (descr "Bosch BMP581 LGA-10 2x2 mm, land pattern per BST-BMP581-DS004-13 Fig. 32")\n'
         '  (property "Reference" "REF**" (at 0 -1.8 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))\n'
         '  (property "Value" "BMP581" (at 0 1.8 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))\n'
         '  (attr smd allow_soldermask_bridges)\n']
    t.append(rect("F.Fab", 1.0, 0.1))
    t.append('  (fp_circle (center -0.75 -0.75) (end -0.65 -0.75) (stroke (width 0.05) (type solid)) (fill yes) '
             '(layer "F.Fab"))\n')
    t.append(rect("F.Mask", 1.05, 0.0, "yes"))          # one opening, body + 50 um: no mask under the sensor
    # (the shared opening is intended, so this footprint alone allows mask bridges between its pads)
    t.append(rect("F.CrtYd", 1.3))
    for n, (x, y, (w, h)) in pads.items():
        t.append('  (pad "%s" smd roundrect (at %.4f %.4f) (size %.3f %.3f) (layers "F.Cu" "F.Mask" "F.Paste") '
                 '(roundrect_rratio 0.1))\n' % (n, x, y, w, h))
    t.append(keepout(1.15, "allowed", "not_allowed"))   # body and its mask opening: no pour, no vias
    t.append(keepout(0.5, "not_allowed", "not_allowed"))  # centre between the pads: nothing
    t.append(")\n")
    return "".join(t)


def write_bom_and_parity(mod, board_id):
    """parts.csv (one line per value+footprint) and the model-parity spec, both from the netlist."""
    import csv
    import datetime
    bdir = ROOT / ("hw/board-%s/bom" % board_id)
    bdir.mkdir(parents=True, exist_ok=True)
    rows = {}
    for p in mod.PARTS:
        if not p["bom"]:
            continue
        key = (p["value"], p["fp"].split(":")[1])
        r = rows.setdefault(key, {"value": key[0], "footprint": key[1], "refs": [], "mpn": p["mpn"],
                                  "manufacturer": p["mfr"], "lcsc": p["lcsc"], "jlc_class": p["jlc"],
                                  "stock_seen": p["stock"], "stock_checked": "2026-12-11 jlcpcb.com" if p["lcsc"] else "",
                                  "critical": "yes" if p["critical"] else "no",
                                  "second_source": "" if (not p["alt"] or p["alt"].lower().startswith("none")) else p["alt"],
                                  "alt_note": p["alt"], "note": p["note"]})
        if r["mpn"] != p["mpn"] or r["lcsc"] != p["lcsc"]:
            raise SystemExit("BOM line %s mixes parts: %s / %s" % (key, r["mpn"], p["mpn"]))
        r["refs"].append(p["ref"])
    cols = ["value", "footprint", "qty", "refs", "mpn", "manufacturer", "lcsc", "jlc_class", "stock_seen",
            "stock_checked", "critical", "second_source", "alt_note", "note"]
    with open(bdir / "parts.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in sorted(rows.values(), key=lambda r: r["refs"][0]):
            w.writerow(dict(r, qty=len(r["refs"]), refs=" ".join(r["refs"])))
    (ROOT / ("loop/model_parity_board-%s.json" % board_id)).write_text(json.dumps(mod.MODEL_PARITY, indent=2) + "\n")


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True, choices=["c"])
    ap.add_argument("--out")
    ap.add_argument("--stage", default="all", choices=["sch", "pcb", "route", "silk", "all"])
    ap.add_argument("--passes", type=int, default=30)
    ap.add_argument("--router", default="freerouting", choices=["freerouting", "own"],
                    help="own: route_grid.py (grid A* with rip-up, class widths kept), see its docstring")
    a = ap.parse_args()
    mod = importlib.import_module("board_" + a.board)
    project = mod.BOARD["name"]
    out = Path(a.out).resolve() if a.out else ROOT / ("hw/board-%s/cad" % a.board)
    out.mkdir(parents=True, exist_ok=True)
    if a.stage in ("sch", "all", "pcb"):
        local_footprints(out)
        write_bom_and_parity(mod, a.board)
        root, uuids = schematic.write(mod, out, project)
        (out / "netlist.json").write_text(json.dumps(netlist_json(mod, uuids, root), indent=1))
        r = run([KICAD_CLI, "sch", "erc", "--severity-error", "--format", "json", "-o", out / "erc.json",
                 out / (project + ".kicad_sch")], capture_output=True, text=True)
        erc = json.load(open(out / "erc.json"))
        errs = [v for s in erc.get("sheets", []) for v in s.get("violations", [])]
        print("ERC errors:", len(errs))
        for v in errs[:25]:
            print("  ", v.get("type"), "|", v.get("description"), "|", [i.get("description") for i in v.get("items", [])][:2])
        if errs:
            sys.exit(1)
        run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out / "netlist.xml",
             out / (project + ".kicad_sch")], capture_output=True)
    if a.stage in ("pcb", "all"):
        env = dict(os.environ, KICAD_FPLIB=str(APP / "SharedSupport/footprints"))
        r = run([KICAD_PY, HERE / "pcb_build.py", "place", out, project], env=env)
        if r.returncode:
            sys.exit(r.returncode)
    if a.stage in ("route", "all") and a.router == "own":
        env = dict(os.environ, KICAD_FPLIB=str(APP / "SharedSupport/footprints"))
        for cmd in ([KICAD_PY, HERE / "pcb_build.py", "extract", out, project],
                    [sys.executable, HERE / "route_grid.py", out],
                    [KICAD_PY, HERE / "pcb_build.py", "apply", out, project]):
            r = run(cmd, env=env)
            if r.returncode:
                sys.exit(r.returncode)
    if a.stage in ("route", "all") and a.router == "freerouting":
        env = dict(os.environ, KICAD_FPLIB=str(APP / "SharedSupport/footprints"))
        r = run([KICAD_PY, HERE / "pcb_build.py", "dsn", out, project], env=env)
        if r.returncode:
            sys.exit(r.returncode)
        with open(out / "freerouting.log", "w") as log:
            r = run([FREEROUTING, "-de", out / "board.dsn", "-do", out / "board.ses", "-mp", a.passes, "-mt", 6, "--router.automatic_neckdown=false"],
                    stdout=log, stderr=subprocess.STDOUT, cwd=out)
        if not (out / "board.ses").exists():
            print("Freerouting wrote no session; see", out / "freerouting.log")
            sys.exit(1)
        r = run([KICAD_PY, HERE / "pcb_build.py", "merge", out, project], env=env)
        if r.returncode:
            sys.exit(r.returncode)
    if a.stage in ("route", "silk", "all"):
        env = dict(os.environ, KICAD_FPLIB=str(APP / "SharedSupport/footprints"))
        (out / "silk.json").write_text(json.dumps(getattr(mod, "SILK", {"labels": {}, "title": ""}), indent=1))
        r = run([KICAD_PY, HERE / "pcb_build.py", "silk", out, project], env=env)
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
