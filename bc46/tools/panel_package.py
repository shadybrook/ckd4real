"""BC46 panel order files for JLC Standard PCBA (23 Dec 2026): panel Gerbers + drill, parts list, placement file.
    <KiCad python> tools/kpy.py tools/panel_package.py <board dir> <fc|esc> <panel.kicad_pcb> <single-board package> <out dir>
Upload choices these files are made for (jlcpcb.com help, "Common BOM / CPL Matching Issues", read 23 Dec 2026):
"Panel by Customer", and "Complete File, just proceed with my own files": the parts list and placement file hold the whole
panel. JLC wants every designator once, so a part is C2_1 on the left board and C2_2 on the right one.

- Only reads its inputs. The single-board package must be the one made from <board dir> (sha256 in its MANIFEST.txt).
- Gerbers and drill: kicad-cli with the options of tools/fab_package.sh, on a copy of the panel whose parts carry the new
  names, so the names inside the Gerbers and the IPC-D-356 match the placement file. No part name is printed on silk (checked).
- Placement file: the single-board one moved by each copy's offset. Parts list: the single-board one, each name twice.
Check the result with loop/check_panel_package.py, which reads the finished files back. Nothing is uploaded anywhere.
"""
import csv, hashlib, os, re, shutil, subprocess, sys, tempfile, zipfile
import pcbnew

B46 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")


