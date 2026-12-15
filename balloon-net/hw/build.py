"""Build the L1 flight board end to end, from hw/board_spec.py to fab files.

    python3 hw/build.py            # L1 flight board, ~3 min; needs KiCad 10 (its bundled Python + kicad-cli) and numpy
    python3 hw/build.py S1         # S1 Iridium power board (hw/sat_spec.py) -> hw/out-s1/, hw/fab-s1/

Steps: spec -> place (pcbnew) -> extract -> route (route_grid.py, fixed PYTHONHASHSEED) -> apply -> DRC gate
-> Gerbers/drill zip, JLC BOM + CPL, top/bottom renders, cost table (hw/COST.md).
Outputs: hw/out/balloon-net-L1.kicad_pcb (+ .kicad_pro), hw/fab/*.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = (sys.argv[1] if len(sys.argv) > 1 else "L1").upper()
SPEC = {"L1": "board_spec.py", "S1": "sat_spec.py"}[BOARD]
OUT = os.path.join(HERE, "out" if BOARD == "L1" else "out-" + BOARD.lower())
FAB = os.path.join(HERE, "fab" if BOARD == "L1" else "fab-" + BOARD.lower())
NAME = "balloon-net-" + BOARD
PCB = os.path.join(OUT, NAME + ".kicad_pcb")
APP = next(a for a in (os.path.expanduser("~/Applications/KiCad.app"), "/Applications/KiCad.app") if os.path.exists(a))
CLI = os.path.join(APP, "Contents/MacOS/kicad-cli")
KPY = glob.glob(os.path.join(APP, "Contents/Frameworks/Python.framework/Versions/*/bin/python3"))[0]
ENV = dict(os.environ, KICAD_FPLIB=os.path.join(APP, "Contents/SharedSupport/footprints"),
           ROUTE_MAX_EXPAND=os.environ.get("ROUTE_MAX_EXPAND", "3000000"), BOARD=BOARD)


def run(cmd, quiet=False):
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    out = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "wxApp" not in l and "nets done" not in l)
    if r.returncode:
        sys.exit("FAILED: %s\n%s" % (" ".join(cmd), out))
    if not quiet and out.strip():
        print(out.strip())


def main():
    py = sys.executable
    run([py, os.path.join(HERE, SPEC)])
    run([KPY, os.path.join(HERE, "pcb.py"), "place"])
    run([KPY, os.path.join(HERE, "pcb.py"), "extract"])
    # The router walks Python sets, so its net order follows PYTHONHASHSEED. Pin it for a
    # reproducible board, and try the next seed if one leaves anything unrouted.
    for seed in range(8):
        ENV["PYTHONHASHSEED"] = str(seed)
        r = subprocess.run([py, os.path.join(HERE, "route_grid.py"), OUT], capture_output=True, text=True, env=ENV)
        last = [l for l in r.stdout.splitlines() if l.startswith("routed in")]
        print(f"route (PYTHONHASHSEED={seed}):", last[-1] if last else r.stderr[-300:])
        if r.returncode == 0:
            break
    else:
        sys.exit("router left nets unrouted for every seed tried")
    ENV.pop("PYTHONHASHSEED")
    run([KPY, os.path.join(HERE, "pcb.py"), "apply"])
    drc = os.path.join(OUT, "drc.json")
    run([CLI, "pcb", "drc", "--format", "json", "--severity-all", "--refill-zones", "--save-board", "-o", drc, PCB], quiet=True)
    d = json.load(open(drc))
    errs = [v for v in d["violations"] if v["severity"] == "error"]
    warns = [v for v in d["violations"] if v["severity"] == "warning"]
    print(f"DRC: {len(errs)} errors, {len(warns)} warnings, {len(d['unconnected_items'])} unconnected")
    if errs or d["unconnected_items"]:
        sys.exit("DRC gate failed; see hw/out/drc.json")
    os.makedirs(FAB, exist_ok=True)
    g = os.path.join(OUT, "gerbers")
    shutil.rmtree(g, ignore_errors=True)
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"
    run([CLI, "pcb", "export", "gerbers", "--no-x2", "--no-netlist", "--subtract-soldermask", "-l", layers, "-o", g + "/", PCB], quiet=True)
    run([CLI, "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--excellon-units", "mm",
         "--excellon-zeros-format", "decimal", "-o", g + "/", PCB], quiet=True)
    with zipfile.ZipFile(os.path.join(FAB, NAME + "_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(g)):
            z.write(os.path.join(g, f), f)
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    bom_parts = [p for p in nl["parts"] if p["bom"]]
    pos = os.path.join(OUT, "pos.csv")
    run([CLI, "pcb", "export", "pos", "--side", "front", "--format", "csv", "--units", "mm", "--exclude-dnp", "-o", pos, PCB], quiet=True)
    refs = {p["ref"] for p in bom_parts}
    rows = [[r["Ref"], f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm", "Top", f"{float(r['Rot']):g}"]
            for r in csv.DictReader(open(pos)) if r["Ref"] in refs]
    missing = refs - {r[0] for r in rows}
    if missing:
        sys.exit(f"CPL is missing {sorted(missing)}")
    with open(os.path.join(FAB, "cpl_jlc.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(sorted(rows))
    groups = {}
    for p in bom_parts:
        groups.setdefault((p["value"], p["fp"].split(":")[1], p["mpn"], p["lcsc"], p["mfr"]), []).append(p["ref"])
    with open(os.path.join(FAB, "bom_jlc.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer", "MPN"])
        for (val, fp, mpn, lcsc, mfr), rs in sorted(groups.items()):
            w.writerow([val, ",".join(sorted(rs)), fp, lcsc, mfr, mpn])
    for side in ("top", "bottom"):
        run([CLI, "pcb", "render", "--side", side, "--width", "1600", "--height", "1200", "--quality", "high",
             "--background", "opaque", "-o", os.path.join(FAB, f"render_{side}.png"), PCB], quiet=True)
    run([py, os.path.join(HERE, "cost.py")])
    print("fab files:", ", ".join(sorted(os.listdir(FAB))))
    print("JLC: rotation of SOT-23, SOT-23-5, SOD-123, SMA and WSON parts often differs from JLC's library; "
          "check the placement preview before paying.")


if __name__ == "__main__":
    main()
