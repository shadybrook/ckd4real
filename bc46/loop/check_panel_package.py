"""BC46 gate panel_package (23 Dec 2026): the panel order files are two whole copies of the checked board plus the rails.
    <KiCad python> tools/kpy.py loop/check_panel_package.py <board dir> <fc|esc> <panel.kicad_pcb> <single pkg> <panel pkg> [--no-rerun]
Reads the finished files of tools/panel_package.py back with the readers and checks of loop/check_fab_package.py:
  files     all there; the zip holds the gerber/ folder byte for byte; every input still has the sha256 in MANIFEST.txt
  artwork   each layer's picture == the single-board Gerber placed twice. Outside the boards only: 3 rail fiducials per face
            (1 mm copper, 2 mm mask), mask openings on the rail / breakaway holes, the label on the top silk
  drill     hole for hole the single-board drill twice, plus 40 breakaway holes of 0.6 mm and 3 tooling holes of 2.0 mm
  outline   one piece, 94 x 72 mm, no milling into a board, boards held by 4 tabs each
  netlist   check_fab_package's Gerber netlist test on the panel: no short (also not between the boards), no open
  cpl       check_fab_package's test (centroid, paste and pin 1 of all parts against the panel Gerbers); rows == single-board rows
            moved by one offset per copy; names unique whatever the case, parts 0.2 mm or more apart (JLC's rules)
  bom       check_fab_package's test; each line twice the single-board line; 200 names or fewer per line (JLC's rule)
  repro     the package is built again and compared
Exit 0 = PASS. It cannot prove the rotations against JLC's own library: study/FAB_DRYRUN.md, VERIFY table.
"""
import collections, csv, math, os, re, subprocess, sys, tempfile, zipfile
import pcbnew
from shapely import affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import polygonize, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_fab_package as F

B46 = os.path.join(HERE, "..")
_image = F.Gerber.image
F.Gerber.image = lambda g: g.__dict__.setdefault("_img", None) or g.__dict__.__setitem__("_img", _image(g)) or g._img   # once per file
SLIVER = 0.005      # mm: a difference thinner than twice this is rounding (KiKit re-cuts the pours), not artwork
args = [a for a in sys.argv[1:] if a != "--no-rerun"]
gen, kind, panel_pcb, single, pkg = [os.path.abspath(a) if i != 1 else a for i, a in enumerate(args)]
one = "BC46-FC" if kind == "fc" else "BC46-ESC"
name = one + "-panel"
rep = F.Report()
natkey = F.natkey


def split(ref):
    m = re.fullmatch(r"(.+)_([12])", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def by_function(gdir):
    return {g.tf.get("FileFunction", f): g for f, g in F.load_gerbers(gdir).items()}


def thick(g):
    """The part of a difference that is wider than 2 x SLIVER. Never more than the difference itself: shapely can swell a
    zero-area sliver into a 0.0001 mm2 speck."""
    return F._polygonal(F._polygonal(g.buffer(-SLIVER).buffer(SLIVER)).intersection(g))


def parts(g):
    return [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if not p.is_empty]


# ---- files
need = ["gerber", name + "-gerber.zip", name + ".d356", "MANIFEST.txt", "jlc/%s-CPL.csv" % name, "jlc/%s-BOM.csv" % name]
for n in need:
    if not os.path.exists(os.path.join(pkg, n)):
        rep.add("files", False, n + " MISSING")
gdir = os.path.join(pkg, "gerber")
if rep.status("files") == "PASS":
    z = zipfile.ZipFile(os.path.join(pkg, name + "-gerber.zip"))
    disk = sorted(os.listdir(gdir))
    same = z.namelist() == disk and all(z.read(n) == open(os.path.join(gdir, n), "rb").read() for n in disk)
    rep.add("files", same, "zip %s gerber/ (%d files)" % ("==" if same else "differs from", len(disk)))
    import hashlib
    for h, f in re.findall(r"^input (\w{64}) (.+)$", open(os.path.join(pkg, "MANIFEST.txt")).read(), re.M):
        ok = os.path.exists(os.path.join(B46, "..", f)) and \
            hashlib.sha256(open(os.path.join(B46, "..", f), "rb").read()).hexdigest() == h
        rep.add("files", ok, "%s %s" % (f, "unchanged since the build" if ok else "CHANGED since the build"))

# ---- where the copies sit: from the outline of the finished Edge.Cuts, not from the packager
sg, pg = by_function(os.path.join(single, "gerber")), by_function(gdir)
edge = lambda gs: next(g for ff, g in gs.items() if ff.startswith("Profile"))


def centre_polys(path):
    """Polygons made by the centre lines of the Edge.Cuts strokes, read straight from the file."""
    x = y = 0.0
    segs, interp = [], 1
    for w in re.findall(r"([^*%\n]+)\*", open(path).read()):
        for m in re.findall(r"G0?([123])(?!\d)", w):
            interp = int(m)
        m = re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0([12])$", w)
        if not m:
            continue
        nx = int(m.group(1)) / 1e6 if m.group(1) else x
        ny = int(m.group(2)) / 1e6 if m.group(2) else y
        if m.group(5) == "1":
            pts = [(nx, ny)] if interp == 1 else F._arc_points(
                (x, y), (nx, ny), (x + int(m.group(3) or 0) / 1e6, y + int(m.group(4) or 0) / 1e6), interp == 2)
            pts = [(x, y)] + pts
            segs += [LineString([(round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))])
                     for a, b in zip(pts, pts[1:]) if (round(a[0], 4), round(a[1], 4)) != (round(b[0], 4), round(b[1], 4))]
        x, y = nx, ny
    return sorted(polygonize(unary_union(segs)), key=lambda q: -box(*q.bounds).area)


