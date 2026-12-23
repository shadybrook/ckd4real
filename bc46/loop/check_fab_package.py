#!/usr/bin/env python3
"""BC46 gate fab_package: the files we send JLC are the board, nothing more and nothing less.

    python3 bc46/loop/check_fab_package.py <gen-dir> <fc|esc> <pkg-dir> [--twin DIR | --no-rerun]
                                           [--allow-opens] [--json out.json]

<pkg-dir> is the output of tools/fab_package.sh for <gen-dir>. The script re-runs itself under KiCad's Python
(pcbnew + shapely) through tools/kpy.py, so a plain python3 works. Checks:

  gerber_netlist  The Gerber copper (6 layers, read back by the parser below) plus the plated drill file form
                  copper islands. Every IPC-D-356 test point is placed on them:
                  - no short: no island carries two IPC-D-356 nets;
                  - IPC-D-356 nets == the board's pad nets (pcbnew) == the schematic netlist (netlist.xml);
                  - the Gerber pad clusters per net == pcbnew's own copper clusters per net, pad by pad.
                  Opens (a net in more than one cluster) FAIL unless --allow-opens; with it they must still be
                  the same opens pcbnew sees.
  cpl             Every CPL row is inverted with gen/jlc_rotations.csv back to a KiCad orientation and side, and
                  the footprint's own pad geometry is re-placed with it:
                  - the centroid lies on the part's paste (inside the hull of its paste-layer flashes);
                  - the mean of its paste flashes, re-placed, matches the paste Gerber (0.02 mm);
                  - its pin 1, re-placed, matches the copper Gerber's TO.P pin-1 flash (0.02 mm), so a wrong
                    rotation or a wrong bottom mirror fails;
                  - the Layer matches the paste layer the part's paste is on.
  bom             BOM refs == the board's fitted footprints == CPL refs, each once; footprint, value and LCSC
                  match the board.
  repro           fab_package.sh is run a second time (or --twin DIR is used) and every file is compared after
                  masking timestamps. Everything JLC gets (Gerber, drill, IPC-D-356, pos, CPL, BOM, zip, PDFs) must
                  be byte-identical.
  repro_archive   The STEP (not sent to JLC), which KiCad 10.0.8 numbers in run-dependent order: compared
                  canonically, as the same multiset of entities once the #ids are stripped, and labelled so.
                  (No IPC-2581 in the package: the owner dropped it on 22 Dec 2026, because KiCad 10.0.8 gives
                  component outline rectangles a run-dependent orientation in it. A stray one fails 'repro'.)
Exit 0 = PASS. No network, no uploads.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
B46 = os.path.dirname(HERE)
KPY_PY = os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")

try:
    import pcbnew  # noqa: F401
    import shapely  # noqa: F401
except ImportError:
    if os.environ.get("BC46_FAB_CHECK_REEXEC"):
        raise
    env = dict(os.environ, BC46_FAB_CHECK_REEXEC="1")
    r = subprocess.run([KPY_PY, os.path.join(B46, "tools", "kpy.py"), os.path.abspath(__file__)] + sys.argv[1:],
                       env=env, stderr=subprocess.PIPE, text=True)
    sys.stderr.write("".join(l for l in r.stderr.splitlines(True)
                             if 'assert ""traits""' not in l and not l.startswith("Overflow converting") and l.strip()))
    sys.exit(r.returncode)

import pcbnew
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely.validation import make_valid

POS_TOL = 0.02     # mm: CPL re-placement vs Gerber
MATCH_TOL = 0.01   # mm: IPC-D-356 point vs board pad / drill hit


def natkey(ref):
    m = re.match(r"([A-Za-z_]+)(\d+)(.*)", ref)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (ref, 0, "")


# ============================================================== Gerber RS-274X reader (KiCad 10 subset + spec basics)
def _polygonal(g):
    if g.is_empty:
        return g
    if not g.is_valid:
        g = make_valid(g)
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    if hasattr(g, "geoms"):
        return unary_union([x for x in g.geoms if x.geom_type in ("Polygon", "MultiPolygon")])
    return Polygon()


def _arc_points(p0, p1, c, cw, seg=0.02):
    r0 = math.hypot(p0[0] - c[0], p0[1] - c[1])
    a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
    a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
    if cw:
        span = (a0 - a1) % (2 * math.pi)
    else:
        span = (a1 - a0) % (2 * math.pi)
    if span < 1e-9:
        span = 2 * math.pi          # start == end: full circle (multi-quadrant mode)
    n = max(8, int(abs(span) * max(r0, 1e-6) / seg) + 1)
    pts = []
    for i in range(1, n + 1):
        a = a0 - span * i / n if cw else a0 + span * i / n
        pts.append((c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a)))
    pts[-1] = p1
    return pts


class Gerber:
    """Reads a Gerber file into dark/clear geometry plus per-object attribute records."""

    def __init__(self, path):
        self.path = path
        self.tf = {}
        self.apertures = {}
        self.macros = {}
        self.objects = []      # dict(kind, ap, x, y, attrs, geom, dark)
        self.dec = 6
        self.unit = 1.0
        self._parse(open(path).read())

    # ---- macros
    @staticmethod
    def _eval(expr, var):
        e = re.sub(r"\$(\d+)", lambda m: repr(var.get(int(m.group(1)), 0.0)), expr.strip()).replace("x", "*").replace("X", "*")
        if not re.fullmatch(r"[0-9.eE+\-*/() ]*", e):
            raise ValueError("bad macro expression %r in %s" % (expr, "macro"))
        return float(eval(e, {"__builtins__": {}}, {})) if e.strip() else 0.0

    def _macro_shape(self, name, params):
        var = {i + 1: v for i, v in enumerate(params)}
        geom = Polygon()
        for st in self.macros[name]:
            st = st.strip()
            if not st or st.startswith("0"):
                continue
            m = re.fullmatch(r"\$(\d+)=(.*)", st)
            if m:
                var[int(m.group(1))] = self._eval(m.group(2), var)
                continue
            a = [self._eval(x, var) for x in st.split(",")]
            code, exp = int(a[0]), a[1]
            if code == 1:
                d, cx, cy = a[2], a[3], a[4]
                rot = a[5] if len(a) > 5 else 0.0
                g = affinity.rotate(Point(cx, cy).buffer(d / 2, quad_segs=16), rot, origin=(0, 0))
            elif code == 20:
                w, xs, ys, xe, ye, rot = a[2:8]
                ln = LineString([(xs, ys), (xe, ye)])
                g = affinity.rotate(ln.buffer(w / 2, cap_style="flat") if ln.length > 0 else Polygon(), rot, origin=(0, 0))
            elif code == 21:
                w, h, cx, cy, rot = a[2:7]
                g = affinity.rotate(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), rot, origin=(0, 0))
            elif code == 4:
                n = int(a[2])
                pts = [(a[3 + 2 * i], a[4 + 2 * i]) for i in range(n + 1)]
                rot = a[3 + 2 * (n + 1)]
                g = affinity.rotate(_polygonal(Polygon(pts)), rot, origin=(0, 0))
            elif code == 5:
                n, cx, cy, d, rot = int(a[2]), a[3], a[4], a[5], a[6]
                pts = [(cx + d / 2 * math.cos(2 * math.pi * i / n), cy + d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
                g = affinity.rotate(Polygon(pts), rot, origin=(0, 0))
            else:
                raise ValueError("%s: macro primitive %d not supported" % (self.path, code))
            geom = geom.union(g) if exp >= 0.5 else geom.difference(g)
        return geom

    def _aperture(self, text):
        m = re.fullmatch(r"ADD(\d+)([A-Za-z_.$][^,]*)(?:,(.*))?", text)
        num, kind, par = int(m.group(1)), m.group(2), m.group(3)
        p = [float(x) for x in par.split("X")] if par else []
        p = [v * self.unit for v in p] if kind in ("C", "R", "O", "P") else p
        if kind == "C":
            g = Point(0, 0).buffer(p[0] / 2, quad_segs=16)
            info = ("C", p[0])
        elif kind == "R":
            g = box(-p[0] / 2, -p[1] / 2, p[0] / 2, p[1] / 2)
            info = ("R", p[0], p[1])
        elif kind == "O":
            w, h = p[0], p[1]
            if w >= h:
                g = LineString([(-(w - h) / 2, 0), ((w - h) / 2, 0)]).buffer(h / 2, quad_segs=16) if w > h else Point(0, 0).buffer(h / 2)
            else:
                g = LineString([(0, -(h - w) / 2), (0, (h - w) / 2)]).buffer(w / 2, quad_segs=16)
            info = ("O", w, h)
        elif kind == "P":
            d, n = p[0], int(round(p[1] / self.unit))
            rot = p[2] / self.unit if len(p) > 2 else 0.0
            g = Polygon([(d / 2 * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                          d / 2 * math.sin(math.radians(rot) + 2 * math.pi * i / n)) for i in range(n)])
            info = ("P", d)
        elif kind in self.macros:
            g = self._macro_shape(kind, p)
            if self.unit != 1.0:
                g = affinity.scale(g, self.unit, self.unit, origin=(0, 0))
            info = ("M", kind)
        else:
            raise ValueError("%s: aperture type %s not supported" % (self.path, kind))
        self.apertures[num] = (g, info)

    # ---- body
    def _parse(self, text):
        tokens = []
        i, n = 0, len(text)
        while i < n:
            c = text[i]
            if c in " \r\n\t":
                i += 1
            elif c == "%":
                j = text.index("%", i + 1)
                tokens.append(("X", text[i + 1:j]))
                i = j + 1
            else:
                j = text.index("*", i)
                tokens.append(("W", text[i:j].strip()))
                i = j + 1
        x = y = 0.0
        interp, region, dark = "G01", False, True
        cur_ap = None
        attrs = {}
        contour, contours = [], []
        for kind, body in tokens:
            if kind == "X":
                stmts = [s.strip() for s in body.split("*") if s.strip()]
                if not stmts:
                    continue
                s0 = stmts[0]
                if s0.startswith("FS"):
                    m = re.search(r"X(\d)(\d)", s0)
                    self.dec = int(m.group(2))
                elif s0.startswith("MO"):
                    self.unit = 25.4 if s0 == "MOIN" else 1.0
                elif s0.startswith("AM"):
                    self.macros[s0[2:]] = stmts[1:]
                elif s0.startswith("AD"):
                    self._aperture(s0)
                elif s0 == "LPD":
                    dark = True
                elif s0 == "LPC":
                    dark = False
                elif s0.startswith("TF."):
                    k, _, v = s0[3:].partition(",")
                    self.tf[k] = v
                elif s0.startswith("TO."):
                    k, _, v = s0[3:].partition(",")
                    attrs[k] = v
                elif s0.startswith("TD"):
                    k = s0[3:] if len(s0) > 2 else ""
                    if k:
                        attrs.pop(k.lstrip("."), None)
                    else:
                        attrs = {}
                elif s0.startswith(("SR", "AB")) and s0 not in ("SR", "SRX1Y1I0J0"):
                    raise ValueError("%s: %s (step-repeat / aperture block) not supported" % (self.path, s0))
                elif s0.startswith(("LM", "LR", "LS")) and s0 not in ("LMN", "LR0", "LR0.0", "LS1", "LS1.0"):
                    raise ValueError("%s: %s (mirror/rotate/scale) not supported" % (self.path, s0))
                continue
            w = body
            if not w or w.startswith("G04"):
                continue
            if w in ("M02", "M00"):
                break
            for g in re.findall(r"G0?(\d+)", w):
                g = int(g)
                if g in (1, 2, 3):
                    interp = "G0%d" % g
                elif g == 36:
                    region, contours, contour = True, [], []
                elif g == 37:
                    if len(contour) > 2:
                        contours.append(contour)
                    geom = _polygonal(unary_union([_polygonal(Polygon(c)) for c in contours])) if contours else Polygon()
                    self.objects.append(dict(kind="region", ap=None, x=None, y=None, attrs=dict(attrs), geom=geom, dark=dark))
                    region, contours, contour = False, [], []
                elif g in (74, 75, 70, 71, 90, 91, 54, 55):
                    pass
            w2 = re.sub(r"G0?\d+", "", w)
            m = re.fullmatch(r"(?:X([+-]?\d+))?(?:Y([+-]?\d+))?(?:I([+-]?\d+))?(?:J([+-]?\d+))?(?:D0?(\d+))?", w2)
            if not m:
                raise ValueError("%s: cannot read %r" % (self.path, w))
            sx, sy, si, sj, sd = m.groups()
            scale = self.unit / 10 ** self.dec
            nx = int(sx) * scale if sx is not None else x
            ny = int(sy) * scale if sy is not None else y
            ii = int(si) * scale if si is not None else 0.0
            jj = int(sj) * scale if sj is not None else 0.0
            if sd is None:
                continue
            d = int(sd)
            if d >= 10:
                cur_ap = d
                continue
            if d == 1:
                if interp == "G01":
                    pts = [(nx, ny)]
                else:
                    pts = _arc_points((x, y), (nx, ny), (x + ii, y + jj), interp == "G02")
                if region:
                    if not contour:
                        contour = [(x, y)]
                    contour.extend(pts)
                else:
                    g, info = self.apertures[cur_ap]
                    path = [(x, y)] + pts
                    if info[0] == "C":
                        ln = LineString(path)
                        geom = ln.buffer(info[1] / 2, quad_segs=16) if ln.length > 0 else Point(x, y).buffer(info[1] / 2)
                    elif info[0] == "R" and interp == "G01":
                        geom = unary_union([affinity.translate(g, px, py) for px, py in path]).convex_hull
                    else:
                        raise ValueError("%s: stroke with aperture %s" % (self.path, info))
                    self.objects.append(dict(kind="stroke", ap=cur_ap, x=nx, y=ny, attrs=dict(attrs), geom=geom, dark=dark))
            elif d == 2:
                if region and len(contour) > 2:
                    contours.append(contour)
                contour = []
            elif d == 3:
                g, info = self.apertures[cur_ap]
                self.objects.append(dict(kind="flash", ap=cur_ap, x=nx, y=ny, attrs=dict(attrs),
                                         geom=affinity.translate(g, nx, ny), dark=dark))
            x, y = nx, ny

    def image(self):
        """The final image: dark and clear objects applied in file order."""
        out, run, run_dark = Polygon(), [], True
        def flush(out, run, run_dark):
            if not run:
                return out
            u = unary_union(run)
            return out.union(u) if run_dark else out.difference(u)
        for o in self.objects:
            if o["dark"] != run_dark:
                out = flush(out, run, run_dark)
                run, run_dark = [], o["dark"]
            run.append(o["geom"])
        return _polygonal(flush(out, run, run_dark))


def read_excellon(path):
    tf, tools, hits = {}, {}, []
    unit = 1.0
    cur = None
    header = True
    for line in open(path):
        s = line.strip()
        m = re.match(r";\s*#@!\s*TF\.(\w+),(.*)", s)
        if m:
            tf[m.group(1)] = m.group(2)
            continue
        if not s or s.startswith(";"):
            continue
        if s in ("INCH",) or s.startswith("INCH"):
            unit = 25.4
        if s.startswith("METRIC"):
            unit = 1.0
        if s == "%":
            header = False
            continue
        m = re.fullmatch(r"T(\d+)C([\d.]+)", s)
        if m:
            tools[int(m.group(1))] = float(m.group(2)) * unit
            continue
        if header:
            continue
        m = re.fullmatch(r"T(\d+)", s)
        if m:
            cur = int(m.group(1))
            continue
        m = re.fullmatch(r"X([+-]?[\d.]+)Y([+-]?[\d.]+)(?:G85X([+-]?[\d.]+)Y([+-]?[\d.]+))?", s)
        if m:
            x0, y0 = float(m.group(1)) * unit, float(m.group(2)) * unit
            if m.group(3):
                hits.append((x0, y0, float(m.group(3)) * unit, float(m.group(4)) * unit, tools[cur]))
            else:
                hits.append((x0, y0, x0, y0, tools[cur]))
            continue
        if s in ("G90", "G05", "M30", "FMAT,2", "M48", "G00", "M15", "M16", "M17"):
            continue
        if re.fullmatch(r"(G01|G00)?X.*", s):
            raise ValueError("%s: routed drill mode not supported: %s" % (path, s))
    return tf, hits


def read_d356(path):
    names, units, recs = {}, 0.0001 * 25.4, []
    for line in open(path):
        if line.startswith("P  NNAME"):
            k, _, v = line[3:].rstrip("\n").partition(" ")
            names[k.strip()[5:]] = v.strip()      # "P  NNAMEM0000 <long name>": records carry "M0000"
        elif line.startswith("P  UNITS"):
            u = line.split()
            if u[2] == "CUST" and u[3] == "1":
                units = 0.001          # mm with 3 decimals
            elif u[2] == "CUST" and u[3] == "2":
                units = 0.0001 * 25.4  # inch, 4 decimals (degrees)
        elif line[:3] in ("317", "327", "367"):
            net = line[3:17].strip()
            net = names.get(net, net)
            ref = line[20:26].strip()
            pin = line[27:31].strip()
            m = re.search(r"(?:D(\d{4})([PU]))?A(\d\d)X([+-]\d{6})Y([+-]\d{6})", line[31:])
            if not m:
                raise ValueError("cannot read IPC-D-356 line: %r" % line)
            recs.append(dict(op=line[:3], net=net, ref=ref, pin=pin,
                             hole=int(m.group(1)) * units if m.group(1) else 0.0, plated=m.group(2) == "P",
                             access=int(m.group(3)), x=int(m.group(4)) * units, y=int(m.group(5)) * units))
    return recs


# ============================================================== board side (pcbnew)
def board_model(pcb_path):
    board = pcbnew.LoadBoard(pcb_path)
    cu = [board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack()]
    fitted, pads = {}, []
    for f in board.GetFootprints():
        a = f.GetAttributes()
        bottom = f.IsFlipped()
        fp = dict(ref=f.GetReference(), fp=str(f.GetFPID().GetLibItemName()), value=f.GetValue(),
                  bottom=bottom, theta=f.GetOrientationDegrees(),
                  fields={fl.GetName(): fl.GetText() for fl in f.GetFields()}, pads=[],
                  fitted=not (a & pcbnew.FP_EXCLUDE_FROM_BOM) and not f.IsDNP())
        paste_layer = pcbnew.B_Paste if bottom else pcbnew.F_Paste
        cu_layer = pcbnew.B_Cu if bottom else pcbnew.F_Cu
        for p in f.Pads():
            rel = p.GetFPRelativePosition()
            lx, ly = rel.x / 1e6, rel.y / 1e6
            if bottom:
                ly = -ly                # back to the footprint's library frame (KiCad flips y, then rotates)
            fp["pads"].append(dict(num=p.GetNumber(), lx=lx, ly=ly, paste=p.IsOnLayer(paste_layer),
                                   outer=p.IsOnLayer(cu_layer), th=p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))
            # unnumbered copper pads too (fiducials; not unplated holes): IPC-D-356 lists them, so the board side must
            if any(p.IsOnLayer(board.GetLayerID(n)) for n in cu) and \
                    (p.GetNumber() or p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH):
                pos = p.GetPosition()
                pads.append(dict(ref=fp["ref"], pin=p.GetNumber(), x=pos.x / 1e6, y=-pos.y / 1e6,
                                 net=p.GetNetname(), item=p))
        if fp["fitted"]:
            fitted[fp["ref"]] = fp
    # pcbnew's own copper clusters, pad by pad
    conn = board.GetConnectivity()
    key_of = {}
    for i, pd in enumerate(pads):
        key_of[pd["item"].m_Uuid.AsString()] = i
    parent = list(range(len(pads)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i, pd in enumerate(pads):
        if not pd["net"]:
            continue
        for it in conn.GetConnectedItems(pd["item"]):
            if it.GetClass() == "PAD":
                j = key_of.get(it.m_Uuid.AsString())
                if j is not None:
                    parent[find(i)] = find(j)
    for i, pd in enumerate(pads):
        pd["cluster"] = find(i)
        del pd["item"]
    return dict(cu=cu, fitted=fitted, pads=pads)


def schematic_nets(xml_path):
    import xml.etree.ElementTree as ET
    out = {}
    for net in ET.parse(xml_path).getroot().iter("net"):
        for node in net.iter("node"):
            out[(node.get("ref"), node.get("pin"))] = net.get("name")
    return out


# ============================================================== checks
class Report:
    def __init__(self):
        self.sections = {}

    def add(self, sec, ok, msg):
        s = self.sections.setdefault(sec, dict(fail=[], info=[]))
        (s["info"] if ok else s["fail"]).append(msg)

    def status(self, sec):
        return "FAIL" if self.sections.get(sec, {}).get("fail") else "PASS"


def find_one(d, pattern):
    hits = sorted(f for f in os.listdir(d) if re.search(pattern, f))
    return os.path.join(d, hits[0]) if len(hits) == 1 else None


def load_gerbers(gdir):
    out = {}
    for f in sorted(os.listdir(gdir)):
        if not re.search(r"\.(g[tbml]\w|g\d+|gbr)$", f):
            continue
        g = Gerber(os.path.join(gdir, f))
        out[f] = g
    return out


class HoleIndex:
    """Drill hits by position. The cells are floor-indexed and searched with integer neighbours, so every hit within
    MATCH_TOL is found. (Until 23 Dec 2026 the cells came from round(x +- 0.01, 2), which skips a cell when x sits on
    a half-grid value: a via 0.0014 mm from its test point was reported as having no drill.)"""
    CELL = 2 * MATCH_TOL       # over MATCH_TOL, so one neighbour each way always covers the tolerance

    def __init__(self, holes):
        self.cells = defaultdict(list)
        for (x0, y0, x1, y1, d, hid) in holes:
            self.cells[self.cell(x0, y0)].append((x0, y0, hid))

    def cell(self, x, y):
        return math.floor(x / self.CELL), math.floor(y / self.CELL)

    def nearest(self, x, y):
        """The id of the nearest hit within MATCH_TOL, or None."""
        cx, cy = self.cell(x, y)
        best = min(((math.hypot(hx - x, hy - y), hid) for i in (-1, 0, 1) for j in (-1, 0, 1)
                    for (hx, hy, hid) in self.cells.get((cx + i, cy + j), ())), default=None)
        return best[1] if best and best[0] <= MATCH_TOL else None


def schematic_name(net):
    """A PCB / IPC-D-356 net name as the schematic netlist writes it: KiCad stores a literal '/' as {slash} on the
    board (a bare '/' there separates sheet paths) and as '/' in netlist.xml. Only this one escape is undone."""
    return net.replace("{slash}", "/")


def check_gerber_netlist(rep, bm, gerbers, drills, d356, sch, allow_opens):
    S = "gerber_netlist"
    ncu = len(bm["cu"])
    copper = {}
    for f, g in gerbers.items():
        ff = g.tf.get("FileFunction", "")
        m = re.match(r"Copper,L(\d+),", ff)
        if m:
            copper[int(m.group(1))] = g
    if sorted(copper) != list(range(1, ncu + 1)):
        rep.add(S, False, "copper Gerbers for layers %s, board has %d" % (sorted(copper), ncu))
        return
    # islands per layer
    nodes, trees = [], {}
    for L in range(1, ncu + 1):
        img = copper[L].image()
        geoms = list(img.geoms) if isinstance(img, MultiPolygon) else ([img] if not img.is_empty else [])
        base = len(nodes)
        nodes += [("L", L, i) for i in range(len(geoms))]
        trees[L] = (STRtree(geoms), geoms, base)
        rep.add(S, True, "L%d: %d copper islands, %.1f mm2" % (L, len(geoms), img.area))
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def union(a, b):
        parent[find(a)] = find(b)
    # plated holes join every layer of their span they touch
    holes = []
    for tf, hits in drills:
        ff = tf.get("FileFunction", "")
        m = re.match(r"Plated,(\d+),(\d+),", ff)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        for (x0, y0, x1, y1, d) in hits:
            hid = ("H", len(holes))
            holes.append((x0, y0, x1, y1, d, hid))
            shape = (LineString([(x0, y0), (x1, y1)]) if (x0, y0) != (x1, y1) else Point(x0, y0)).buffer(d / 2 * 0.9)
            find(hid)
            for L in range(a, b + 1):
                tree, geoms, base = trees[L]
                for k in tree.query(shape, predicate="intersects"):
                    union(hid, ("I", base + int(k)))
    rep.add(S, True, "%d plated holes" % len(holes))
    hole_index = HoleIndex(holes)
    # IPC-D-356 points onto the copper
    pts = []
    for r in d356:
        if r["op"] == "367":
            continue
        node = None
        if r["op"] == "317":
            node = hole_index.nearest(r["x"], r["y"])
            if node is None:      # slots (G85): the test point is on the slot, not at its start
                for (x0, y0, x1, y1, d, hid) in holes:
                    if (x0, y0) != (x1, y1) and LineString([(x0, y0), (x1, y1)]).distance(Point(r["x"], r["y"])) <= MATCH_TOL:
                        node = hid
                        break
            if node is None:
                rep.add(S, False, "IPC-D-356 hole %s-%s (%s) at %.3f,%.3f has no plated drill hit" %
                        (r["ref"], r["pin"], r["net"], r["x"], r["y"]))
                continue
        else:
            L = 1 if r["access"] == 1 else (ncu if r["access"] == ncu else None)
            if L is None:
                rep.add(S, False, "IPC-D-356 %s-%s: access A%02d is not an outer layer" % (r["ref"], r["pin"], r["access"]))
                continue
            tree, geoms, base = trees[L]
            hit = [int(k) for k in tree.query(Point(r["x"], r["y"]), predicate="intersects")]
            if not hit:
                hit = [int(k) for k in tree.query(Point(r["x"], r["y"]).buffer(0.01), predicate="intersects")]
            if not hit:
                rep.add(S, False, "IPC-D-356 pad %s-%s (%s) at %.3f,%.3f L%d is not on copper" %
                        (r["ref"], r["pin"], r["net"], r["x"], r["y"], L))
                continue
            node = ("I", base + hit[0])
        r["node"] = node
        pts.append(r)
    # shorts
    nets_on = defaultdict(set)
    for r in pts:
        net = r["net"] if r["net"] != "N/C" else "N/C:%s-%s@%.3f,%.3f" % (r["ref"], r["pin"], r["x"], r["y"])
        nets_on[find(r["node"])].add(net)
    shorts = [sorted(v) for v in nets_on.values() if len(v) > 1]
    for s in shorts:
        rep.add(S, False, "SHORT in the Gerber copper between nets %s" % ", ".join(s[:6]))
    rep.add(S, True, "%d IPC-D-356 points placed on copper, %d shorts" % (len(pts), len(shorts)))
    # IPC nets vs board pads vs schematic
    bpads = defaultdict(list)
    for p in bm["pads"]:
        bpads[(p["ref"], p["pin"])].append(p)
    # undoing {slash} must not make two different board nets look like one schematic net
    by_name = defaultdict(set)
    for net in {p["net"] for p in bm["pads"]} | {r["net"] for r in pts}:
        by_name[schematic_name(net)].add(net)
    for name, nets in sorted(by_name.items()):
        if len(nets) > 1:
            rep.add(S, False, "board nets %s are both '%s' in the schematic netlist" % (sorted(nets), name))
    matched, used = [], set()
    for r in pts:
        if r["ref"] == "VIA":
            continue
        cand = [p for p in bpads.get((r["ref"], r["pin"]), [])
                if math.hypot(p["x"] - r["x"], p["y"] - r["y"]) <= MATCH_TOL and id(p) not in used]
        if not cand:
            rep.add(S, False, "IPC-D-356 %s-%s at %.3f,%.3f has no board pad there" % (r["ref"], r["pin"], r["x"], r["y"]))
            continue
        p = cand[0]
        used.add(id(p))
        bnet = p["net"] or "N/C"
        if bnet != r["net"]:
            rep.add(S, False, "net of %s-%s: IPC-D-356 %s, board %s" % (r["ref"], r["pin"], r["net"], bnet))
        snet = sch.get((r["ref"], r["pin"]))
        if snet is not None and snet != schematic_name(r["net"]):
            rep.add(S, False, "net of %s-%s: IPC-D-356 %s, schematic netlist %s" % (r["ref"], r["pin"], r["net"], snet))
        matched.append((r, p))
    missing = [p for p in bm["pads"] if id(p) not in used and p["net"]]
    for p in missing[:20]:
        rep.add(S, False, "board pad %s-%s (%s) is missing from IPC-D-356" % (p["ref"], p["pin"], p["net"]))
    sch_missing = [k for k in sch if k not in bpads]
    for k in sch_missing[:20]:
        # a single-pin no-connect net with no pad changes no copper: noted, not failed
        nc = sch[k].startswith("unconnected-") and sum(1 for v in sch.values() if v == sch[k]) == 1
        rep.add(S, nc, "%sschematic pin %s-%s (%s) has no board pad" % ("NOTE " if nc else "", k[0], k[1], sch[k]))
    rep.add(S, True, "%d pads: IPC-D-356 net == board net%s" % (len(matched), " == schematic net" if sch else ""))
    # clusters per net: Gerber vs pcbnew
    g_part, b_part = defaultdict(lambda: defaultdict(set)), defaultdict(lambda: defaultdict(set))
    for r, p in matched:
        if r["net"] == "N/C":
            continue
        k = (r["ref"], r["pin"], round(r["x"], 2), round(r["y"], 2))
        g_part[r["net"]][find(r["node"])].add(k)
        b_part[r["net"]][p["cluster"]].add(k)
    diff_nets, opens_g, opens_b = [], 0, 0
    for net in sorted(set(g_part) | set(b_part)):
        gs = sorted(sorted(v) for v in g_part[net].values())
        bs = sorted(sorted(v) for v in b_part[net].values())
        opens_g += max(0, len(gs) - 1)
        opens_b += max(0, len(bs) - 1)
        if gs != bs:
            diff_nets.append(net)
            rep.add(S, False, "net %s: Gerber copper makes %d pad clusters, pcbnew %d (%s)" %
                    (net, len(gs), len(bs), "; ".join(",".join("%s-%s" % (a, b) for a, b, _, _ in c[:4]) for c in gs[:3])))
        elif len(gs) > 1:
            rep.add(S, allow_opens, "OPEN net %s: %d pad clusters (same in Gerber and pcbnew): %s" %
                    (net, len(gs), " | ".join(",".join("%s-%s" % (a, b) for a, b, _, _ in c[:3]) for c in gs)))
    rep.add(S, True, "pad clusters: Gerber == pcbnew on %d of %d nets; opens Gerber %d, pcbnew %d" %
            (len(g_part) - len(diff_nets), len(g_part), opens_g, opens_b))


def place(lx, ly, theta, bottom):
    """Footprint library frame (KiCad, y down) -> Gerber-frame offset (mm, y up)."""
    if bottom:
        ly = -ly
    a = math.radians(theta)
    kx = lx * math.cos(a) + ly * math.sin(a)
    ky = -lx * math.sin(a) + ly * math.cos(a)
    return kx, -ky


def read_rotations(path):
    rot = {}
    with open(path) as fh:
        for row in csv.DictReader(l for l in fh if l.strip() and not l.startswith("#")):
            rot[row["footprint"].strip()] = (float(row["rotation"]), float(row["offset_x_mm"]), float(row["offset_y_mm"]))
    return rot


def mm(v):
    return float(re.sub(r"mm$", "", v.strip()))


def check_cpl(rep, bm, gerbers, cpl_rows, rot, ncu):
    S = "cpl"
    paste = {"Top": None, "Bottom": None}
    pin1 = {"Top": None, "Bottom": None}
    for f, g in gerbers.items():
        ff = g.tf.get("FileFunction", "")
        if ff.startswith("Paste,Top"):
            paste["Top"] = g
        elif ff.startswith("Paste,Bot"):
            paste["Bottom"] = g
        elif ff == "Copper,L1,Top":
            pin1["Top"] = g
        elif ff == "Copper,L%d,Bot" % ncu:
            pin1["Bottom"] = g
    if None in paste.values() or None in pin1.values():
        rep.add(S, False, "paste or outer copper Gerber missing")
        return
    pflash = {side: defaultdict(list) for side in paste}
    pother = {side: defaultdict(list) for side in paste}
    for side, g in paste.items():
        for o in g.objects:
            ref = o["attrs"].get("C")
            if not ref:
                continue
            (pflash if o["kind"] == "flash" else pother)[side][ref].append(o)
    cflash = {side: defaultdict(list) for side in pin1}
    for side, g in pin1.items():
        for o in g.objects:
            if o["kind"] == "flash" and "P" in o["attrs"]:
                ref, _, pin = o["attrs"]["P"].partition(",")
                cflash[side][(ref, pin.split(",")[0])].append(o)
    nok = 0
    for row in cpl_rows:
        ref = row["Designator"]
        fp = bm["fitted"].get(ref)
        if fp is None:
            rep.add(S, False, "%s: in the CPL but not a fitted footprint" % ref)
            continue
        side = row["Layer"].strip().capitalize()
        if side not in ("Top", "Bottom"):
            rep.add(S, False, "%s: Layer '%s'" % (ref, row["Layer"]))
            continue
        other = "Bottom" if side == "Top" else "Top"
        if ref in pflash[other] and ref not in pflash[side]:
            rep.add(S, False, "%s: CPL Layer %s but its paste is on the %s" % (ref, side, other.lower()))
            continue
        if fp["fp"] not in rot:
            rep.add(S, False, "%s: footprint %s has no row in jlc_rotations.csv" % (ref, fp["fp"]))
            continue
        corr, ox, oy = rot[fp["fp"]]
        R = float(row["Rotation"])
        bottom = side == "Bottom"
        theta = (180.0 - (R - corr)) if bottom else (R - corr)
        midx, midy = mm(row["Mid X"]), mm(row["Mid Y"])
        dx, dy = place(ox, oy, theta, bottom)
        orgx, orgy = midx - dx, midy - dy
        bad = []
        # paste
        fl = pflash[side].get(ref, [])
        lp = [p for p in fp["pads"] if p["paste"]]
        if pother[side].get(ref):
            bad.append("paste drawn as regions/strokes, not flashes")
        if len(fl) != len(lp) or not fl:
            bad.append("paste Gerber has %d flashes, footprint %d paste pads" % (len(fl), len(lp)))
        else:
            gx = sum(o["x"] for o in fl) / len(fl)
            gy = sum(o["y"] for o in fl) / len(fl)
            mx, my = place(sum(p["lx"] for p in lp) / len(lp), sum(p["ly"] for p in lp) / len(lp), theta, bottom)
            err = math.hypot(orgx + mx - gx, orgy + my - gy)
            if err > POS_TOL:
                bad.append("re-placed paste centre is %.3f mm from the paste Gerber" % err)
            # solder pads = paste flashes + the part's plated-through pads (no paste: e.g. the USB-C shell legs)
            th = {p["num"] for p in fp["pads"] if p["outer"] and not p["paste"] and p["num"] and p["th"]}
            shapes = [o["geom"] for o in fl] + [o["geom"] for n in th for o in cflash[side].get((ref, n), [])]
            hull = unary_union(shapes).convex_hull.buffer(0.05)
            if not hull.contains(Point(midx, midy)):
                bad.append("centroid %.3f,%.3f is off the part's solder pads" % (midx, midy))
            elif th and not unary_union([o["geom"] for o in fl]).convex_hull.buffer(0.05).contains(Point(midx, midy)):
                rep.add(S, True, "%s: centroid lies between its paste and its through-hole pads %s (body centre)" %
                        (ref, ",".join(sorted(th, key=natkey))))
        # pin 1
        nums = sorted({p["num"] for p in fp["pads"] if p["num"] and p["outer"]}, key=natkey)
        p1 = "1" if "1" in nums else (nums[0] if nums else None)
        if p1 is None:
            bad.append("no numbered pad")
        else:
            cand = cflash[side].get((ref, p1), [])
            loc = [p for p in fp["pads"] if p["num"] == p1 and p["outer"]]
            if not cand:
                bad.append("no TO.P pin-%s flash in the %s copper Gerber" % (p1, side.lower()))
            else:
                worst = 0.0
                for p in loc:
                    ex, ey = place(p["lx"], p["ly"], theta, bottom)
                    worst = max(worst, min(math.hypot(orgx + ex - o["x"], orgy + ey - o["y"]) for o in cand))
                if worst > POS_TOL:
                    bad.append("pin %s re-placed with Rotation %s lands %.3f mm from its pad" %
                               (p1, row["Rotation"], worst))
        if bad:
            rep.add(S, False, "%s (%s, %s): %s" % (ref, fp["fp"], side, "; ".join(bad)))
        else:
            nok += 1
    rep.add(S, True, "%d of %d CPL rows: centroid on paste, paste and pin 1 re-placed within %.2f mm" %
            (nok, len(cpl_rows), POS_TOL))


def check_bom(rep, bm, bom_rows, cpl_rows):
    S = "bom"
    fitted = bm["fitted"]
    seen = defaultdict(int)
    for row in bom_rows:
        refs = [r.strip() for r in row["Designator"].split(",") if r.strip()]
        if not re.fullmatch(r"C\d+", row["LCSC"].strip()):
            rep.add(S, False, "BOM line %s: LCSC '%s'" % (row["Designator"], row["LCSC"]))
        for r in refs:
            seen[r] += 1
            f = fitted.get(r)
            if f is None:
                continue
            if f["fp"] != row["Footprint"]:
                rep.add(S, False, "%s: BOM footprint %s, board %s" % (r, row["Footprint"], f["fp"]))
            if f["value"] != row["Comment"]:
                rep.add(S, False, "%s: BOM comment '%s', board value '%s'" % (r, row["Comment"], f["value"]))
            if "LCSC" in f["fields"] and f["fields"]["LCSC"] != row["LCSC"]:
                rep.add(S, False, "%s: BOM LCSC %s, board field %s" % (r, row["LCSC"], f["fields"]["LCSC"]))
    for r, n in sorted(seen.items(), key=lambda kv: natkey(kv[0])):
        if n > 1:
            rep.add(S, False, "%s is in the BOM %d times" % (r, n))
    bom_refs, fit_refs = set(seen), set(fitted)
    cpl_refs = [r["Designator"] for r in cpl_rows]
    for r in sorted(fit_refs - bom_refs, key=natkey):
        rep.add(S, False, "fitted %s (%s) is missing from the BOM" % (r, fitted[r]["fp"]))
    for r in sorted(bom_refs - fit_refs, key=natkey):
        rep.add(S, False, "BOM has %s, which is not a fitted footprint" % r)
    for r in sorted(fit_refs - set(cpl_refs), key=natkey):
        rep.add(S, False, "fitted %s is missing from the CPL" % r)
    for r in sorted({r for r in cpl_refs if cpl_refs.count(r) > 1}, key=natkey):
        rep.add(S, False, "%s is in the CPL %d times" % (r, cpl_refs.count(r)))
    rep.add(S, True, "BOM %d refs on %d lines, board %d fitted, CPL %d rows" %
            (len(bom_refs), len(bom_rows), len(fit_refs), len(cpl_refs)))


# ---- reproducibility
TS = [
    (rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:?\d{2}|Z)?", b"<TS>"),
    (rb"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", b"<TS>"),
    (rb"\(D:[\d:+'Z-]+\)", b"(D:<TS>)"),
]


def normalise(name, data):
    for pat, rep in TS:
        data = re.sub(pat, rep, data)
    how = "bytes"
    if name.endswith(".step"):
        lines = re.sub(rb"#\d+", b"#", data).splitlines()
        data, how = b"\n".join(sorted(lines)), "canonical: STEP entity multiset, #ids stripped"
    return data, how


ARCHIVE = (".step",)   # not sent to JLC; reported in their own section, repro_archive


def compare_trees(rep, a, b):
    def files(d):
        out = []
        for root, _, fs in os.walk(d):
            out += [os.path.relpath(os.path.join(root, f), d) for f in fs]
        return sorted(x for x in out if x != "MANIFEST.txt")
    fa, fb = files(a), files(b)
    if fa != fb:
        rep.add("repro", False, "file lists differ: only in first %s, only in second %s" %
                (sorted(set(fa) - set(fb)), sorted(set(fb) - set(fa))))
    nbytes = {"repro": 0, "repro_archive": 0}
    ntot = {"repro": 0, "repro_archive": 0}
    for f in sorted(set(fa) & set(fb)):
        S = "repro_archive" if f.endswith(ARCHIVE) else "repro"
        ntot[S] += 1
        da, db = open(os.path.join(a, f), "rb").read(), open(os.path.join(b, f), "rb").read()
        if f.endswith(".zip"):
            za, zb = zipfile.ZipFile(os.path.join(a, f)), zipfile.ZipFile(os.path.join(b, f))
            if za.namelist() != zb.namelist():
                rep.add(S, False, "%s: member lists differ" % f)
                continue
            bad = [n for n in za.namelist() if normalise(n, za.read(n))[0] != normalise(n, zb.read(n))[0]]
            for n in bad:
                rep.add(S, False, "%s: member %s differs beyond timestamps" % (f, n))
            nbytes[S] += not bad
            continue
        na, how = normalise(f, da)
        nb, _ = normalise(f, db)
        if na != nb:
            nd = sum(1 for x, y in zip(na.splitlines(), nb.splitlines()) if x != y)
            rep.add(S, False, "%s differs between runs beyond timestamps (%s; ~%d lines differ)" % (f, how, nd))
        elif how != "bytes":
            rep.add(S, True, "%s: same only canonically [%s]" % (f, how))
        else:
            nbytes[S] += 1
    for S in ("repro", "repro_archive"):
        rep.add(S, True, "%d files compared, %d byte-identical apart from timestamps" % (ntot[S], nbytes[S]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("gen_dir")
    ap.add_argument("kind", choices=["fc", "esc"])
    ap.add_argument("pkg")
    ap.add_argument("--twin", help="a second package of the same inputs, for the repro check")
    ap.add_argument("--no-rerun", action="store_true", help="skip the repro check")
    ap.add_argument("--allow-opens", action="store_true",
                    help="opens are reported, not failed (they must still match pcbnew's)")
    ap.add_argument("--json")
    a = ap.parse_args()
    name = "BC46-FC" if a.kind == "fc" else "BC46-ESC"
    pkg, gen = os.path.abspath(a.pkg), os.path.abspath(a.gen_dir)
    rep = Report()
    # files
    need = ["gerber", "%s-gerber.zip" % name, "%s.d356" % name, "%s-pos.csv" % name,
            "%s.step" % name, "%s-assembly-top.pdf" % name, "%s-assembly-bottom.pdf" % name,
            "jlc/%s-CPL.csv" % name, "jlc/%s-BOM.csv" % name]
    for n in need:
        rep.add("files", os.path.exists(os.path.join(pkg, n)), "%s %s" % (n, "present" if os.path.exists(os.path.join(pkg, n)) else "MISSING"))
    if rep.status("files") == "FAIL":
        return finish(rep, a)
    gdir = os.path.join(pkg, "gerber")
    drl = [os.path.join(gdir, f) for f in sorted(os.listdir(gdir)) if f.endswith(".drl")]
    if not any("PTH" in os.path.basename(f) and "NPTH" not in os.path.basename(f) for f in drl) or \
            not any("NPTH" in os.path.basename(f) for f in drl):
        rep.add("files", False, "expected separate PTH and NPTH Excellon files, found %s" % [os.path.basename(f) for f in drl])
    for f in drl:
        head = open(f).read(400)
        if "METRIC" not in head:
            rep.add("files", False, "%s is not metric" % os.path.basename(f))
    gerbers = load_gerbers(gdir)
    for f, g in gerbers.items():
        if "FileFunction" not in g.tf:
            rep.add("files", False, "%s has no X2 FileFunction" % f)
    bm = board_model(os.path.join(gen, "BC46.kicad_pcb"))
    sch_path = os.path.join(gen, "netlist.xml")
    sch = schematic_nets(sch_path) if os.path.exists(sch_path) else {}
    if not sch:
        rep.add("gerber_netlist", False, "no schematic netlist %s" % sch_path)
    drills = [read_excellon(f) for f in drl]
    d356 = read_d356(os.path.join(pkg, "%s.d356" % name))
    check_gerber_netlist(rep, bm, gerbers, drills, d356, sch, a.allow_opens)
    rot = read_rotations(os.path.join(B46, "gen", "jlc_rotations.csv"))
    cpl_rd = csv.DictReader(open(os.path.join(pkg, "jlc", "%s-CPL.csv" % name)))
    cpl_rows = list(cpl_rd)
    bom_rd = csv.DictReader(open(os.path.join(pkg, "jlc", "%s-BOM.csv" % name)))
    bom_rows = list(bom_rd)
    if cpl_rd.fieldnames != ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]:
        rep.add("cpl", False, "CPL header %s" % cpl_rd.fieldnames)
        return finish(rep, a)
    if bom_rd.fieldnames != ["Comment", "Designator", "Footprint", "LCSC"]:
        rep.add("bom", False, "BOM header %s" % bom_rd.fieldnames)
        return finish(rep, a)
    # malformed rows (wrong column count) fail by name instead of crashing the checks below
    for sec, rows, cols in (("cpl", cpl_rows, 5), ("bom", bom_rows, 4)):
        good = []
        for i, row in enumerate(rows, start=2):
            if None in row or None in row.values() or any(v is None for v in row.values()):
                rep.add(sec, False, "%s line %d has the wrong number of columns: %s" %
                        (sec.upper(), i, [v for v in row.values() if v is not None] + row.get(None, [])))
            else:
                good.append(row)
        rows[:] = good
    check_cpl(rep, bm, gerbers, cpl_rows, rot, len(bm["cu"]))
    check_bom(rep, bm, bom_rows, cpl_rows)
    if a.twin:
        compare_trees(rep, pkg, os.path.abspath(a.twin))
    elif not a.no_rerun:
        with tempfile.TemporaryDirectory(prefix="bc46fabcheck.") as t:
            out = os.path.join(t, "pkg")
            r = subprocess.run(["bash", os.path.join(B46, "tools", "fab_package.sh"), gen, a.kind, out],
                               capture_output=True, text=True)
            if r.returncode:
                rep.add("repro", False, "re-run of fab_package.sh failed: %s" % r.stderr[-500:])
            else:
                compare_trees(rep, pkg, out)
    else:
        rep.add("repro", True, "skipped (--no-rerun)")
        rep.add("repro_archive", True, "skipped (--no-rerun)")
    return finish(rep, a)


def finish(rep, a):
    ok = all(rep.status(s) == "PASS" for s in rep.sections)
    order = ["files", "gerber_netlist", "cpl", "bom", "repro", "repro_archive"]
    for s, v in sorted(rep.sections.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99):
        print("%-15s %s" % (s, rep.status(s)))
        for m in v["info"]:
            print("    " + m)
        for m in v["fail"][:40]:
            print("  ! " + m)
        if len(v["fail"]) > 40:
            print("  ! ... %d more" % (len(v["fail"]) - 40))
    print("fab_package %s" % ("PASS" if ok else "FAIL"))
    if a.json:
        json.dump(dict(status="PASS" if ok else "FAIL",
                       sections={s: dict(status=rep.status(s), **v) for s, v in rep.sections.items()}),
                  open(a.json, "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
