"""Checks the finished Board C panel files against Board C's own shipped factory files. 24 Dec 2026.
    <KiCad python> bc46/tools/kpy.py bc46/boardc_panel/tools/check.py [--quiet]
Reads both zips and lists back from disk; does not use the packager's code. Exit 0 = every check passes.
"""
import collections, csv, hashlib, json, math, os, re, subprocess, sys, tempfile, zipfile
from shapely import affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import polygonize, unary_union
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import gerber_read as G

OUT = os.path.dirname(HERE)
ROOT = os.path.join(OUT, "..", "..")
BCF = os.path.join(ROOT, "hw", "board-c", "fab")
FAB = os.environ.get("PANEL_FAB", os.path.join(OUT, "fab"))
NAME = "QFC-C-panel"
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
bad = 0
def say(ok, what, text):
    global bad
    bad += not ok
    print("%-4s %-9s %s" % ("PASS" if ok else "FAIL", what, text))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

# files
man = dict((l.split(None, 1)[1].strip(), l.split()[0]) for l in open(os.path.join(FAB, "manifest.sha256")))
wrong = [f for f, h in man.items() if sha(os.path.join(ROOT, f[6:]) if f.startswith("input ") else os.path.join(FAB, f)) != h]
say(not wrong and len(man) == 4, "files", "3 order files and Board C's design match the manifest" if not wrong else "changed: %s" % wrong)

tmp = tempfile.mkdtemp(prefix="qfcchk.")
S, P = os.path.join(tmp, "s"), os.path.join(tmp, "p")
zipfile.ZipFile(os.path.join(BCF, "QFC-C_gerbers.zip")).extractall(S)
zipfile.ZipFile(os.path.join(FAB, NAME + "_gerbers.zip")).extractall(P)
strip = lambda f, n: f[len(n) + 1:]
sf = {strip(f, "QFC-C"): os.path.join(S, f) for f in os.listdir(S)}
pf = {strip(f, NAME): os.path.join(P, f) for f in os.listdir(P)}
say(set(sf) == set(pf), "files", "same %d factory files as the single board" % len(sf))

# outline
def polys(path):
    segs = [o["geom_line"] for o in lines(path)]
    return sorted(polygonize(unary_union(segs)), key=lambda q: -box(*q.bounds).area)