S = "outline"
sp = centre_polys(edge(sg).path)[0]
faces = centre_polys(edge(pg).path)
outer = faces[0]                                # the material: the largest face, its holes are the milled slots
bx0, by0, bx1, by1 = outer.bounds
rep.add(S, abs(bx1 - bx0 - 94) < 0.02 and abs(by1 - by0 - 72) < 0.02, "panel %.2f x %.2f mm" % (bx1 - bx0, by1 - by0))
offs = [(bx0 - sp.bounds[0], (by0 + by1) / 2 - (sp.bounds[1] + sp.bounds[3]) / 2),
        (bx1 - sp.bounds[2], (by0 + by1) / 2 - (sp.bounds[1] + sp.bounds[3]) / 2)]
offs = [(round(a, 3), round(b, 3)) for a, b in offs]
move = lambda g, k: affinity.translate(g, *offs[k])
boards = unary_union([move(sp, 0), move(sp, 1)])
cut_in = thick(boards.difference(outer))
rep.add(S, cut_in.area < 1e-6, "milled out of the boards: %.4f mm2; %d slots" % (cut_in.area, len(outer.interiors)))
for k in (0, 1):
    b = move(sp, k)
    ring = outer.intersection(b.buffer(1.0, join_style=2).difference(b.buffer(0.9, join_style=2)))
    tabs = [p for p in parts(ring) if p.area > 0.01]
    rep.add(S, len(tabs) == 4, "board _%d held by %d tabs, offset %s mm" % (k + 1, len(tabs), offs[k]))
between = outer.intersection(box(offs[0][0] + sp.bounds[2] + 0.5, offs[0][1] + sp.bounds[1] + 2,
                                 offs[1][0] + sp.bounds[0] - 0.5, offs[0][1] + sp.bounds[3] - 2))
rep.add(S, between.area < 0.01, "gap between the boards is open")

# ---- drill
S = "drill"
hits = lambda d, tag: collections.Counter(
    (round(a, 3), round(b, 3), round(c, 3), round(e, 3), round(t, 3))
    for f in os.listdir(d) if f.endswith("-%s.drl" % tag) for (a, b, c, e, t) in F.read_excellon(os.path.join(d, f))[1])
rail_holes = []
for tag in ("PTH", "NPTH"):
    s, p = hits(os.path.join(single, "gerber"), tag), hits(gdir, tag)
    want = collections.Counter()
    for (a, b, c, e, t), n in s.items():
        for dx, dy in offs:
            want[(round(a + dx, 3), round(b + dy, 3), round(c + dx, 3), round(e + dy, 3), t)] += n
    miss, extra = want - p, p - want
    # a coordinate can round either way in the third decimal
    for q in list(miss):
        for r in list(extra):
            if q[4] == r[4] and max(abs(u - v) for u, v in zip(q, r)) < 0.0015:
                n = min(miss[q], extra[r])
                miss[q] -= n
                extra[r] -= n
    miss, extra = +miss, +extra
    kinds = collections.Counter()
    for q, n in extra.items():
        kinds[q[4]] += n
    ok = not miss and dict(kinds) == ({} if tag == "PTH" else {0.6: 40, 2.0: 3})
    rep.add(S, ok, "%s: %d holes = 2 x %d%s; missing %d" % (tag, sum(p.values()), sum(s.values()),
            " + " + ", ".join("%d of %.1f mm" % (n, d) for d, n in sorted(kinds.items())) if kinds else "", sum(miss.values())))
    rail_holes += [Point(q[0], q[1]).buffer(q[4] / 2) for q in extra]
