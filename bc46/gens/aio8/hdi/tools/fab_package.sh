#!/bin/bash
# BC46 fabrication package, reproducible, from a generated board directory.
#
#   bash bc46/tools/fab_package.sh <gen-dir> <fc|esc> <out-dir>
#   e.g. bash bc46/tools/fab_package.sh bc46/gens/fc7/hr fc /tmp/pkg-fc
#
# <gen-dir> holds BC46.kicad_pcb (+ .kicad_pro, .kicad_dru, BC46.pretty). It is only read: the exports run on a
# copy named BC46-FC / BC46-ESC, so every file in the package carries the board's name.
# <out-dir> must be empty, missing, or an earlier package (it has a MANIFEST.txt); it is then rebuilt from scratch.
#
# Writes (kicad-cli 10, ~/Applications/KiCad.app):
#   gerber/                  Gerber X2 (6 copper, mask, paste, silk, Edge.Cuts, job file), Excellon drill in mm
#                            (PTH and NPTH files, decimal, absolute origin, G85 slots), drill maps (Gerber X2),
#                            drill report
#   <B>-gerber.zip           gerber/ zipped for the JLC upload (fixed member order and dates: byte-reproducible)
#   <B>.d356                 IPC-D-356 netlist (the fab's flying-probe test)
#   <B>-pos.csv              KiCad position file, mm, both sides (for reference; JLC gets the CPL below)
#   <B>.step                 STEP of the board with its 3D models
#   <B>-assembly-top.pdf     F.Fab + Edge.Cuts with pad outlines and numbers, title block
#   <B>-assembly-bottom.pdf  B.Fab + Edge.Cuts, mirrored (seen from the bottom)
#   jlc/<B>-CPL.csv          Designator, Mid X, Mid Y, Layer, Rotation (rotation fixes: gen/jlc_rotations.csv)
#   jlc/<B>-BOM.csv          Comment, Designator, Footprint, LCSC (from bom/parts_<fc|esc>.csv)
#   MANIFEST.txt             sha256 of the inputs, tool version, file list
# No IPC-2581: owner dropped it on 22 Dec 2026 (KiCad 10.0.8 writes it non-reproducibly: component outline
# rectangles take a run-dependent orientation). JLC does not use it.
# Stops (exit 2, no jlc/ files) if the parts list and the board's fitted footprints disagree, or a fitted
# footprint has no row in gen/jlc_rotations.csv. Check the result with loop/check_fab_package.py.
# Nothing is uploaded anywhere.
set -euo pipefail

die() { echo "fab_package: $*" >&2; exit 2; }
[ $# -eq 3 ] || die "usage: fab_package.sh <gen-dir> <fc|esc> <out-dir>"
GEN=$(cd "$1" && pwd) || die "no gen dir $1"
KIND=$2
case "$KIND" in fc) NAME=BC46-FC ;; esc) NAME=BC46-ESC ;; *) die "board kind must be fc or esc, not '$KIND'" ;; esac
B46=$(cd "$(dirname "$0")/.." && pwd)
K=~/Applications/KiCad.app/Contents/MacOS/kicad-cli
PY=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
[ -x "$K" ] || die "kicad-cli not found at $K"
[ -f "$GEN/BC46.kicad_pcb" ] || die "no $GEN/BC46.kicad_pcb"
PARTS=$B46/bom/parts_$KIND.csv
ROT=$B46/gen/jlc_rotations.csv
[ -f "$PARTS" ] || die "no $PARTS"
[ -f "$ROT" ] || die "no $ROT"

