"""Build, route-prep and merge a generated board inside KiCad's Python.

    KICAD_FPLIB=<footprints dir> <kicad python> pcb_build.py place|dsn|merge OUT_DIR PROJECT

place: new 4-layer board, outline, footprints from the schematic netlist (netlist.xml), legal
       placement from the hints in netlist.json, plane fan-out vias, In1 GND / In2 VDD planes,
       net classes. dsn: fill zones and export Specctra DSN for Freerouting.
       merge: import the SES, add outer GND pours, refill and save.
"""
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

import pcbnew

MM, TO = pcbnew.FromMM, pcbnew.ToMM
mode, OUT, PROJECT = sys.argv[1], sys.argv[2], sys.argv[3]
PCB = os.path.join(OUT, PROJECT + ".kicad_pcb")
PRO = os.path.join(OUT, PROJECT + ".kicad_pro")
FPLIB = os.environ.get("KICAD_FPLIB", "")
OX, OY = 100.0, 100.0                       # board top-left in KiCad coordinates
PASSIVE = re.compile(r"^(R|C|D|Q|L|Y)\d+$")
DEFAULT = dict(track=0.15, clearance=0.15, via=0.45, drill=0.25)
POWER = dict(track=0.5, clearance=0.15, via=0.6, drill=0.3)
RAIL = dict(track=0.3, clearance=0.15, via=0.6, drill=0.3)


RAIL_FANOUT = []


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


# --------------------------------------------------------------------------- netlist
def read_netlist():
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    x = ET.parse(os.path.join(OUT, "netlist.xml"))
    pins = {}
    for net in x.findall("./nets/net"):
        for node in net.findall("node"):
            pins[(node.attrib["ref"], node.attrib["pin"])] = net.attrib["name"]
    return nl, pins


def write_project():
    pro = json.load(open(PRO)) if os.path.exists(PRO) else {}
    def cls(name, d, prio):
        return {"name": name, "priority": prio, "track_width": d["track"], "clearance": d["clearance"],
                "via_diameter": d["via"], "via_drill": d["drill"], "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "wire_width": 6,
                "bus_width": 12, "line_style": 0, "schematic_color": "rgba(0, 0, 0, 0.000)",
                "pcb_color": "rgba(0, 0, 0, 0.000)"}
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    pro.setdefault("meta", {"filename": PROJECT + ".kicad_pro", "version": 3})
    dset = pro.setdefault("board", {}).setdefault("design_settings", {})
    rules = dset.setdefault("rules", {})
    rules.update({"min_clearance": 0.15, "min_track_width": 0.1, "min_copper_edge_clearance": 0.3,
                  "min_via_diameter": 0.45, "min_through_hole_diameter": 0.25, "min_via_annular_width": 0.05})  # JLC: dia - drill >= 0.1
    dset.setdefault("rule_severities", {})["missing_courtyard"] = "error"
    pro["net_settings"] = {"classes": [cls("Default", DEFAULT, 2147483647), cls("Power", POWER, 0), cls("Rail", RAIL, 1)],
                           "meta": {"version": 4},
                           "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in nl["power_nets"]]
                           + [{"netclass": "Rail", "pattern": n} for n in nl.get("rail_nets", [])]}
    json.dump(pro, open(PRO, "w"), indent=2)


# --------------------------------------------------------------------------- geometry helpers
def courtyard_rel(fp, rot, side="F"):
    """Courtyard bbox (mm) relative to the footprint origin at rotation rot on side F or B."""
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    if (side == "B") != fp.IsFlipped():
        fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
    fp.SetOrientationDegrees(rot)
    fp.BuildCourtyardCaches()
    poly = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    bb = poly.BBox() if poly.OutlineCount() else fp.GetBoundingBox(False)
    return (TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()))


