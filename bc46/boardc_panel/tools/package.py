"""Board C panel order files: Gerbers + drill zip, parts list, placement file. 24 Dec 2026.
    <KiCad python> bc46/tools/kpy.py bc46/boardc_panel/tools/package.py
Same kicad-cli options, file columns and date stripping as Board C's own loop/export_fab.py. The parts list and placement
file are Board C's own (hw/board-c/fab), each part twice: C2_1 is on the left board, C2_2 on the right one (JLC wants
every name once). Reads hw/board-c, writes bc46/boardc_panel/fab only. Nothing is uploaded.
"""
import csv, hashlib, os, re, shutil, subprocess, sys, tempfile, zipfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", ".."))
BC = os.path.join(ROOT, "hw", "board-c")
FAB = os.path.join(OUT, "fab")
NAME = "QFC-C-panel"
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
sys.path.insert(0, os.path.join(ROOT, "loop"))
sys.dont_write_bytecode = True
import export_fab as E                       # LAYERS and strip_dates, so both packages are made the same way

sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
for line in open(os.path.join(BC, "fab", "manifest.sha256")):
    h, f = line.split()
    if sha(os.path.join(BC, "fab", f)) != h:
        sys.exit("Board C's own %s does not match its manifest" % f)

w = tempfile.mkdtemp(prefix="qfcpkg.")
pcb = os.path.join(w, NAME + ".kicad_pcb")
for e in (".kicad_pcb", ".kicad_pro", ".kicad_dru"):
    shutil.copy(os.path.join(OUT, NAME + e), w)
b, p = pcbnew.LoadBoard(os.path.join(BC, "cad", "QFC-C.kicad_pcb")), pcbnew.LoadBoard(pcb)
u = b.FindFootprintByReference("U1").GetPosition()
offs = sorted((f.GetPosition().x - u.x, f.GetPosition().y - u.y) for f in p.GetFootprints() if f.GetReference() == "U1")
if len(offs) != 2:
    sys.exit("%d copies of Board C in the panel, not 2" % len(offs))

shutil.rmtree(FAB, ignore_errors=True)
os.makedirs(FAB)
g = os.path.join(w, "gerbers")
def cli(*a):
    r = subprocess.run([CLI, "pcb", "export"] + list(a), capture_output=True, text=True)
    if r.returncode:
        sys.exit("failed: %s\n%s" % (" ".join(a), (r.stdout + r.stderr)[-1500:]))
# no --check-zones: the pours are Board C's own, copied; the checker compares them with Board C's Gerbers
cli("gerbers", "--no-x2", "--no-netlist", "--subtract-soldermask", "-l", E.LAYERS, "-o", g + "/", pcb)
cli("drill", "--format", "excellon", "--excellon-separate-th", "--excellon-units", "mm", "--excellon-zeros-format", "decimal",
    "--excellon-min-header", "-o", g + "/", pcb)
with zipfile.ZipFile(os.path.join(FAB, NAME + "_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(g)):
        E.strip_dates(os.path.join(g, f))
        zi = zipfile.ZipInfo(f, date_time=(1980, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, open(os.path.join(g, f), "rb").read())

rows = list(csv.reader(open(os.path.join(BC, "fab", "cpl_jlc.csv"))))
with open(os.path.join(FAB, NAME + "_cpl_jlc.csv"), "w", newline="") as fh:
    c = csv.writer(fh, lineterminator="\n")
    c.writerow(rows[0])
    for k, (dx, dy) in enumerate(offs, 1):
        for r in rows[1:]:                   # the placement file has y up, the board file y down
            c.writerow(["%s_%d" % (r[0], k), "%.4fmm" % (float(r[1][:-2]) + dx / 1e6), "%.4fmm" % (float(r[2][:-2]) - dy / 1e6)] + r[3:])
rows = list(csv.reader(open(os.path.join(BC, "fab", "bom_jlc.csv"))))
with open(os.path.join(FAB, NAME + "_bom_jlc.csv"), "w", newline="") as fh:
    c = csv.writer(fh, lineterminator="\n")
    c.writerow(rows[0])
    for r in rows[1:]:
        c.writerow([r[0], ",".join("%s_%d" % (d, k) for k in (1, 2) for d in r[1].split(","))] + r[2:])
cli("svg", "--mode-single", "--layers", "F.Cu,F.Mask,F.Silkscreen,Edge.Cuts", "--page-size-mode", "2", "--exclude-drawing-sheet",
    "-o", os.path.join(FAB, NAME + "_top.svg"), pcb)
shutil.rmtree(w)
with open(os.path.join(FAB, "manifest.sha256"), "w") as fh:
    for f in sorted(os.listdir(FAB)):
        if f.endswith((".zip", ".csv")):
            fh.write("%s  %s\n" % (sha(os.path.join(FAB, f)), f))
    fh.write("%s  input hw/board-c/cad/QFC-C.kicad_pcb\n" % sha(os.path.join(BC, "cad", "QFC-C.kicad_pcb")))
print("package made; board offsets in mm (y down):", [(round(a / 1e6, 4), round(c / 1e6, 4)) for a, c in offs])