rh = unary_union(rail_holes)
hit = rh.intersection(boards)
rep.add(S, hit.area < 0.6, "breakaway holes reach %.3f mm2 into the board edges (nub side)" % hit.area)

# ---- artwork
S = "artwork"
rep.add(S, set(sg) == set(pg) or {k for k in sg if not k.startswith("Drill")} == {k for k in pg if not k.startswith("Drill")},
        "same %d layers as the single board" % len([k for k in pg if not k.startswith(("Drill", "Other"))]))
for ff, g in sorted(pg.items()):
    if not ff.startswith(("Copper", "Soldermask", "Paste", "Legend")) or ff not in sg:
        continue
    img, s = g.image(), sg[ff].image()
    want = unary_union([move(s, 0), move(s, 1)])
    lost, extra = want.difference(img), img.difference(want)
    tl, te = thick(lost), thick(extra)
    left = [p for p in parts(te) if p.area >= 1e-6]
    note = "extra outside the boards: none"
    ok = tl.area < 1e-6
    if ff.startswith(("Copper,L1,", "Copper,L6,", "Soldermask")):
        d = 1.0 if ff.startswith("Copper") else 2.0
        fids = [p for p in left if not p.intersects(boards) and abs(p.area - math.pi * d * d / 4) < 0.02 * d * d and not p.intersects(rh)
                and abs(p.bounds[2] - p.bounds[0] - d) < 0.02]
        rest = [p for p in left if not any(p is q for q in fids) and not p.buffer(-0.02).within(rh.buffer(0.2))]
        ok &= len(fids) == 3 and not rest
        if ff.startswith("Soldermask"):             # an opening may touch the board edge, but must bare no copper there
            cu = pg["Copper,L1,Top" if ff.endswith("Top") else "Copper,L6,Bot"].image()
            bare = unary_union([p for p in left if not any(p is q for q in fids)]).intersection(cu).area
            ok &= bare == 0
        note = "extra: %d rail fiducials of %.0f mm, %d hole openings, %d other" % (len(fids), d, len(left) - len(fids) - len(rest), len(rest))
        if ff.startswith("Soldermask"):
            note += ", copper bared at the holes %.4f mm2" % bare
        if rest:
            note += " " + str([[round(v, 2) for v in p.bounds] for p in rest[:4]])
    elif ff == "Legend,Top":
        ok &= bool(left) and te.intersects(boards) is False
        note = "extra: the label on the rail, x %.1f-%.1f y %.1f-%.1f" % (te.bounds[0], te.bounds[2], te.bounds[1], te.bounds[3]) if left else "NO rail label"
    else:
        ok &= not left
        note = "extra: none" if not left else "extra: %d shapes %s" % (len(left), [[round(v, 2) for v in p.bounds] for p in left[:4]])
    rep.add(S, ok, "%-18s %8.1f mm2, 2 x %.1f; missing %.4f; %s (rounding %.4f mm2)" % (
        ff, img.area, s.area, tl.area, note, lost.area + extra.area - tl.area - te.area))

# ---- netlist, placement, parts list: the single-board gate's own tests on the panel
tmp = tempfile.mkdtemp(prefix="bc46pchk.")
q = os.path.join(tmp, name + ".kicad_pcb")
b = pcbnew.LoadBoard(panel_pcb)
mid = (bx0 + bx1) / 2
for f in b.GetFootprints():
    if not f.GetReference().startswith("KiKit_"):
        f.SetReference("%s_%d" % (f.GetReference(), 1 if f.GetPosition().x / 1e6 < mid else 2))
b.Save(q)
bm = F.board_model(q)
for p in bm["pads"]:
    p["ref"] = p["ref"][:6]                     # IPC-D-356 has six characters for a name; only KiKit_... is longer
sch = {("%s_%d" % (r, k + 1), pin): "Board_%d-%s" % (k, net)
       for (r, pin), net in F.schematic_nets(os.path.join(gen, "netlist.xml")).items() for k in (0, 1)}