def overlaps(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def rect_point_dist(r, x, y):
    dx = max(r[0] - x, 0, x - r[2])
    dy = max(r[1] - y, 0, y - r[3])
    return math.hypot(dx, dy)


def pad_rect(pad):
    bb = pad.GetBoundingBox()
    return (TO(bb.GetLeft()) - OX, TO(bb.GetTop()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY)


# --------------------------------------------------------------------------- place
def place():
    nl, pins = read_netlist()
    W, H = nl["board"]["size"]
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.1)
    ds.m_ViasMinSize = MM(0.45)
    ds.m_MinThroughDrill = MM(0.25)
    ds.m_CopperEdgeClearance = MM(0.3)
    # outline
    corners = [(0, 0), (W, 0), (W, H), (0, H)]
    for i in range(4):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        s.SetStart(P(*corners[i]))
        s.SetEnd(P(*corners[(i + 1) % 4]))
        board.Add(s)
    nets = {}
    for name in sorted(set(pins.values())):
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    parts = {p["ref"]: p for p in nl["parts"]}
    fps = {}
    for ref, p in parts.items():
        lib, name = p["fp"].split(":")
        libdir = os.path.join(OUT, lib + ".pretty") if lib == "QFC" else os.path.join(FPLIB, lib + ".pretty")
        fp = pcbnew.FootprintLoad(libdir, name)
        if fp is None:
            raise SystemExit("footprint not found: " + p["fp"])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(p["value"])
        fp.SetPath(pcbnew.KIID_PATH("/%s/%s" % (nl["root"], p["uuid"])))
        fp.SetSheetname("/")
        fp.SetSheetfile(PROJECT + ".kicad_sch")
        if not p["bom"]:
            fp.SetExcludedFromBOM(True)
        if p["bom"]:
            for k, v in (("LCSC", p["lcsc"]), ("MPN", p["mpn"]), ("Manufacturer", p["mfr"])):
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
                fp.GetField(k).SetLayer(pcbnew.F_Fab)
        fp.Reference().SetLayer(pcbnew.F_Fab)        # dense board: refs live on the assembly drawing
        board.Add(fp)
        for pad in fp.Pads():
            net = pins.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(nets[net])
        fps[ref] = fp

    placed = {"F": {}, "B": {}}                   # side -> ref -> absolute courtyard rect (board mm)
    side_of = {}
    cache = {}

    def rel(ref, rot, side="F"):
        if (ref, rot, side) not in cache:
            cache[(ref, rot, side)] = courtyard_rel(fps[ref], rot, side)
        return cache[(ref, rot, side)]

    def put(ref, x, y, rot, side):
        fp = fps[ref]
        if (side == "B") != fp.IsFlipped():
            fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(P(x, y))
        r = rel(ref, rot, side)
        box = (x + r[0], y + r[1], x + r[2], y + r[3])
        placed[side][ref] = box
        side_of[ref] = side
        # holes and through-hole parts block both sides
        if ref.startswith("H") or any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads()):
            placed["B" if side == "F" else "F"][ref] = box

    def pin_score(ref, f, side, aref, apads):
        """Sum over the part's pads of the distance to the named anchor pad on the same net (named pads only:
        U4's EN pin is also on VBAT, but the loop that matters is VIN to PGND)."""
        fp = fps[ref]
        if (side == "B") != fp.IsFlipped():
            fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
        fp.SetOrientationDegrees(f[2])
        fp.SetPosition(P(f[0], f[1]))
        sc = 0.0
        for p in fp.Pads():
            same = [q.GetPosition() for q in fps[aref].Pads() if q.GetNetname() == p.GetNetname() and q.GetNumber() in apads]
            if same:
                sc += min(math.hypot(TO(p.GetPosition().x - q.x), TO(p.GetPosition().y - q.y)) for q in same)
        return sc

    inset = 0.25
    # 1. fixed parts: hint positions; parts hinted on an edge are snapped flush to it.
    fixed = [r for r, p in parts.items() if p["place"]]
    order = sorted(fixed, key=lambda r: (r[0] not in "HJ", r))
    for ref in order:
        x, y, rot = parts[ref]["place"]
        r = rel(ref, rot)
        if x <= 0.01:
            x = -r[0]
        elif x >= W - 0.01:
            x = W - r[2]
        if y <= 0.01:
            y = -r[1]
        elif y >= H - 0.01:
            y = H - r[3]
        found = search(ref, x, y, [rot], lambda a, b: rel(a, b, "F"), placed["F"], W, H, inset,
                       radius=3.0 if ref[0] in "UDLP" else 0.0, edge_ok=ref[0] in "JP" or ref.startswith("H"))
        if not found:
            r0 = rel(ref, rot)
            box = (x + r0[0], y + r0[1], x + r0[2], y + r0[3])
            hit = {k: [round(v, 2) for v in b] for k, b in placed["F"].items() if overlaps(box, b, 0.05)}
            raise SystemExit("cannot place fixed part %s at its hint %s: box %s hits %s"
                             % (ref, parts[ref]["place"], [round(v, 2) for v in box], hit))
        put(ref, *found, "F")
    # 2. everything else, pulled toward its anchor pad: top side within reach, else bottom side.
    near = nl["near"]
    rest = [r for r in parts if r not in side_of]
    first = nl.get("place_first", [])
    rest.sort(key=lambda r: (r not in first, first.index(r) if r in first else 0, r[0] not in "UYQ", r))
    for ref in rest:
        if ref in near and near[ref][0] in side_of:
            aref, apads = near[ref][0], near[ref][1:]          # one pad, or the midpoint of two
            pts = [[q for q in fps[aref].Pads() if q.GetNumber() == ap][0].GetPosition() for ap in apads]
            tx = sum(TO(p.x) for p in pts) / len(pts) - OX
            ty = sum(TO(p.y) for p in pts) / len(pts) - OY
        else:
            tx, ty = W / 2, H / 2
        found, side = None, None
        pinpair = ref in near and len(near[ref]) == 3 and near[ref][0] in side_of
        for side, reach in (("F", 4.0), ("B", 4.0), ("F", 14.0), ("B", 14.0)):
            if pinpair:
                # A part aimed between two pins (e.g. an input cap between VIN and PGND): try all four
                # rotations and keep the spot where each of its pads is nearest the anchor pad on its net.
                best = None
                for rot in (0, 90, 180, 270):
                    f = search(ref, tx, ty, [rot], lambda a, b, s=side: rel(a, b, s), placed[side], W, H, inset,
                               radius=reach, edge_ok=False)
                    if f:
                        sc = pin_score(ref, f, side, near[ref][0], near[ref][1:])
                        if best is None or sc < best[0]:
                            best = (sc, f)
                found = best[1] if best else None
            else:
                found = search(ref, tx, ty, [0, 90], lambda a, b, s=side: rel(a, b, s), placed[side], W, H, inset,
                               radius=reach, edge_ok=False)
            if found:
                break
        if not found:
            raise SystemExit("no legal spot for %s (target %.1f,%.1f)" % (ref, tx, ty))
        put(ref, *found, side)
    bottom = sorted(r for r, sd in side_of.items() if sd == "B" and not r.startswith("H"))
    print("bottom-side parts (%d): %s" % (len(bottom), " ".join(bottom)))
    print("placed %d footprints" % len(side_of))

    # 3. planes
    for layer, net in nl["plane_nets"].items():
        zone(board, getattr(pcbnew, layer.replace(".", "_")), nets[net], W, H, 0.3, priority=0)
    # 4. fan-out vias from plane-net pads
    RAIL_FANOUT[:] = nl.get("rail_nets", [])
    fanout(board, fps, nets, nl["plane_nets"], W, H)
    board.Save(PCB)
    write_project()
    print("saved", PCB)


