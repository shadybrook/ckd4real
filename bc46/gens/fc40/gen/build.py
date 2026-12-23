"""Regenerate a board's KiCad project from its Python netlist.

    python3 bc46/gen/build.py [--out DIR] [--stage sch|pcb|route|silk|all] [--router freerouting|own]

Stages: sch writes the schematic and runs ERC; pcb places parts and fans out planes (KiCad Python);
route autoroutes with Freerouting and merges the result. Output defaults to bc46/cad.
BC46 copy of Board C's hw/gen/build.py: same stages, BC46 paths, footprints from footprints_bc46.py.
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # bc46/
sys.path.insert(0, str(HERE))
import schematic  # noqa: E402
import footprints_bc46  # noqa: E402

APP = next((a for a in (Path.home() / "Applications/KiCad.app/Contents", Path("/Applications/KiCad.app/Contents"),
                         Path("/Volumes/KiCad/KiCad/KiCad.app/Contents")) if a.exists()), None)
if APP is None:
    raise SystemExit("KiCad 10 not found in ~/Applications, /Applications or the mounted disk image")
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
            "plane_nets": mod.PLANE_NETS, "near": getattr(mod, "NEAR", {}), "place_first": getattr(mod, "PLACE_FIRST", []), "same_side": getattr(mod, "SAME_SIDE", []), "local_limit": getattr(mod, "LOCAL_LIMIT", {}),
            "rail_nets": getattr(mod, "RAIL_NETS", []), "pours_after": getattr(mod, "POURS_AFTER", {}),
            "copper_layers": getattr(mod, "COPPER_LAYERS", 4), "power_keepout": getattr(mod, "POWER_KEEPOUT", []),
            "power_zones": getattr(mod, "POWER_ZONES", []), "via_fields": getattr(mod, "VIA_FIELDS", []),
            "outer_rules": getattr(mod, "OUTER_RULES", None), "rail_pours": getattr(mod, "RAIL_POURS", None),
            "qfn_escape": getattr(mod, "QFN_ESCAPE", None),
            "signal_via": getattr(mod, "SIGNAL_VIA", None),
            "escape_pads": getattr(mod, "ESCAPE_PADS", None)}


def local_footprints(out):
    """Generated footprints (pads, SiZ340DT, TCXO, BPF, antenna, BMP581) in out/BC46.pretty."""
    return footprints_bc46.write_all(out)


def write_bom_and_parity(mod):
    """parts.csv (one line per value+footprint) and the model-parity spec, both from the netlist."""
    import csv
    import datetime
    bdir = ROOT / "bom"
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
    (ROOT / "loop/model_parity.json").write_text(json.dumps(mod.MODEL_PARITY, indent=2) + "\n")


def check_net_parity(mod, xml_path):
    """Every pin's net in KiCad's exported netlist must equal the Python netlist: catches symbols whose
    labels touch (merged nets), pins the generator missed, and by_name lookups that matched nothing."""
    import xml.etree.ElementTree as ET
    root = ET.parse(xml_path).getroot()
    pin_names = {}
    for lp in root.iter("libpart"):
        key = lp.get("lib") + ":" + lp.get("part")
        pin_names[key] = {p.get("num"): p.get("name") for p in lp.iter("pin")}
    comp_lib = {c.get("ref"): c.find("libsource").get("lib") + ":" + c.find("libsource").get("part")
                for c in root.iter("comp")}
    got = {}
    for net in root.iter("net"):
        name = net.get("name").lstrip("/")
        for node in net.iter("node"):
            got[(node.get("ref"), node.get("pin"))] = None if name.startswith("unconnected-") else name
    errors = []
    for p in mod.PARTS:
        if p["ref"] not in comp_lib:
            if p["nets"]:
                errors.append("%s missing from the KiCad netlist" % p["ref"])
            continue
        want = {k: v for k, v in p["nets"].items() if k != "by_name"}
        names = pin_names.get(comp_lib[p["ref"]], {})
        for num, name in names.items():
            if "by_name" in p["nets"]:
                want[num] = p["nets"]["by_name"].get(name)
            want.setdefault(num, None)
        for num, net in want.items():
            have = got.get((p["ref"], num), "<absent>")
            if have != net and not (net is None and have == "<absent>"):
                errors.append("%s pin %s: netlist %s, KiCad %s" % (p["ref"], num, net, have))
    singles = {}
    for (ref, num), net in got.items():
        if net:
            singles.setdefault(net, []).append(ref)
    for net, refs in sorted(singles.items()):
        if len(refs) < 2:
            errors.append("net %s has one pin only (%s)" % (net, refs[0]))
    return errors


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--stage", default="all", choices=["sch", "pcb", "route", "silk", "all"])
    ap.add_argument("--passes", type=int, default=30)
    ap.add_argument("--router", default="freerouting", choices=["freerouting", "own"],
                    help="own: route_grid.py (grid A* with rip-up, class widths kept), see its docstring")
    a = ap.parse_args()
    mod = importlib.import_module("bc46")
    project = mod.BOARD["name"]
    out = Path(a.out).resolve() if a.out else ROOT / "cad"
    out.mkdir(parents=True, exist_ok=True)
    if a.stage in ("sch", "all", "pcb"):
        local_footprints(out)
        write_bom_and_parity(mod)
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
        errs = check_net_parity(mod, out / "netlist.xml")
        print("Net parity errors:", len(errs))
        for e in errs[:40]:
            print("  ", e)
        if errs:
            sys.exit(1)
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
