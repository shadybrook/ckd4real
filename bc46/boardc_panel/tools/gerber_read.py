"""Gerber and Excellon reader, copied 24 Dec 2026 from the pair's loop/check_fab_package.py (fork session). Reads files, writes none."""
import math, re
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union
from shapely.validation import make_valid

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