mkdir -p "$3"
OUT=$(cd "$3" && pwd)
REPO=$(cd "$B46/.." && pwd)
case "$OUT/" in "$REPO/bc42/"*|"$REPO/bc45/"*) die "refusing to write under bc42/ or bc45/" ;; "$GEN/"*) die "out-dir must not be inside the gen dir" ;; esac
if [ -n "$(ls -A "$OUT")" ]; then
  [ -f "$OUT/MANIFEST.txt" ] || die "$OUT is not empty and is not an earlier package (no MANIFEST.txt)"
  rm -rf "${OUT:?}"/*
fi

W=$(mktemp -d "${TMPDIR:-/tmp}/bc46fab.XXXXXX")
trap 'rm -rf "$W"' EXIT
cp "$GEN/BC46.kicad_pcb" "$W/$NAME.kicad_pcb"
[ -f "$GEN/BC46.kicad_pro" ] && cp "$GEN/BC46.kicad_pro" "$W/$NAME.kicad_pro"
[ -f "$GEN/BC46.kicad_dru" ] && cp "$GEN/BC46.kicad_dru" "$W/$NAME.kicad_dru"
[ -d "$GEN/BC46.pretty" ] && cp -R "$GEN/BC46.pretty" "$W/"
[ -f "$GEN/fp-lib-table" ] && cp "$GEN/fp-lib-table" "$W/"
P=$W/$NAME.kicad_pcb
LOG=$W/kicad-cli.log
run() { "$@" >>"$LOG" 2>&1 || { tail -20 "$LOG" >&2; die "failed: $*"; }; }

# ---- JLC CPL + BOM first: they also validate the parts list, and give the copper layer names
mkdir -p "$OUT/jlc"
"$PY" "$B46/tools/kpy.py" - "$P" "$PARTS" "$ROT" "$OUT/jlc/$NAME-CPL.csv" "$OUT/jlc/$NAME-BOM.csv" "$W/layers.txt" \
  2> >(grep -v -e 'assert ""traits""' -e '^Overflow converting' -e '^$' >&2) <<'PYEOF' || { rm -rf "$OUT/jlc"; die "CPL/BOM step failed (above)"; }
import csv, math, re, sys
import pcbnew

pcb, parts_csv, rot_csv, cpl_out, bom_out, layers_out = sys.argv[1:7]
board = pcbnew.LoadBoard(pcb)
errors = []

def natkey(ref):
    m = re.match(r"([A-Za-z_]+)(\d+)(.*)", ref)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (ref, 0, "")

def num(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

# rotation table (comment lines start with '#')
rot = {}
with open(rot_csv) as fh:
    for row in csv.DictReader(l for l in fh if l.strip() and not l.startswith("#")):
        fp = row["footprint"].strip()
        if fp in rot:
            errors.append("jlc_rotations.csv: footprint %s listed twice" % fp)
        rot[fp] = (float(row["rotation"]), float(row["offset_x_mm"]), float(row["offset_y_mm"]))

# fitted footprints: everything not excluded from the BOM and not DNP
fitted = {}
for f in board.GetFootprints():
    a = f.GetAttributes()
    if a & pcbnew.FP_EXCLUDE_FROM_BOM or f.IsDNP():
        continue
    ref = f.GetReference()
    if ref in fitted:
        errors.append("board: reference %s used twice" % ref)
    fitted[ref] = f

# parts list
bom_rows, seen = [], {}
with open(parts_csv) as fh:
    for row in csv.DictReader(fh):
        refs = row["refs"].split()
        if int(row["qty"]) != len(refs):
            errors.append("parts csv: %s qty %s but %d refs" % (row["value"], row["qty"], len(refs)))
        for r in refs:
            if r in seen:
                errors.append("parts csv: %s listed twice" % r)
            seen[r] = row
            f = fitted.get(r)
            if f is None:
                errors.append("parts csv: %s is not a fitted footprint on the board" % r)
                continue
            fpname = str(f.GetFPID().GetLibItemName())
            if fpname != row["footprint"]:
                errors.append("parts csv: %s footprint %s, board has %s" % (r, row["footprint"], fpname))
            flds = {fl.GetName(): fl.GetText() for fl in f.GetFields()}
            if "LCSC" in flds and flds["LCSC"] != row["lcsc"]:
                errors.append("parts csv: %s LCSC %s, board field has %s" % (r, row["lcsc"], flds["LCSC"]))
            if f.GetValue() != row["value"]:
                errors.append("parts csv: %s value '%s', board has '%s'" % (r, row["value"], f.GetValue()))
        if not re.fullmatch(r"C\d+", row["lcsc"].strip()):
            errors.append("parts csv: %s has no LCSC number ('%s')" % (row["refs"], row["lcsc"]))
        bom_rows.append(row)
for r in sorted(set(fitted) - set(seen), key=natkey):
    errors.append("board: fitted %s (%s) is missing from %s" % (r, fitted[r].GetFPID().GetLibItemName(), parts_csv))

# CPL
cpl = []
for ref in sorted(fitted, key=natkey):
    f = fitted[ref]
    fpname = str(f.GetFPID().GetLibItemName())
    if f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES:
        errors.append("board: fitted %s is excluded from position files" % ref)
        continue
    if fpname not in rot:
        errors.append("jlc_rotations.csv: no row for footprint %s (%s); add one with its source" % (fpname, ref))
        continue
    corr, ox, oy = rot[fpname]
    bottom = f.IsFlipped()
    theta = f.GetOrientationDegrees()
    # offset: footprint library frame (KiCad, y down) -> board: bottom flips y, then rotate by theta (CCW on screen)
    ly = -oy if bottom else oy
    a = math.radians(theta)
    dx = ox * math.cos(a) + ly * math.sin(a)
    dy = -ox * math.sin(a) + ly * math.cos(a)
    pos = f.GetPosition()
    mx = pos.x / 1e6 + dx
    my = -(pos.y / 1e6 + dy)          # Gerber frame: y up
    r = ((180.0 - theta + corr) if bottom else (theta + corr)) % 360.0
    if abs(r - 360.0) < 1e-6:
        r = 0.0
    cpl.append([ref, num(mx) + "mm", num(my) + "mm", "Bottom" if bottom else "Top", num(r)])

if errors:
    for e in errors:
        print("ERROR " + e, file=sys.stderr)
    sys.exit(2)

with open(cpl_out, "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    w.writerows(cpl)
with open(bom_out, "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
    for row in sorted(bom_rows, key=lambda r: natkey(sorted(r["refs"].split(), key=natkey)[0])):
        w.writerow([row["value"], ",".join(sorted(row["refs"].split(), key=natkey)), row["footprint"], row["lcsc"]])
with open(layers_out, "w") as fh:
    fh.write(",".join(board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack()) + "\n")
print("CPL %d rows (%d bottom), BOM %d lines, %d parts" % (len(cpl), sum(1 for c in cpl if c[3] == "Bottom"),
      len(bom_rows), len(seen)))
PYEOF
CU=$(cat "$W/layers.txt")

# ---- Gerber X2 + drill
G=$OUT/gerber
mkdir -p "$G"
run "$K" pcb export gerbers -o "$G" -l "$CU,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
  --subtract-soldermask --precision 6 "$P"
run "$K" pcb export drill -o "$G/" --format excellon --excellon-units mm --excellon-zeros-format decimal \
  --excellon-oval-format alternate --drill-origin absolute --excellon-separate-th \
  --generate-map --map-format gerberx2 --generate-report --report-path "$G/$NAME-drill-report.txt" "$P"

# ---- netlist, positions, 3D
run "$K" pcb export ipcd356 -o "$OUT/$NAME.d356" "$P"
run "$K" pcb export pos -o "$OUT/$NAME-pos.csv" --format csv --units mm --side both "$P"
run "$K" pcb export step -o "$OUT/$NAME.step" -f --subst-models --no-dnp "$P"

# ---- assembly drawings
run "$K" pcb export pdf --mode-single -o "$OUT/$NAME-assembly-top.pdf" -l F.Fab,Edge.Cuts --sp --ibt \
  --black-and-white --drill-shape-opt 0 "$P"
run "$K" pcb export pdf --mode-single -o "$OUT/$NAME-assembly-bottom.pdf" -l B.Fab,Edge.Cuts --sp --ibt -m \
  --black-and-white --drill-shape-opt 0 "$P"

# ---- zip for the upload: sorted members, fixed 1980 date, so the zip only changes when a file does
python3 - "$G" "$OUT/$NAME-gerber.zip" <<'PYEOF'
import os, sys, zipfile
src, dst = sys.argv[1:3]
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(os.listdir(src)):
        zi = zipfile.ZipInfo(n, date_time=(1980, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        with open(os.path.join(src, n), "rb") as fh:
            z.writestr(zi, fh.read())
PYEOF

find "$OUT" -type f -exec chmod 644 {} +   # one mode for every file, whatever kicad-cli used

# ---- manifest (inputs and tool version; no output hashes, since KiCad stamps dates in most outputs)
{
  echo "# BC46 fab package $NAME, made by tools/fab_package.sh"
  echo "kicad-cli $("$K" --version)"
  echo "gen-dir $GEN"
  for f in "$GEN/BC46.kicad_pcb" "$PARTS" "$ROT" "$B46/tools/fab_package.sh"; do
    echo "input $(shasum -a 256 "$f" | cut -d' ' -f1) ${f#"$REPO/"}"
  done
  (cd "$OUT" && find . -type f ! -name MANIFEST.txt | LC_ALL=C sort | sed 's|^\./|file |')
} > "$OUT/MANIFEST.txt"
echo "fab_package: $NAME -> $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files)"
