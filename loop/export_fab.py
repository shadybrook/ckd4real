#!/usr/bin/env python3
"""Export a board's JLCPCB fabrication + assembly package and prove it regenerates byte-for-byte.

    python3 loop/export_fab.py --board c                 # write hw/board-c/fab/
    python3 loop/export_fab.py --board c --verify        # re-export to a temp dir, compare hashes
    python3 loop/export_fab.py --board c --verify-clone  # same, from a fresh git clone of HEAD

Order files (hashed in manifest.sha256, must reproduce):
    QFC-C_gerbers.zip   copper x4, mask, paste, silk, Edge.Cuts, PTH + NPTH Excellon drill
    bom_jlc.csv         Comment, Designator, Footprint, LCSC Part #  (from hw/board-<id>/bom/parts.csv)
    cpl_jlc.csv         Designator, Mid X, Mid Y, Layer, Rotation    (KiCad rotations, see ROTATION_CHECK)
Review files (not hashed, PDFs carry creation dates): assembly_top.pdf, assembly_bottom.pdf, drill_map.pdf,
    pads_top.svg / pads_bottom.svg (silkscreen pad labels: the wiring reference)
Timestamps are removed from Gerber/drill comments and the zip uses fixed dates, so equal inputs give equal bytes.
Claude never uploads or orders: the owner reviews the zip in JLC's viewer and places the order.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_CLI = "/Volumes/KiCad/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"
# Footprint classes whose KiCad zero-rotation often differs from JLC's library: confirm each in JLC's
# placement preview before ordering. No offsets are applied here, on purpose (a wrong guess is worse).
ROTATION_CHECK = ["SOT-23", "SOT-23-5", "SOT-23-6", "TI_SO-PowerPAD-8", "SOIC-8", "LQFP-64", "LGA-14", "LGA-10",
                  "Crystal_SMD_3225", "D_SMB", "D_SOD-123", "LED_0603", "USB_C_Receptacle", "JST_SH", "L_Sunlord"]
DATE_LINE = re.compile(rb"^(G04 .*(Created|Date|date|CreationDate).*|%TF\.CreationDate.*|; *(DRILL file|FORMAT|#@! TF\.CreationDate).*date.*|;.*\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}.*)$", re.M)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("command failed: %s\n%s" % (" ".join(cmd), r.stdout + r.stderr))
    return r


def strip_dates(path):
    data = open(path, "rb").read()
    if path.endswith(".gbrjob"):
        data = re.sub(rb'"CreationDate":\s*"[^"]*"', b'"CreationDate": "1980-01-01T00:00:00Z"', data)
    else:
        data = DATE_LINE.sub(b"", data)
    open(path, "wb").write(data)


def export(root, board_id, out):
    cad = os.path.join(root, "hw/board-%s/cad" % board_id)
    pcb = [os.path.join(cad, f) for f in os.listdir(cad) if f.endswith(".kicad_pcb")][0]
    name = os.path.basename(pcb)[:-10]
    os.makedirs(out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="fab-")
    g = os.path.join(work, "gerbers")
    run([KICAD_CLI, "pcb", "export", "gerbers", "--no-x2", "--no-netlist", "--subtract-soldermask",
         "--check-zones", "-l", LAYERS, "-o", g + "/", pcb])
    run([KICAD_CLI, "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
         "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-min-header",
         "--generate-map", "--map-format", "pdf", "-o", g + "/", pcb])
    files = sorted(f for f in os.listdir(g) if not f.endswith(".pdf"))
    for f in files:
        strip_dates(os.path.join(g, f))
    zpath = os.path.join(out, "%s_gerbers.zip" % name)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            zi = zipfile.ZipInfo(f, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, open(os.path.join(g, f), "rb").read())
    for f in os.listdir(g):
        if f.endswith(".pdf"):
            shutil.copy(os.path.join(g, f), os.path.join(out, "drill_map.pdf" if "drl_map" in f or "map" in f else f))
    # CPL
    pos = os.path.join(work, "pos.csv")
    run([KICAD_CLI, "pcb", "export", "pos", "--side", "both", "--format", "csv", "--units", "mm",
         "--exclude-dnp", "-o", pos, pcb])
    parts = list(csv.DictReader(open(os.path.join(root, "hw/board-%s/bom/parts.csv" % board_id))))
    bom_refs = {ref for p in parts for ref in p["refs"].split()}
    rows, checks = [], {}
    for r in csv.DictReader(open(pos)):
        if r["Ref"] not in bom_refs:
            continue                                  # solder pads and holes are not placed
        rows.append([r["Ref"], "%.4fmm" % float(r["PosX"]), "%.4fmm" % float(r["PosY"]),
                     "Top" if r["Side"].lower().startswith("top") else "Bottom", "%g" % float(r["Rot"])])
        for c in ROTATION_CHECK:
            if c.lower() in r["Package"].lower():
                checks.setdefault(c, []).append(r["Ref"] + ("(B)" if r["Side"].lower().startswith("b") else ""))
    rows.sort(key=lambda x: (x[0][0], int(re.sub(r"\D", "", x[0]) or 0)))
    missing = sorted(bom_refs - {r[0] for r in rows})
    if missing:
        sys.exit("BOM refs missing from placement: %s" % missing)
    with open(os.path.join(out, "cpl_jlc.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    # BOM
    with open(os.path.join(out, "bom_jlc.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer", "MPN", "Backup"])
        for p in parts:
            w.writerow([p["value"], ",".join(p["refs"].split()), p["footprint"], p["lcsc"], p["manufacturer"],
                        p["mpn"], p["second_source"]])
    # review drawings
    for side, layers, extra in (("top", "F.Fab,Edge.Cuts", []), ("bottom", "B.Fab,Edge.Cuts", ["--mirror"])):
        run([KICAD_CLI, "pcb", "export", "pdf", "--mode-single", "-l", layers, "--sp", "--black-and-white",
             "--ibt", *extra, "-o", os.path.join(out, "assembly_%s.pdf" % side), pcb])
    # wiring reference: pad labels as printed, top as seen from above, bottom as seen from below (review only)
    for side, layers, extra in (("top", "F.Silkscreen,F.Mask,Edge.Cuts", []),
                                ("bottom", "B.Silkscreen,B.Mask,Edge.Cuts", ["--mirror"])):
        run([KICAD_CLI, "pcb", "export", "svg", "--mode-single", "--layers", layers, "--page-size-mode", "2",
             "--exclude-drawing-sheet", *extra, "-o", os.path.join(out, "pads_%s.svg" % side), pcb])
    shutil.rmtree(work)
    hashed = ["%s_gerbers.zip" % name, "bom_jlc.csv", "cpl_jlc.csv"]
    man = "".join("%s  %s\n" % (hashlib.sha256(open(os.path.join(out, f), "rb").read()).hexdigest(), f) for f in hashed)
    open(os.path.join(out, "manifest.sha256"), "w").write(man)
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
    notes = {
        "board": name, "layers": 4, "thickness_mm": 1.6, "outer_copper_oz": 1, "inner_copper_oz": 0.5,
        "stackup": "JLC default 4-layer impedance stack (JLC04161H-7628) or equivalent",
        "surface_finish": "ENIG recommended (fine-pitch LQFP and LGA)", "assembly": "Standard PCBA, both sides",
        "gerber_files": names, "rotation_check_in_jlc_preview": checks,
        "parts_jlc_places": "all, including U1/U2/U4 while JLC stock lasts (owner decision 2026-12-11)",
    }
    json.dump(notes, open(os.path.join(out, "ORDER_NOTES.json"), "w"), indent=2)
    return man


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--verify-clone", action="store_true")
    a = ap.parse_args()
    out = os.path.join(ROOT, "hw/board-%s/fab" % a.board)
    if not (a.verify or a.verify_clone):
        man = export(ROOT, a.board, out)
        print(man, end="")
        return
    want = open(os.path.join(out, "manifest.sha256")).read()
    if a.verify:
        got = export(ROOT, a.board, tempfile.mkdtemp(prefix="fabv-"))
        print("re-export:", "IDENTICAL" if got == want else "DIFFERENT\n" + got)
        if got != want:
            sys.exit(1)
    if a.verify_clone:
        tmp = tempfile.mkdtemp(prefix="clone-")
        run(["git", "clone", "-q", "--no-hardlinks", ROOT, tmp])
        run(["git", "-C", tmp, "checkout", "-q", subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                                                                 capture_output=True, text=True).stdout.strip()])
        got = export(tmp, a.board, os.path.join(tmp, "fab-out"))
        shutil.rmtree(tmp)
        print("fresh clone:", "IDENTICAL" if got == want else "DIFFERENT\n" + got)
        if got != want:
            sys.exit(1)


if __name__ == "__main__":
    main()