def die(msg):
    sys.exit("panel_package: " + msg)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def num(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def copies(board, panel):
    """[(dx, dy)] in nm of each copy of the board in the panel, left to right; every footprint must be there."""
    ref = next(r for r in ("U8", "U18") if board.FindFootprintByReference(r))
    a = board.FindFootprintByReference(ref).GetPosition()
    offs = sorted((f.GetPosition().x - a.x, f.GetPosition().y - a.y) for f in panel.GetFootprints() if f.GetReference() == ref)
    return offs


def rename(board, panel, offs):
    """Give every part of copy n the name <ref>_<n>. Returns the number renamed."""
    at = {}
    for f in panel.GetFootprints():
        if not f.GetReference().startswith("KiKit_"):
            at.setdefault((f.GetReference(), f.GetPosition().x, f.GetPosition().y), []).append(f)
    n = 0
    for k, (dx, dy) in enumerate(offs, 1):
        for f in board.GetFootprints():
            hit = at.pop((f.GetReference(), f.GetPosition().x + dx, f.GetPosition().y + dy), [])
            if len(hit) != 1:
                die("copy %d has %d of %s where one belongs" % (k, len(hit), f.GetReference()))
            if hit[0].Reference().IsVisible() and hit[0].Reference().GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                die("%s is printed on the silk: renaming would change the artwork" % f.GetReference())
            hit[0].SetReference("%s_%d" % (f.GetReference(), k))
            n += 1
    if at:
        die("parts in the panel that are in no copy of the board: %s" % sorted(k[0] for k in at)[:8])
    return n


def main():
    if len(sys.argv) != 6 or sys.argv[2] not in ("fc", "esc"):
        die("usage: panel_package.py <board dir> <fc|esc> <panel.kicad_pcb> <single-board package> <out dir>")
    gen, kind, panel_pcb, single, out = [os.path.abspath(a) if i != 1 else a for i, a in enumerate(sys.argv[1:])]
    one = "BC46-FC" if kind == "fc" else "BC46-ESC"
    name = one + "-panel"
    src = os.path.join(gen, "BC46.kicad_pcb")
    if "input %s " % sha(src) not in open(os.path.join(single, "MANIFEST.txt")).read():
        die("%s was not made from %s" % (single, src))
    if os.path.isdir(out) and os.listdir(out):
        if not os.path.exists(os.path.join(out, "MANIFEST.txt")):
            die("%s is not empty and is not an earlier package (no MANIFEST.txt)" % out)
        shutil.rmtree(out)
    gdir, jlc = os.path.join(out, "gerber"), os.path.join(out, "jlc")
    os.makedirs(gdir)
    os.makedirs(jlc)

    w = tempfile.mkdtemp(prefix="bc46panel.")
    p = os.path.join(w, name + ".kicad_pcb")
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru"):
        shutil.copy(os.path.splitext(panel_pcb)[0] + ext, os.path.join(w, name + ext))
    shutil.copytree(os.path.join(gen, "BC46.pretty"), os.path.join(w, "BC46.pretty"))
    shutil.copy(os.path.join(gen, "fp-lib-table"), w)
    board, panel = pcbnew.LoadBoard(src), pcbnew.LoadBoard(p)
    offs = copies(board, panel)
    if len(offs) < 2:
        die("%d copies of this board in the panel" % len(offs))
    n = rename(board, panel, offs)
    # KiKit puts the drill origin at the panel's corner and the IPC-D-356 export follows it, while the Gerbers and drill
    # files do not: the electrical-test file came out 101.5 mm away from the Gerbers. One origin for all.
    panel.GetDesignSettings().SetAuxOrigin(pcbnew.VECTOR2I(0, 0))
    cu = ",".join(panel.GetLayerName(l) for l in panel.GetEnabledLayers().CuStack())
    panel.Save(p)

    # placement file and parts list, from the single-board ones
    ids = range(1, len(offs) + 1)
    rows = list(csv.DictReader(open(os.path.join(single, "jlc", one + "-CPL.csv"))))
    mm = lambda s: float(s[:-2] if s.endswith("mm") else s)
    with open(os.path.join(jlc, name + "-CPL.csv"), "w", newline="") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for k, (dx, dy) in zip(ids, offs):
            for r in rows:                                  # Gerber frame: y up, so the board's +y offset is subtracted
                c.writerow(["%s_%d" % (r["Designator"], k), num(mm(r["Mid X"]) + dx / 1e6) + "mm",
                            num(mm(r["Mid Y"]) - dy / 1e6) + "mm", r["Layer"], r["Rotation"]])
    lines = list(csv.DictReader(open(os.path.join(single, "jlc", one + "-BOM.csv"))))
    with open(os.path.join(jlc, name + "-BOM.csv"), "w", newline="") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["Comment", "Designator", "Footprint", "LCSC"])
        for r in lines:
            c.writerow([r["Comment"], ",".join("%s_%d" % (d, k) for k in ids for d in r["Designator"].split(",")),
                        r["Footprint"], r["LCSC"]])

    # Gerber X2 + drill + netlist: the options of tools/fab_package.sh
    def run(*a):
        r = subprocess.run([CLI, "pcb", "export"] + list(a) + [p], capture_output=True, text=True)
        if r.returncode:
            die("failed: %s\n%s" % (" ".join(a), (r.stdout + r.stderr)[-1500:]))
    run("gerbers", "-o", gdir, "-l", cu + ",F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask", "--precision", "6")
    run("drill", "-o", gdir + "/", "--format", "excellon", "--excellon-units", "mm", "--excellon-zeros-format", "decimal",
        "--excellon-oval-format", "alternate", "--drill-origin", "absolute", "--excellon-separate-th", "--generate-map",
        "--map-format", "gerberx2", "--generate-report", "--report-path", os.path.join(gdir, name + "-drill-report.txt"))
    run("ipcd356", "-o", os.path.join(out, name + ".d356"))
    shutil.rmtree(w)

    with zipfile.ZipFile(os.path.join(out, name + "-gerber.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):                  # fixed order and date: the zip only changes when a file does
            zi = zipfile.ZipInfo(f, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, open(os.path.join(gdir, f), "rb").read())
    ver = subprocess.run([CLI, "--version"], capture_output=True, text=True).stdout.strip()
    with open(os.path.join(out, "MANIFEST.txt"), "w") as fh:
        fh.write("# BC46 panel order files %s, made by tools/panel_package.py\nkicad-cli %s\n" % (name, ver))
        for f in (src, panel_pcb, os.path.join(single, "jlc", one + "-CPL.csv"), os.path.join(single, "jlc", one + "-BOM.csv"),
                  os.path.abspath(__file__)):
            fh.write("input %s %s\n" % (sha(f), os.path.relpath(f, os.path.join(B46, ".."))))
        for k, (dx, dy) in zip(ids, offs):
            fh.write("copy _%d offset %s,%s mm (KiCad, y down)\n" % (k, num(dx / 1e6), num(dy / 1e6)))
    print("%s: %d copies, %d parts renamed, CPL %d rows, BOM %d lines -> %s" % (
        name, len(offs), n, len(offs) * len(rows), len(lines), out))


main()