def tighten_courtyard(fp, margin=0.2):
    """Bare solder pads hold no part, so their courtyard is the pad plus a small margin."""
    for g in list(fp.GraphicalItems()):
        if g.GetLayer() == pcbnew.F_CrtYd:
            fp.Remove(g)
    bb = fp.Pads()[0].GetBoundingBox()
    r = pcbnew.PCB_SHAPE(fp)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetLayer(pcbnew.F_CrtYd)
    r.SetWidth(MM(0.05))
    r.SetStart(pcbnew.VECTOR2I(bb.GetLeft() - MM(margin), bb.GetTop() - MM(margin)))
    r.SetEnd(pcbnew.VECTOR2I(bb.GetRight() + MM(margin), bb.GetBottom() + MM(margin)))
    fp.Add(r)


def search(ref, tx, ty, rots, rel, placed, W, H, inset, radius, edge_ok):
    step = 0.25
    cands = []
    n = int(radius / step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            d = math.hypot(i * step, j * step)
            if d <= radius + 1e-9:
                cands.append((d, tx + i * step, ty + j * step))
    cands.sort()
    for d, x, y in cands:
        for rot in rots:
            r = rel(ref, rot)
            box = (x + r[0], y + r[1], x + r[2], y + r[3])
            lim = -0.01 if edge_ok else inset
            if ref.startswith("H"):
                lim = -9.0                      # hole courtyards (screw head) may overhang the edge
            if box[0] < lim or box[1] < lim or box[2] > W - lim or box[3] > H - lim:
                continue
            if any(overlaps(box, b, 0.05) for b in placed.values()):
                continue
            return (round(x, 3), round(y, 3), rot)
    return None


def zone(board, layer, net, W, H, inset, priority):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.3))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)):
        o.Append(MM(OX + x), MM(OY + y))
    board.Add(z)
    return z