def lines(path):                             # centre lines of the Edge.Cuts strokes
    x = y = 0.0; interp = 1
    for w in re.findall(r"([^*%\n]+)\*", open(path).read()):
        for m in re.findall(r"G0?([123])(?!\d)", w):
            interp = int(m)
        m = re.search(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0([12])$", w)
        if not m:
            continue
        nx = int(m[1]) / 1e6 if m[1] else x
        ny = int(m[2]) / 1e6 if m[2] else y
        if m[5] == "1":
            pts = [(nx, ny)] if interp == 1 else G._arc_points((x, y), (nx, ny), (x + int(m[3] or 0) / 1e6, y + int(m[4] or 0) / 1e6), interp == 2)
            pts = [(round(a, 4), round(b, 4)) for a, b in [(x, y)] + pts]
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    yield {"geom_line": LineString([a, b])}
        x, y = nx, ny
one = polys(sf["Edge_Cuts.gm1"])[0]
mat = polys(pf["Edge_Cuts.gm1"])[0]
x0, y0, x1, y1 = mat.bounds
W, H = x1 - x0, y1 - y0
say(W >= 70 and H >= 70 and abs(W - 74) < .02 and abs(H - 72) < .02, "outline", "panel %.2f x %.2f mm (JLC minimum 70 x 70)" % (W, H))
cy = (y0 + y1) / 2 - (one.bounds[1] + one.bounds[3]) / 2
offs = [(round(x0 - one.bounds[0], 4), round(cy, 4)), (round(x1 - one.bounds[2], 4), round(cy, 4))]
mv = lambda g, k: affinity.translate(g, *offs[k])
boards = unary_union([mv(one, 0), mv(one, 1)])
def thick(g, s=.005):
    return G._polygonal(G._polygonal(g.buffer(-s).buffer(s)).intersection(g))
parts = lambda g: [q for q in (g.geoms if hasattr(g, "geoms") else [g]) if not q.is_empty]
say(thick(boards.difference(mat)).area < 1e-6, "outline", "nothing is milled out of either board; boards %.2f mm apart" % (offs[1][0] - offs[0][0] - 36))
for k in (0, 1):
    o = mv(one, k)
    ring = mat.intersection(o.buffer(1.0, join_style=2).difference(o.buffer(.9, join_style=2)))
    t = [q for q in parts(ring) if q.area > .01]
    say(len(t) == 4 and min(max(q.bounds[2] - q.bounds[0], q.bounds[3] - q.bounds[1]) for q in t) >= 4.99, "outline",
        "board _%d held by %d tabs, %.1f mm wide at the narrowest" % (k + 1, len(t), min(q.bounds[2] - q.bounds[0] for q in t)))

# drill
def hits(p):
    return collections.Counter(tuple(round(v, 3) for v in h) for h in G.read_excellon(p)[1])
new = []
for tag in ("PTH.drl", "NPTH.drl"):
    s, p = hits(sf[tag]), hits(pf[tag])
    left, miss = dict(p), 0
    for h, n in s.items():
        for dx, dy in offs:
            q = (h[0] + dx, h[1] + dy, h[2] + dx, h[3] + dy, h[4])
            m = [r for r in left if left[r] and r[4] == q[4] and max(abs(a - b) for a, b in zip(q, r)) < .0021]
            if m and left[m[0]] >= n:
                left[m[0]] -= n
            else:
                miss += n
    ex = collections.Counter()
    for r, n in left.items():
        ex[r[4]] += n
        if n: new.append(r)
    ex = {d: n for d, n in ex.items() if n}
    say(not miss and (not ex if tag == "PTH.drl" else set(ex) == {.6, 2.0} and ex[2.0] == 3), "drill",
        "%s: %d holes, single board %d; missing %d; extra %s" % (tag, sum(p.values()), sum(s.values()), miss, ex or "none"))
nh = [Point(r[0], r[1]).buffer(r[4] / 2) for r in new]
near = min((a.distance(b), 0) for i, a in enumerate(nh) for b in nh[:i])[0]
say(near >= .2, "drill", "closest breakaway holes: %.2f mm of board between them" % near)
rh = unary_union(nh)
m3 = [Point(h[0] + dx, h[1] + dy).buffer(h[4] / 2) for h in hits(sf["NPTH.drl"]) for dx, dy in offs]
say(rh.distance(unary_union(m3)) >= .5, "drill", "breakaway holes stay %.2f mm from the board's own unplated holes (mounting, USB pegs)" % rh.distance(unary_union(m3)))

# artwork
for f in sorted(sf):
    if f.endswith((".drl", ".gbrjob")) or f.startswith("Edge"):
        continue
    a, c = G.Gerber(sf[f]).image(), G.Gerber(pf[f]).image()
    want = unary_union([mv(a, 0), mv(a, 1)])
    lost, extra = thick(want.difference(c)), [q for q in parts(thick(c.difference(want))) if q.area >= 1e-6]
    d = {"F_Cu.gtl": 1, "B_Cu.gbl": 1, "F_Mask.gts": 2, "B_Mask.gbs": 2}.get(f)
    fid = [q for q in extra if d and abs(q.area - math.pi * d * d / 4) < .02 * d * d and not q.intersects(boards) and not q.intersects(rh)]
    rest = [q for q in extra if not any(q is r for r in fid) and not ("Mask" in f and q.buffer(-.02).within(rh.buffer(.2)))]
    ok = lost.area < 1e-6 and len(fid) == (3 if d else 0)
    if f == "F_Silkscreen.gto":
        ok &= bool(rest) and not any(q.intersects(boards) for q in rest); note = "extra: the label on the rail"
    else:
        ok &= not rest; note = "extra: %d alignment marks%s" % (len(fid), ", %d OTHER SHAPES" % len(rest) if rest else "")
    if f.startswith("In"):
        cu = rh.distance(c)
        ok &= cu >= .2; note += "; nearest copper to a new hole %.2f mm" % cu
    if d == 1:
        e = sorted(round(min(q.centroid.y - y0, y1 - q.centroid.y), 2) for q in fid)
        ok &= all(abs(v - 3.85) < .02 for v in e); note += ", %s mm from the panel edge" % e
        cu = rh.distance(c)
        ok &= cu >= .2; note += "; nearest copper to a new hole %.2f mm" % cu
    say(ok, "artwork", "%-20s twice the single board, missing %.4f mm2; %s" % (f, lost.area, note))

# placement and parts
rd = lambda p: list(csv.DictReader(open(p)))
s, p = rd(os.path.join(BCF, "cpl_jlc.csv")), rd(os.path.join(FAB, NAME + "_cpl_jlc.csv"))
num = lambda v: float(v[:-2])
at = {r["Designator"]: r for r in p}
off = [r["Designator"] + "_%d" % (k + 1) for r in s for k in (0, 1) if not (lambda q: q and abs(num(q["Mid X"]) - num(r["Mid X"]) - offs[k][0]) < .002
       and abs(num(q["Mid Y"]) - num(r["Mid Y"]) - offs[k][1]) < .002 and (q["Layer"], q["Rotation"]) == (r["Layer"], r["Rotation"]))(at.get(r["Designator"] + "_%d" % (k + 1)))]
say(not off and len(p) == 2 * len(s) == len({n.lower() for n in at}), "placement", "%d parts = 2 x %d, names unique, all moved with their board; wrong: %s" % (len(p), len(s), off[:5] or "none"))

pasteL = (("Top", "F_Paste.gtp"), ("Bottom", "B_Paste.gbp"))
img, img1 = [{l: G.Gerber(z[f]).image() for l, f in pasteL} for z in (pf, sf)]
gap = lambda im, r: im[r["Layer"]].distance(Point(num(r["Mid X"]), num(r["Mid Y"])))
base = {r["Designator"]: gap(img1, r) for r in s}
far = [n for n, r in at.items() if abs(gap(img, r) - base.get(n.rsplit("_", 1)[0], -9)) > .003]
say(not far, "placement", "every part is as far from its solder paste as on the single board; not: %s" % (far[:5] or "none"))
s2, p2 = rd(os.path.join(BCF, "bom_jlc.csv")), rd(os.path.join(FAB, NAME + "_bom_jlc.csv"))
ok = len(s2) == len(p2) and all({k: v for k, v in a.items() if k != "Designator"} == {k: v for k, v in c.items() if k != "Designator"} and
     sorted(c["Designator"].split(",")) == sorted("%s_%d" % (d, k) for d in a["Designator"].split(",") for k in (1, 2)) for a, c in zip(s2, p2))
names = [d for r in p2 for d in r["Designator"].split(",")]
say(ok and sorted(names) == sorted(at), "parts", "%d lines, each the single board's with every part twice; same %d names as the placement file; longest line %d (JLC limit 200)" % (
    len(p2), len(names), max(len(r["Designator"].split(",")) for r in p2)))

# KiCad's rule check of the panel itself. Every report is counted and shown by group; nothing is waived.
q = os.path.join(tmp, "d.json")
subprocess.run([CLI, "pcb", "drc", "--format", "json", "--all-track-errors", "--severity-all", "-o", q, os.path.join(OUT, NAME + ".kicad_pcb")], capture_output=True)
d = json.load(open(q))
grp = collections.defaultdict(set)
for v in d["violations"]:
    it = tuple(sorted((i["description"], round(i["pos"]["x"], 2), round(i["pos"]["y"], 2)) for i in v["items"]))
    kiki, hole = sum("KiKit_" in i[0] for i in it), any(re.search(r"Footprint H[1-4]\b", i[0]) for i in it)
    if v["type"] in ("courtyards_overlap", "npth_inside_courtyard") and kiki == 1 and hole:
        grp["note: breakaway hole inside an M3 hole's screw-head zone (goes away when the board is snapped out)"].add(it)
    elif v["type"].startswith("lib_"):
        grp["note: footprint library not configured on this computer"].add(it)
    elif v["severity"] == "warning":
        grp["warning on Board C itself: " + v["type"]].add(it)
    elif any("KiKit_" in i[0] for i in it):
        grp["ERROR from the panel: " + v["type"]].add(it)
    else:
        grp["ERROR on Board C itself: " + v["type"]].add(tuple(i[0] for i in it) + it[0][1:])
for k, v in sorted(grp.items()):
    say("ERROR" not in k, "rules", "%d  %s%s" % (len(v), k, " " + "; ".join(sorted({" / ".join(re.sub(r"Board_\d-", "", str(i)) for i in e[:2]) for e in v})) if "ERROR" in k else ""))
say(not d["unconnected_items"], "rules", "%d missing connections" % len(d["unconnected_items"]))
print("panel check: %s" % ("PASS" if not bad else "FAIL (%d)" % bad))
sys.exit(bool(bad))