gerbers = {os.path.basename(g.path): g for g in pg.values()}
drills = [F.read_excellon(os.path.join(gdir, f)) for f in sorted(os.listdir(gdir)) if f.endswith(".drl")]
# IPC-D-356 writes short net names in capitals; read them back as the panel's own name (one to one, or it fails)
caps = collections.defaultdict(set)
for p in bm["pads"]:
    caps[p["net"].upper()].add(p["net"])
rep.add("gerber_netlist", all(len(v) == 1 for v in caps.values()), "no two nets differ only by capitals")
d356 = F.read_d356(os.path.join(pkg, name + ".d356"))
for r in d356:
    r["net"] = min(caps.get(r["net"].upper(), {r["net"]}))
F.check_gerber_netlist(rep, bm, gerbers, drills, d356, sch, False)
rot = F.read_rotations(os.path.join(B46, "gen", "jlc_rotations.csv"))
load = lambda d, n, t: list(csv.DictReader(open(os.path.join(d, "jlc", "%s-%s.csv" % (n, t)))))
cpl, bom, cpl1, bom1 = load(pkg, name, "CPL"), load(pkg, name, "BOM"), load(single, one, "CPL"), load(single, one, "BOM")
F.check_cpl(rep, bm, gerbers, cpl, rot, len(bm["cu"]))
F.check_bom(rep, bm, bom, cpl)

S = "cpl"
want = {}
for k, (dx, dy) in enumerate(offs, 1):
    for r in cpl1:
        want["%s_%d" % (r["Designator"], k)] = (F.mm(r["Mid X"]) + dx, F.mm(r["Mid Y"]) + dy, r["Layer"], r["Rotation"])
got = {r["Designator"]: (F.mm(r["Mid X"]), F.mm(r["Mid Y"]), r["Layer"], r["Rotation"]) for r in cpl}
bad = [d for d in set(want) | set(got) if d not in want or d not in got or want[d][2:] != got[d][2:]
       or math.hypot(want[d][0] - got[d][0], want[d][1] - got[d][1]) > 0.002]
rep.add(S, not bad and len(cpl) == 2 * len(cpl1), "%d rows == 2 x %d single-board rows, moved%s" % (
    len(cpl), len(cpl1), "; WRONG: " + ", ".join(sorted(bad, key=natkey)[:8]) if bad else ""))
up = collections.Counter(r["Designator"].upper() for r in cpl)
rep.add(S, max(up.values()) == 1, "every name once, whatever the case")
near = min((math.hypot(a[0] - c[0], a[1] - c[1]), m, n) for m, a in got.items() for n, c in got.items() if m < n)
rep.add(S, near[0] >= 0.2, "closest two parts %.2f mm apart (%s, %s), JLC wants 0.2" % near)

S = "bom"
key = lambda r: (r["Comment"], r["Footprint"], r["LCSC"])
w1 = {key(r): sorted("%s_%d" % (d, k) for d in r["Designator"].split(",") for k in (1, 2)) for r in bom1}
g1 = {key(r): sorted(r["Designator"].split(",")) for r in bom}
rep.add(S, w1 == g1 and len(bom) == len(bom1), "%d lines, each with twice the single-board parts" % len(bom))
most = max(len(r["Designator"].split(",")) for r in bom)
rep.add(S, most <= 200, "longest line %d names, JLC allows 200" % most)

# ---- built again
if "--no-rerun" not in sys.argv:
    r = subprocess.run([F.KPY_PY, os.path.join(B46, "tools", "kpy.py"), os.path.join(B46, "tools", "panel_package.py"),
                        gen, kind, panel_pcb, single, os.path.join(tmp, "twin")], capture_output=True, text=True)
    if r.returncode:
        rep.add("repro", False, "second build failed: " + r.stderr[-400:])
    else:
        F.compare_trees(rep, pkg, os.path.join(tmp, "twin"))
        rep.sections.pop("repro_archive", None)

ok = all(rep.status(s) == "PASS" for s in rep.sections)
for s in ("files", "artwork", "drill", "outline", "gerber_netlist", "cpl", "bom", "repro"):
    if s in rep.sections:
        v = rep.sections[s]
        print("%-15s %s" % (s, rep.status(s)))
        for m in v["info"]:
            print("    " + m)
        for m in v["fail"][:25]:
            print("  ! " + m)
        if len(v["fail"]) > 25:
            print("  ! ... %d more" % (len(v["fail"]) - 25))
print("panel_package %s %s" % (name, "PASS" if ok else "FAIL"))
import shutil
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(0 if ok else 1)