def fanout(board, fps, nets, plane_nets, W, H):
    """Short stub + via from every SMD pad on a plane net to its plane (In1 GND, In2 VDD)."""
    want = set(plane_nets.values()) | set(RAIL_FANOUT)
    side_pads = {"F": [], "B": []}
    for fp in fps.values():
        for pad in fp.Pads():
            for sd, ly in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
                if pad.IsOnLayer(ly):
                    side_pads[sd].append((pad.GetNetname(), pad_rect(pad)))
    both = side_pads["F"] + side_pads["B"]
    holes = [(TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY) for r, fp in fps.items() if r.startswith("H")]
    # footprint rule areas that forbid vias (e.g. the BMP581 body): a fan-out via must stay fully outside them
    no_via = []
    for fp in fps.values():
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                bb = z.GetBoundingBox()
                no_via.append((TO(bb.GetX()) - OX, TO(bb.GetY()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY))
    vias, stubs = [], []
    made = 0
    missed = []
    for ref, fp in sorted(fps.items()):
        if ref.startswith(("H", "P")):
            continue
        # Fine-pitch parts with a no-via area under them (the BMP581 LGA): a fixed stub from one pin can wall
        # in its neighbour (g09/g10: U7 pin 3's GND stub left pin 2 a 0.46 mm channel). The router connects them.
        if any(z.GetIsRuleArea() and z.GetDoNotAllowVias() for z in fp.Zones()):
            continue
        cx, cy = TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net not in want or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            sd = "F" if pad.IsOnLayer(pcbnew.F_Cu) else "B"
            other_pads = side_pads[sd]
            px, py = TO(pad.GetPosition().x) - OX, TO(pad.GetPosition().y) - OY
            pr = pad_rect(pad)
            ux, uy = px - cx, py - cy
            L = math.hypot(ux, uy) or 1.0
            dirs = [(ux / L, uy / L), (1, 0), (-1, 0), (0, 1), (0, -1)]
            width = 0.3 if net == "VDD" else 0.25
            ok = None
            for dx, dy in dirs:
                half = abs(dx) * (pr[2] - pr[0]) / 2 + abs(dy) * (pr[3] - pr[1]) / 2
                for extra in (0.45, 0.6, 0.8, 1.0, 1.3):
                    vx, vy = px + dx * (half + extra), py + dy * (half + extra)
                    if not (0.8 < vx < W - 0.8 and 0.8 < vy < H - 0.8):
                        continue
                    if any(math.hypot(vx - hx, vy - hy) < 2.4 for hx, hy in holes):
                        continue
                    if any(rect_point_dist(r, vx, vy) < 0.3 + 0.05 for r in no_via):
                        continue
                    if any(n != net and rect_point_dist(r, vx, vy) < 0.3 + 0.2 for n, r in both):
                        continue
                    if any(math.hypot(vx - ax, vy - ay) < 0.6 + 0.2 for ax, ay, _ in vias):
                        continue
                    if any(sn != net and seg_dist(vx, vy, t) < 0.3 + t[4] / 2 + 0.2 for t in stubs for sn in [t[5]]):
                        continue
                    if any(an != net and seg_dist(ax, ay, (px, py, vx, vy)) < 0.3 + width / 2 + 0.2 for ax, ay, an in vias):
                        continue
                    if not stub_clear(px, py, vx, vy, width, net, other_pads, [t for t in stubs if t[6] == sd], pr):
                        continue
                    ok = (vx, vy)
                    break
                if ok:
                    break
            if not ok:
                missed.append("%s.%s" % (ref, pad.GetNumber()))
                continue
            vx, vy = ok
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(P(vx, vy))
            v.SetWidth(MM(0.6))
            v.SetDrill(MM(0.3))
            v.SetNet(nets[net])
            board.Add(v)
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(px, py))
            t.SetEnd(P(vx, vy))
            t.SetWidth(MM(width))
            t.SetLayer(pcbnew.F_Cu if sd == "F" else pcbnew.B_Cu)
            t.SetNet(nets[net])
            board.Add(t)
            vias.append((vx, vy, net))
            stubs.append((px, py, vx, vy, width, net, sd))
            made += 1
    print("fan-out vias: %d, pads left to the router: %d %s" % (made, len(missed), missed[:12]))


def seg_dist(x, y, t):
    x1, y1, x2, y2 = t[:4]
    L2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
    k = 0 if L2 == 0 else max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L2))
    return math.hypot(x - (x1 + k * (x2 - x1)), y - (y1 + k * (y2 - y1)))


def stub_clear(x1, y1, x2, y2, w, net, other_pads, stubs, own):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.1))
    pts = [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1)]
    for name, r in other_pads:
        if name == net:
            continue
        if any(rect_point_dist(r, x, y) < w / 2 + 0.15 for x, y in pts):
            return False
    for sx1, sy1, sx2, sy2, sw, sn, _ in stubs:
        if sn == net:
            continue
        m = max(2, int(math.hypot(sx2 - sx1, sy2 - sy1) / 0.1))
        for k in range(m + 1):
            qx, qy = sx1 + (sx2 - sx1) * k / m, sy1 + (sy2 - sy1) * k / m
            if any(math.hypot(qx - x, qy - y) < (w + sw) / 2 + 0.15 for x, y in pts):
                return False
    return True


# --------------------------------------------------------------------------- dsn / merge
def dsn():
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    path = os.path.join(OUT, "board.dsn")
    if not pcbnew.ExportSpecctraDSN(board, path):
        raise SystemExit("DSN export failed")
    s = open(path).read()
    found = []
    for cname in ("Power", "Rail"):
        m = re.search(r"\(class %s[\s\S]*?\(circuit" % cname, s)
        if m and "use_layer" not in s[m.end():m.end() + 40]:
            s = s[:m.end()] + "\n        (use_layer F.Cu B.Cu)" + s[m.end():]
            found.append(cname)
    # The plane layers (In1 GND) stay solid: no class may route on them. Freerouting otherwise used In1 for
    # ~150 signal segments (review of a2bae3d), cutting the return path under the gyro, crystal and USB.
    planes = set(json.load(open(os.path.join(OUT, "netlist.json")))["plane_nets"])
    allowed = " ".join(l for l in re.findall(r"\(layer ([A-Za-z0-9.]+)\s*\(type signal\)", s) if l not in planes)
    m = re.search(r"\(class kicad_default[\s\S]*?\(circuit", s)
    if m and "use_layer" not in s[m.end():m.end() + 40]:
        s = s[:m.end()] + "\n        (use_layer %s)" % allowed + s[m.end():]
        found.append("kicad_default: " + allowed)
    # Freerouting ignores KiCad's copper-to-edge clearance: add keepout strips along the outline.
    m = re.search(r"\(boundary\s*\(path pcb 0\s+([-\d.\s]+)\)", s)
    xs = [float(v) for v in m.group(1).split()[0::2]]
    ys = [float(v) for v in m.group(1).split()[1::2]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = 350.0                                   # um
    strips = [(x0, y0, x1, y0 + k), (x0, y1 - k, x1, y1), (x0, y0, x0 + k, y1), (x1 - k, y0, x1, y1)]
    layers = re.findall(r"\(layer ([A-Za-z0-9.]+)\s*\(type signal\)", s)
    ko = "".join('    (keepout "edge" (rect %s %.0f %.0f %.0f %.0f))\n' % ((ly,) + r) for ly in layers for r in strips)
    i = s.index("    (via ")
    s = s[:i] + ko + s[i:]
    open(path, "w").write(s)
    print("wrote", path, "| outer-only classes:", found, "| planes:", len(re.findall(r"\(plane ", s)))


def merge():
    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ImportSpecctraSES(board, os.path.join(OUT, "board.ses")):
        raise SystemExit("SES import failed")
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    W, H = nl["board"]["size"]
    # Freerouting may neck a segment below its class width. Keep neck-downs that still meet the floor
    # (0.3 mm for power/rail nets, the requirement; 0.1 mm for signals, JLC 0.09 + margin); restore the rest.
    want_w = {n: 0.3 for n in nl["power_nets"] + nl.get("rail_nets", [])}
    fixed = []
    padpos = {}
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            padpos.setdefault(pd.GetNetname(), []).append(pd.GetPosition())

    def near_pad(pt, net):                      # requirement: neck-down allowed within 1.0 mm of a pad
        return any(math.hypot(TO(pt.x - q.x), TO(pt.y - q.y)) < 1.0 for q in padpos.get(net, []))

    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            floor = want_w.get(t.GetNetname(), 0.1)
            neck_ok = (floor >= 0.3 and t.GetWidth() >= MM(0.1) and TO(t.GetLength()) < 1.0
                       and near_pad(t.GetStart(), t.GetNetname()) and near_pad(t.GetEnd(), t.GetNetname()))
            if t.GetWidth() < MM(floor) - 1 and not neck_ok:
                fixed.append("%s %.3f" % (t.GetNetname(), TO(t.GetWidth())))
                t.SetWidth(MM(max(floor, DEFAULT["track"]) if floor < 0.3 else floor))
    print("restored class width on %d narrowed segments: %s" % (len(fixed), fixed))
    have = {(z.GetLayer(), z.GetNetname()) for z in board.Zones()}
    for lname, net in nl.get("pours_after", {}).items():
        layer = getattr(pcbnew, lname.replace(".", "_"))
        if (layer, net) not in have:
            z = zone(board, layer, board.FindNet(net), W, H, 0.3, priority=1)
            if lname in ("F.Cu", "B.Cu"):
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    print("merged, poured and saved", PCB)


def silk():
    """Pad labels, a forward arrow and the board name on the silkscreen. Each label sits beside its pad on the
    board's inner side, at the first offset that clears all copper pads (+0.2 mm) and other parts' courtyards;
    the title and arrow go into free space found on a 0.25 mm grid (top side first, then bottom)."""
    board = pcbnew.LoadBoard(PCB)
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    spec = json.load(open(os.path.join(OUT, "silk.json")))
    W, H = nl["board"]["size"]
    old = [d for d in board.GetDrawings() if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]
    for d in old:                                          # idempotent: drop earlier generated silk
        board.Delete(d)
    board.BuildListOfNets()
    rel = lambda bb: ((bb.GetX()) / 1e6 - OX, bb.GetY() / 1e6 - OY, bb.GetRight() / 1e6 - OX, bb.GetBottom() / 1e6 - OY)
    pads = {"F": [], "B": []}
    yards = {"F": [], "B": []}
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            for sd, ly in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
                if pd.IsOnLayer(ly):
                    pads[sd].append(pad_rect(pd))
        sd = "B" if fp.IsFlipped() else "F"
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if sd == "B" else pcbnew.F_CrtYd)
        if cy.OutlineCount():
            yards[sd].append((fp.GetReference(), rel(cy.BBox())))
    holes = [(x, y) for x, y in nl["board"].get("holes", [])]

    def free(box, sd, own=None, need_yard=True):
        if box[0] < 0.5 or box[1] < 0.5 or box[2] > W - 0.5 or box[3] > H - 0.5:
            return False
        if any(overlaps(box, p, 0.2) for p in pads[sd]):
            return False
        if any(rect_point_dist(box, hx, hy) < 3.3 for hx, hy in holes):
            return False
        return not need_yard or not any(r != own and overlaps(box, y, 0.05) for r, y in yards[sd])

    def text(s, x, y, size, angle, sd):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetLayer(pcbnew.B_SilkS if sd == "B" else pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(0.15))
        t.SetTextAngleDegrees(angle)
        t.SetMirrored(sd == "B")
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetPosition(P(x, y))
        return t

    placed, hidden, placed_b, on_back = [], [], [], []
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    for ref, label in spec["labels"].items():
        fp = fps[ref]
        px, py = TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY
        half = TO(max(fp.GetBoundingBox(False).GetWidth(), fp.GetBoundingBox(False).GetHeight())) / 2
        if px > W - 3: d, ang = (-1, 0), 0
        elif px < 3: d, ang = (1, 0), 0
        elif py > H - 3: d, ang = (0, -1), 90
        elif py < 3: d, ang = (0, 1), 90
        else: d, ang = (0, 1), 0
        best = None
        lw, lh = len(label) * 0.8 * 0.85 + 0.15, 0.8 + 0.15
        best_b = None
        # bottom side, behind the pad (mirrored): straight behind first, then further inward, then as
        # vertical text (a crowded edge row: P7-P9 sit behind the buck's input capacitor on the back)
        for bang in (ang, 90 - ang):
            bw2, bh2 = ((lw, lh) if bang == 0 else (lh, lw))
            for off in [0.0] + [0.25 * k for k in range(1, 15)]:
                cx, cy = px + d[0] * off, py + d[1] * off
                box = (cx - bw2 / 2, cy - bh2 / 2, cx + bw2 / 2, cy + bh2 / 2)
                if free(box, "B") and not any(overlaps(box, b, 0.05) for b in placed_b):
                    best_b = (cx, cy, box, bang)
                    break
            if best_b:
                break
        for need_yard in (True, False):
            if not need_yard and best_b:
                break
            for off in [half + 0.35 + 0.25 * k for k in range(12)]:
                lw, lh = len(label) * 0.8 * 0.85 + 0.15, 0.8 + 0.15     # stroke-font extent, not line box
                w2, h2 = ((lw, lh) if ang == 0 else (lh, lw))
                w2, h2 = w2 / 2, h2 / 2
                cx = px + d[0] * (off + (w2 if d[0] else 0))
                cy = py + d[1] * (off + (h2 if d[1] else 0))
                box = (cx - w2, cy - h2, cx + w2, cy + h2)
                if free(box, "F", ref, need_yard) and not any(overlaps(box, b, 0.05) for b in placed):
                    best = (cx, cy, box)
                    break
            if best:
                if not need_yard:
                    hidden.append(ref)
                break
        if not best and best_b:
            board.Add(text(label, best_b[0], best_b[1], 0.8, best_b[3], "B"))
            placed_b.append(best_b[2])
            on_back.append(ref)
            continue
        if not best:
            hidden.append(ref + "(none)")
            continue
        if ref in hidden:                                    # F only by sitting under a part: prefer the back
            if best_b:
                hidden.remove(ref)
                board.Add(text(label, best_b[0], best_b[1], 0.8, best_b[3], "B"))
                placed_b.append(best_b[2])
                on_back.append(ref)
                continue
        board.Add(text(label, best[0], best[1], 0.8, ang, "F"))
        placed.append(best[2])

    def find_area(w, h, sd):
        for k in range(0, int(min(W, H) / 0.25)):          # scan rows outward from the top-centre
            for y in sorted({0.75 + 0.25 * k}):
                for x in sorted([0.5 + 0.25 * i for i in range(int((W - w - 1) / 0.25))], key=lambda v: abs(v + w / 2 - W / 2)):
                    box = (x, y, x + w, y + h)
                    if free(box, sd) and not any(overlaps(box, b, 0.1) for b in (placed if sd == "F" else placed_b)):
                        return box
        return None

    tw, th = len(spec["title"]) * 0.9 * 0.85 + 0.15, 0.9 + 0.15
    aw, ah = 1.6, 1.6
    where = None
    for sd in ("F", "B"):
        box = find_area(max(tw, aw) + 0.2, th + ah + 0.6, sd)
        if box:
            where = (sd, box)
            break
    if where:
        sd, (x0, y0, x1, y1) = where
        cx = (x0 + x1) / 2
        tri = pcbnew.PCB_SHAPE(board)
        tri.SetShape(pcbnew.SHAPE_T_POLY)
        tri.SetLayer(pcbnew.B_SilkS if sd == "B" else pcbnew.F_SilkS)
        tri.SetPolyPoints([P(cx, y0 + 0.1), P(cx - aw / 2, y0 + ah), P(cx + aw / 2, y0 + ah)])
        tri.SetFilled(True)
        tri.SetWidth(MM(0.15))
        board.Add(tri)
        board.Add(text(spec["title"], cx, y0 + ah + 0.3 + th / 2, 0.9, 0, sd))
        placed.append((x0, y0, x1, y1))
    board.Save(PCB)
    print("silk: %d pad labels on top, on the back behind their pad: %s; under a part or missing: %s; title+arrow: %s"
          % (len(placed) - (1 if where else 0), on_back or "none", hidden or "none", ("%s side at %.1f,%.1f" % (where[0], where[1][0], where[1][1])) if where else "NO SPACE"))


# --------------------------------------------------------------------------- own router (route_grid.py)
LAYERS = (("F.Cu", "F_Cu"), ("In1.Cu", "In1_Cu"), ("In2.Cu", "In2_Cu"), ("B.Cu", "B_Cu"))


def _outline(poly):
    out = []
    for k in range(poly.OutlineCount()):
        ch = poly.Outline(k)
        out.append([(round(TO(ch.CPoint(i).x) - OX, 4), round(TO(ch.CPoint(i).y) - OY, 4)) for i in range(ch.PointCount())])
    return out


def extract():
    """Dump the placed board for route_grid.py: pad copper per layer, fixed tracks/vias, rule areas."""
    board = pcbnew.LoadBoard(PCB)
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    pads = []
    for fp in board.GetFootprints():
        fx, fy = TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY
        for pd in fp.Pads():
            rec = {"ref": fp.GetReference(), "num": pd.GetNumber(), "net": pd.GetNetname(),
                   "x": round(TO(pd.GetPosition().x) - OX, 4), "y": round(TO(pd.GetPosition().y) - OY, 4),
                   "drill": round(TO(min(pd.GetDrillSize().x, pd.GetDrillSize().y)) / 2, 4) if pd.HasHole() else 0,
                   "npth": pd.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH, "layers": {}}
            rel = pd.GetFPRelativePosition()                 # what run_checks' power-width gate uses
            rec["gate_xy"] = (round(fx + TO(rel.x), 4), round(fy + TO(rel.y), 4))
            for lname, attr in LAYERS:
                ly = getattr(pcbnew, attr)
                if pd.IsOnLayer(ly) and pd.FlashLayer(ly) and not rec["npth"]:
                    poly = pcbnew.SHAPE_POLY_SET()
                    pd.TransformShapeToPolygon(poly, ly, 0, MM(0.002), pcbnew.ERROR_OUTSIDE)
                    rec["layers"][lname] = _outline(poly)
            pads.append(rec)
    tracks, vias = [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.append({"net": t.GetNetname(), "x": round(TO(t.GetPosition().x) - OX, 4), "y": round(TO(t.GetPosition().y) - OY, 4),
                         "d": TO(t.GetWidth(pcbnew.F_Cu)), "drill": TO(t.GetDrillValue())})
        else:
            tracks.append({"net": t.GetNetname(), "layer": board.GetLayerName(t.GetLayer()), "w": TO(t.GetWidth()),
                           "x1": round(TO(t.GetStart().x) - OX, 4), "y1": round(TO(t.GetStart().y) - OY, 4),
                           "x2": round(TO(t.GetEnd().x) - OX, 4), "y2": round(TO(t.GetEnd().y) - OY, 4)})
    areas = []
    zones = list(board.Zones())
    owner = {}
    for fp in board.GetFootprints():
        for z in fp.Zones():
            zones.append(z)
            owner[id(z)] = fp.GetReference()
    for z in zones:
        if z.GetIsRuleArea():
            areas.append({"ref": owner.get(id(z), ""), "layers": [board.GetLayerName(l) for l in z.GetLayerSet().Seq() if pcbnew.IsCopperLayer(l)],
                          "no_tracks": z.GetDoNotAllowTracks(), "no_vias": z.GetDoNotAllowVias(),
                          "poly": _outline(z.Outline())})
    json.dump({"board": nl["board"], "power_nets": nl["power_nets"], "rail_nets": nl.get("rail_nets", []),
               "plane_nets": nl["plane_nets"], "pads": pads, "tracks": tracks, "vias": vias, "areas": areas},
              open(os.path.join(OUT, "route_in.json"), "w"))
    print("extracted %d pads, %d fixed tracks, %d fixed vias, %d rule areas" % (len(pads), len(tracks), len(vias), len(areas)))


def apply_routes():
    """Add route_grid.py's tracks and vias to the placed board, pour the outer GND layers, fill and save."""
    board = pcbnew.LoadBoard(PCB)
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    r = json.load(open(os.path.join(OUT, "route_out.json")))
    W, H = nl["board"]["size"]
    gone = set(r.get("replace_nets", []))               # repair mode: drop these nets' old copper first
    for t in [t for t in board.GetTracks() if t.GetNetname() in gone]:
        board.Delete(t)
    for t in r["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(P(t["x1"], t["y1"]))
        tr.SetEnd(P(t["x2"], t["y2"]))
        tr.SetWidth(MM(t["w"]))
        tr.SetLayer(getattr(pcbnew, t["layer"].replace(".", "_")))
        tr.SetNet(board.FindNet(t["net"]))
        board.Add(tr)
    for v in r["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(P(v["x"], v["y"]))
        via.SetWidth(MM(v["d"]))
        via.SetDrill(MM(v["drill"]))
        via.SetNet(board.FindNet(v["net"]))
        board.Add(via)
    have = {(z.GetLayer(), z.GetNetname()) for z in board.Zones()}
    for lname, net in nl.get("pours_after", {}).items():
        layer = getattr(pcbnew, lname.replace(".", "_"))
        if (layer, net) not in have:
            z = zone(board, layer, board.FindNet(net), W, H, 0.3, priority=1)
            if lname in ("F.Cu", "B.Cu"):
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    print("applied %d tracks, %d vias; poured and saved %s" % (len(r["tracks"]), len(r["vias"]), PCB))


{"place": place, "dsn": dsn, "merge": merge, "silk": silk, "extract": extract, "apply": apply_routes}[mode]()
