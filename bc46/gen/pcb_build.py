"""Build, route-prep and merge a generated board inside KiCad's Python.

    KICAD_FPLIB=<footprints dir> <kicad python> pcb_build.py place|dsn|merge OUT_DIR PROJECT

place: new 4-layer board, outline, footprints from the schematic netlist (netlist.xml), legal
       placement from the hints in netlist.json, plane fan-out vias, In1 GND / In2 VDD planes,
       net classes. dsn: fill zones and export Specctra DSN for Freerouting.
       merge: import the SES, add outer GND pours, refill and save.
"""
import collections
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
FIXED_RADIUS = 3.0          # a hinted part may move this far to a legal spot
VIA_GROW = 100             # um, 0.45 / 0.25 via; the build uses sig_grow() (hole rule from the signal via size)
EDGE_PAD = 0.15             # pad courtyard is pad + 0.2 mm; + 0.15 gives 0.35 mm copper to edge (rule 0.3)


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


# Inner-layer track and clearance, mm (2 oz inner: JLC 0.15 / 0.15). KiCad 10 ignores a .kicad_dru value without
# units (14 Dec 2026: "(min 0.15)" was never enforced; DRC on the routed board then found 110 clearance and 199
# track_width errors), so the DRU writes "mm", and the DSN carries the same rule to Freerouting per inner layer.
INNER_RULE = 0.15


def sig_via():
    """Signal / rail via (dia, drill) in mm from netlist.json (BC46 'signal_via'); 0.45 / 0.25 if unset."""
    sv = json.load(open(os.path.join(OUT, "netlist.json"))).get("signal_via")
    return (float(sv[0]), float(sv[1])) if sv else (0.45, 0.25)


def sig_grow():
    """um the signal via is drawn larger for Freerouting: copper radius >= hole radius + 0.25 hole rule - 0.10
    copper clearance (0.45 / 0.25: 100 um; 0.35 / 0.20: 150 um)."""
    d, h = sig_via()
    return max(0, int(round((h + 0.30 - d) * 1000)))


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
    orl = nl.get("outer_rules")
    DEFAULT.update(via=sig_via()[0], drill=sig_via()[1])
    if orl:                                         # thin outer rules; the inner 2 oz minimum goes in the .kicad_dru
        DEFAULT.update(track=orl["track"], clearance=orl["clearance"])
        if orl.get("rail_as_signal"):               # BC46 section 14: rails are 0.1 A nets, signal rules
            RAIL.update(track=orl["track"], clearance=orl["clearance"], via=DEFAULT["via"], drill=DEFAULT["drill"])
        open(os.path.join(OUT, PROJECT + ".kicad_dru"), "w").write(
            "(version 1)\n"
            "# 2 oz inner copper: JLC multilayer minimum 0.15 / 0.15 mm (study/STAGE5.md section 9)\n"
            "(rule inner_2oz_clearance (layer inner) (condition \"A.Type != 'Zone' && B.Type != 'Zone'\")\n"
            "  (constraint clearance (min %.2fmm)))\n"
            "(rule inner_2oz_track (layer inner) (condition \"A.Type == 'Track'\")\n"
            "  (constraint track_width (min %.2fmm)))\n" % (INNER_RULE, INNER_RULE))
    rules.update({"min_clearance": orl["clearance"] if orl else 0.15, "min_track_width": 0.1, "min_copper_edge_clearance": 0.3,
                  "min_via_diameter": min(0.45, sig_via()[0]), "min_through_hole_diameter": min(0.25, sig_via()[1]), "min_via_annular_width": 0.05})  # JLC: dia - drill >= 0.1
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
    board.SetCopperLayerCount(nl.get("copper_layers", 4))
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
        libdir = os.path.join(OUT, lib + ".pretty") if lib == "BC46" else os.path.join(FPLIB, lib + ".pretty")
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

    def is_pth(ref):
        return ref.startswith("H") or any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fps[ref].Pads())

    def room(ref, side):
        """Boxes a part must avoid: its own side, plus the other side for a part with through-holes."""
        if not is_pth(ref):
            return placed[side]
        both = dict(placed["B" if side == "F" else "F"])
        both.update(placed[side])
        return both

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
        # holes block both sides fully; other through-hole parts block the other side only around their
        # plated pads (a QFN's thermal vias block its exposed pad area, not the whole courtyard)
        if ref.startswith("H"):
            placed["B" if side == "F" else "F"][ref] = box
        elif any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads()):
            far = pcbnew.B_Cu if side == "F" else pcbnew.F_Cu     # plated holes, and any pad copper on the far side
            rs = [pad_rect(p) for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or p.IsOnLayer(far)]
            placed["B" if side == "F" else "F"][ref] = (min(r[0] for r in rs) - 0.35, min(r[1] for r in rs) - 0.35,
                                                       max(r[2] for r in rs) + 0.35, max(r[3] for r in rs) + 0.35)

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
    order = sorted(fixed, key=lambda r: (not (r[0] in "HJ" or is_pth(r)), r))   # parts that block both sides first
    for ref in order:
        hint = parts[ref]["place"]
        x, y, rot = hint[:3]
        fside = hint[3] if len(hint) > 3 else "F"
        r = rel(ref, rot, fside)
        e = EDGE_PAD if ref.startswith("P") else 0.0     # bare pads: copper stays 0.3 mm off the edge
        if x <= 0.01:
            x = -r[0] + e
        elif x >= W - 0.01:
            x = W - r[2] - e
        if y <= 0.01:
            y = -r[1] + e
        elif y >= H - 0.01:
            y = H - r[3] - e
        found = search(ref, x, y, [rot], lambda a, b, s=fside: rel(a, b, s), room(ref, fside), W, H, inset,
                       radius=FIXED_RADIUS if ref[0] in "UDLPQ" else (0.6 if hint[4:5] == ("nudge",) else 0.0), edge_ok=ref[0] in "JP" or ref.startswith("H"))
        if not found:
            r0 = rel(ref, rot, fside)
            box = (x + r0[0], y + r0[1], x + r0[2], y + r0[3])
            hit = {k: [round(v, 2) for v in b] for k, b in room(ref, fside).items() if overlaps(box, b, 0.05)}
            raise SystemExit("cannot place fixed part %s at its hint %s: box %s hits %s"
                             % (ref, parts[ref]["place"], [round(v, 2) for v in box], hit))
        put(ref, *found, fside)
    # 1b. power-copper keepouts (study/STAGE5.md): no auto-placed part may sit on a reserved via field or phase
    # strip. They act like holes ('H' refs: never moved, never evicted).
    for k, (sd, x0, y0, x1, y1) in enumerate(nl.get("power_keepout", [])):
        placed[sd]["H_KO%d" % k] = (x0, y0, x1, y1)
    # 1c. QFN escape rings (STAGE5 section 17): around the pin rows of each listed fine-pitch part, a strip as wide
    # as its staggered escape vias need is kept free of auto-placed parts on both sides (the vias go through).
    ESC_RING = 1.25
    for ref in fixed:
        if fps[ref].GetValue() not in (nl.get("qfn_escape") or []):
            continue
        rs = [pad_rect(q) for q in fps[ref].Pads() if not (pad_rect(q)[2] - pad_rect(q)[0] > 1.5
                                                          and pad_rect(q)[3] - pad_rect(q)[1] > 1.5)]
        x0, y0 = min(r[0] for r in rs), min(r[1] for r in rs)
        x1, y1 = max(r[2] for r in rs), max(r[3] for r in rs)
        g = ESC_RING
        for j, s in enumerate(((x0 - g, y0 - g, x1 + g, y0), (x0 - g, y1, x1 + g, y1 + g),
                               (x0 - g, y0, x0, y1), (x1, y0, x1 + g, y1))):
            for sd in ("F", "B"):
                placed[sd]["H_ESC_%s_%d" % (ref, j)] = s
    # 2. everything else, pulled toward its anchor pad: top side within reach, else bottom side.
    near = nl["near"]
    rest = [r for r in parts if r not in side_of]
    first = nl.get("place_first", [])
    def _area(r):
        b = rel(r, 0, "F")
        return (b[2] - b[0]) * (b[3] - b[1])
    # Largest first (bin-packing order): small 0201s fill the gaps last.
    rest.sort(key=lambda r: (r not in first, first.index(r) if r in first else 0, -round(_area(r), 2), r))
    far = []
    same_side = set(nl.get("same_side", []))
    anchors = sorted({v[0] for v in near.values()})
    regions = {}
    stats = {"in_region": 0, "spilled": 0}
    spilled = []

    def build_regions():
        """Cluster regions, grown with quotas. Every free 0.5 mm cell (not under a placed part) goes to the
        nearest anchor IC that still needs room; an IC's quota is 1.8 x the courtyard area of the parts pulled
        toward it. Cells under the IC on the other side count 0.5 mm further. Cells nobody needs stay open."""
        import heapq
        demand = {}
        for r, v in near.items():
            if r in side_of:
                continue
            b = rel(r, 0, "F")
            demand[v[0]] = demand.get(v[0], 0.0) + (b[2] - b[0]) * (b[3] - b[1])
        n, m = int(W / 0.5), int(H / 0.5)
        free = {}
        for sd in "FB":
            boxes = list(placed[sd].values())
            free[sd] = [[not any(b[0] - 0.05 < (i + 0.5) * 0.5 < b[2] + 0.05 and b[1] - 0.05 < (j + 0.5) * 0.5 < b[3] + 0.05
                                 for b in boxes) and inset < (i + 0.5) * 0.5 < W - inset and inset < (j + 0.5) * 0.5 < H - inset
                         for i in range(n)] for j in range(m)]
        heap = []
        for a in anchors:
            if a not in side_of or demand.get(a, 0) <= 0:
                continue
            box = placed[side_of[a]][a]
            for sd in "FB":
                pen = 0.0 if sd == side_of[a] else 0.5
                for j in range(max(0, int((box[1] - 12) / 0.5)), min(m, int((box[3] + 12) / 0.5) + 1)):
                    for i in range(max(0, int((box[0] - 12) / 0.5)), min(n, int((box[2] + 12) / 0.5) + 1)):
                        if free[sd][j][i]:
                            d = rect_point_dist(box, (i + 0.5) * 0.5, (j + 0.5) * 0.5) + pen
                            if d <= 12:
                                heap.append((d, a, sd, i, j))
        heapq.heapify(heap)
        quota = {a: int(1.8 * demand[a] / 0.25) + 1 for a in demand}
        got = {a: 0 for a in demand}
        for sd in "FB":
            regions[sd] = [[None] * n for _ in range(m)]
        while heap:
            d, a, sd, i, j = heapq.heappop(heap)
            if regions[sd][j][i] is None and got[a] < quota[a]:
                regions[sd][j][i] = a
                got[a] += 1
        short = sorted(((round(got[a] / quota[a], 2), a) for a in demand))
        print("cluster regions: %d ICs; short of quota: %s" % (len(demand), [s for s in short if s[0] < 1.0][:10]))

    def in_region(aref, sd):
        g = regions[sd]
        def ok(x, y):
            i, j = int(x / 0.5), int(y / 0.5)
            return 0 <= j < len(g) and 0 <= i < len(g[0]) and g[j][i] == aref
        return ok

    def target(ref):
        if ref in near and near[ref][0] in side_of:
            aref, apads = near[ref][0], near[ref][1:]          # one pad, or the midpoint of two
            pts = []
            for ap in apads:
                if ap.startswith("@"):
                    on = [q for q in fps[aref].Pads() if q.GetNetname() == ap[1:]]
                    if not on:
                        raise SystemExit("anchor %s has no pad on %s (for %s)" % (aref, ap[1:], ref))
                    pts.append(on[0].GetPosition())
                else:
                    pts.append([q for q in fps[aref].Pads() if q.GetNumber() == ap][0].GetPosition())
            return (sum(TO(p.x) for p in pts) / len(pts) - OX, sum(TO(p.y) for p in pts) / len(pts) - OY)
        return (W / 2, H / 2)

    for ref in rest:
        if not regions and ref not in anchors and all(a in side_of for a in anchors if a in parts):
            build_regions()
        tx, ty = target(ref)
        found, side = None, None
        pinpair = ref in near and len(near[ref]) == 3 and near[ref][0] in side_of
        home = side_of.get(near[ref][0], "F") if ref in near else "F"
        other = "B" if home == "F" else "F"
        # Same side as the anchor first, then directly under or over it (vias), widening step by step.
        aref = near[ref][0] if ref in near else None
        if ref in same_side:      # RF path, crystal, ESC gate drive: stay on the IC's side if at all possible
            plan = ((home, 3.0), (home, 6.0), (home, 10.0), (other, 3.0), (other, 6.0), (home, 20.0),
                    (other, 20.0), (home, 45.0), (other, 45.0))
        else:
            plan = ((home, 3.0), (other, 3.0), (home, 6.0), (other, 6.0), (home, 10.0), (other, 10.0),
                    (home, 20.0), (other, 20.0), (home, 45.0), (other, 45.0))
        if regions and aref in side_of:      # inside the IC's own cluster region first, nearest spot first
            plan = tuple((sd, rc, in_region(aref, sd)) for sd, rc in plan if rc <= 10.0) + tuple((sd, rc, None) for sd, rc in plan)
        else:
            plan = tuple((sd, rc, None) for sd, rc in plan)
        for side, reach, okf in plan:
            if pinpair:
                # A part aimed between two pins (e.g. an input cap between VIN and PGND): try all four
                # rotations and keep the spot where each of its pads is nearest the anchor pad on its net.
                best = None
                for rot in (0, 90, 180, 270):
                    f = search(ref, tx, ty, [rot], lambda a, b, s=side: rel(a, b, s), room(ref, side), W, H, inset,
                               radius=reach, edge_ok=False, ok=okf)
                    if f:
                        sc = pin_score(ref, f, side, near[ref][0], near[ref][1:])
                        if best is None or sc < best[0]:
                            best = (sc, f)
                found = best[1] if best else None
            else:
                found = search(ref, tx, ty, [0, 90], lambda a, b, s=side: rel(a, b, s), room(ref, side), W, H, inset,
                               radius=reach, edge_ok=False, ok=okf)
            if found:
                break
        if not found:
            board.Save(PCB.replace(".kicad_pcb", "_failed.kicad_pcb"))
            big = sorted(((b[2] - b[0]) * (b[3] - b[1]), r, [round(v, 1) for v in b]) for sd in "FB" for r, b in placed[sd].items())[-6:]
            raise SystemExit("no legal spot for %s (target %.1f,%.1f); placed F %d B %d; rel F %s B %s; largest boxes %s"
                             % (ref, tx, ty, len(placed["F"]), len(placed["B"]), rel(ref, 0, "F"), rel(ref, 0, "B"), big))
        put(ref, *found, side)
        if regions and aref in side_of:
            stats["in_region" if okf else "spilled"] += 1
            if not okf:
                spilled.append(ref)
        far.append((round(math.hypot(found[0] - tx, found[1] - ty), 2), ref, side, near.get(ref, ["-"])[0]))
    # 3. eviction pass: a part that must sit next to its IC but does not takes a spot near its anchor that is
    #    blocked only by parts with no placement rule (pull-ups, dividers); those are re-placed elsewhere.
    limit = nl.get("local_limit", {})
    fixed_set = set(fixed)
    movable = lambda r: (r not in limit and r not in fixed_set and r not in anchors and not is_pth(r)
                         and not r.startswith("H"))
    pos = {}

    def where(ref):
        f = fps[ref]
        return TO(f.GetPosition().x) - OX, TO(f.GetPosition().y) - OY

    def unput(ref):
        sd = side_of.pop(ref)
        placed[sd].pop(ref, None)
        if is_pth(ref):
            placed["B" if sd == "F" else "F"].pop(ref, None)
        return sd

    def bad(ref):
        lim, same = limit[ref]
        tx, ty = target(ref)
        x, y = where(ref)
        aref = near[ref][0]
        return math.hypot(x - tx, y - ty) > lim or (same and side_of[ref] != side_of[aref])

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "loop"))
    import check_placement_local as gate_local
    cnt = {"fixed": 0, "evicted": 0}

    gctx = gate_local.Ctx(board)

    def evict_one(ref):
        """Move ref to the nearest spot where gate placement_local passes for it, evicting only parts with no
        placement rule; cheapest eviction first. False if no such spot within 8 mm of its anchor pad."""
        lim, same = limit[ref]
        tx, ty = target(ref)
        aref = near[ref][0]
        sides = [side_of[aref]] if same else [side_of[aref], "B" if side_of[aref] == "F" else "F"]
        old = (where(ref), int(round(fps[ref].GetOrientationDegrees())) % 360, side_of[ref])
        unput(ref)
        step, reach = 0.25, max(lim, 8.0)
        nst = int(reach / step)
        offs = sorted((math.hypot(i * step, j * step), i * step, j * step)
                      for i in range(-nst, nst + 1) for j in range(-nst, nst + 1) if math.hypot(i * step, j * step) <= reach)
        spots = []
        for sd in sides:
            rm = room(ref, sd)
            for d, dx, dy in offs:
                x, y = tx + dx, ty + dy
                for rot in (0, 90):
                    r = rel(ref, rot, sd)
                    box = (x + r[0], y + r[1], x + r[2], y + r[3])
                    if box[0] < inset or box[1] < inset or box[2] > W - inset or box[3] > H - inset:
                        continue
                    hits = [k for k, b in rm.items() if overlaps(box, b, 0.05)]
                    if not all(movable(k) for k in hits):
                        continue
                    area = sum((rm[k][2] - rm[k][0]) * (rm[k][3] - rm[k][1]) for k in hits)
                    spots.append(((round(area, 1), round(d, 2)), (round(x, 3), round(y, 3), rot), sd, hits))
        spots.sort(key=lambda s: s[0])
        found = None
        for sc, f, sd, hits in spots[:600]:
            put(ref, *f, sd)                 # tentative: the gate looks only at pads, not overlaps
            ok = not gctx.check(ref)[1]
            unput(ref)
            if ok:
                found = (f, sd, hits)
                break
        if not found:
            put(ref, old[0][0], old[0][1], old[1], old[2])
            return False
        (f, sd, hits) = found
        saved = {k: (where(k), int(round(fps[k].GetOrientationDegrees())) % 360, side_of[k]) for k in hits}
        for k in hits:
            unput(k)
        put(ref, *f, sd)
        moved, ok_all = [], True
        for k in hits:                      # re-place the evicted part as near its own anchor as room allows
            kx, ky = target(k)
            ksd = side_of.get(near[k][0], "F") if k in near else "F"
            got = None
            for s2, reach in ((ksd, 6.0), ("B" if ksd == "F" else "F", 6.0), (ksd, 45.0), ("B" if ksd == "F" else "F", 45.0)):
                g = search(k, kx, ky, [0, 90], lambda a, b, s=s2: rel(a, b, s), room(k, s2), W, H, inset,
                           radius=reach, edge_ok=False)
                if g:
                    got = (g, s2)
                    break
            if not got:
                ok_all = False
                break
            put(k, *got[0], got[1])
            moved.append(k)
        if not ok_all:                      # no room for an evicted part: undo this move entirely
            for k in moved:
                unput(k)
            unput(ref)
            for k, (xy, rot, s3) in saved.items():
                put(k, xy[0], xy[1], rot, s3)
            put(ref, old[0][0], old[0][1], old[1], old[2])
            return False
        cnt["fixed"] += 1
        cnt["evicted"] += len(moved)
        return True

    todo, stuck = [], []
    for rnd in range(4):
        gfail = [r for r in gate_local.failing_refs(board) if r in limit and r in near and near[r][0] in side_of]
        print("eviction round %d: gate placement_local fails %d placer-movable parts" % (rnd + 1, len(gfail)))
        if not gfail or (rnd and set(gfail) >= set(todo)):
            break
        todo = sorted(gfail, key=lambda r: limit[r][0])
        stuck = [r for r in todo if not evict_one(r)]
    print("eviction pass: %d moves next to their IC (%d other parts moved away); still out (%d): %s"
          % (cnt["fixed"], cnt["evicted"], len(stuck), " ".join(stuck)))
    far = [(round(math.hypot(where(r)[0] - target(r)[0], where(r)[1] - target(r)[1]), 2), r, side_of[r],
            near.get(r, ["-"])[0]) for r in rest]
    far.sort(reverse=True)
    json.dump({"anchor_distance_mm": far}, open(os.path.join(OUT, "placement_report.json"), "w"), indent=0)
    print("anchor distance: median %.2f mm, worst %s" % (far[len(far) // 2][0], far[:8]))
    print("cluster placement: %d parts inside their IC's region, %d spilled: %s" % (stats["in_region"], stats["spilled"], " ".join(spilled[:30])))
    bottom = sorted(r for r, sd in side_of.items() if sd == "B" and not r.startswith("H"))
    print("bottom-side parts (%d): %s" % (len(bottom), " ".join(bottom)))
    print("placed %d footprints" % len(side_of))

    # 3. planes
    for layer, net in nl["plane_nets"].items():
        zone(board, getattr(pcbnew, layer.replace(".", "_")), nets[net], W, H, 0.3, priority=0)
    # 3b. power copper: pours and via fields (study/STAGE5.md)
    power_copper(board, fps, nets, nl, W, H)
    rail_pours(board, fps, nets, nl, W, H)
    # 4. fan-out vias from plane-net pads
    RAIL_FANOUT[:] = nl.get("rail_nets", []) + ((nl.get("rail_pours") or {}).get("nets", []))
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


def search(ref, tx, ty, rots, rel, placed, W, H, inset, radius, edge_ok, ok=None):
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
        if ok is not None and not ok(x, y):
            continue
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



def zone_rects(board, layer, net, rects, priority):
    """A pour over the union of rects (board mm), solid pad connection (power copper)."""
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    ps = pcbnew.SHAPE_POLY_SET()
    for x0, y0, x1, y1 in rects:
        r = pcbnew.SHAPE_POLY_SET()
        r.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            r.Append(MM(OX + x), MM(OY + y))
        ps.BooleanAdd(r)
    o = z.Outline()
    ch = ps.Outline(0)
    o.NewOutline()
    for i in range(ch.PointCount()):
        o.Append(ch.CPoint(i).x, ch.CPoint(i).y)
    board.Add(z)
    return z


def rail_pours(board, fps, nets, nl, W, H):
    """Rail islands on one inner layer (netlist.json rail_pours): per rail, pads within `link` mm of each other form
    a group; each group of 2+ pads gets a rectangular pour `grow` mm beyond it. Smaller pours get higher priority."""
    spec = nl.get("rail_pours")
    if not spec:
        return
    layer = getattr(pcbnew, spec["layer"].replace(".", "_"))
    groups = []
    for net in spec["nets"]:
        pts = [(TO(p.GetPosition().x) - OX, TO(p.GetPosition().y) - OY) for f in fps.values() for p in f.Pads() if p.GetNetname() == net]
        cl = []
        for q in pts:
            hit = [c for c in cl if any(math.hypot(q[0] - r[0], q[1] - r[1]) < spec["link"] for r in c)]
            m = [q]
            for c in hit:
                m += c
                cl.remove(c)
            cl.append(m)
        for c in cl:
            if len(c) < 2:
                continue
            g = spec["grow"]
            r = (max(0.4, min(x for x, y in c) - g), max(0.4, min(y for x, y in c) - g),
                 min(W - 0.4, max(x for x, y in c) + g), min(H - 0.4, max(y for x, y in c) + g))
            groups.append(((r[2] - r[0]) * (r[3] - r[1]), net, r))
    groups.sort()
    for k, (area, net, r) in enumerate(groups):
        zone_rects(board, layer, nets[net], [r], 40 - k)
    print("rail pours on %s: %d islands (%s)" % (spec["layer"], len(groups),
          ", ".join("%s %.0f mm2" % (n, a) for a, n, r in groups)))


def power_copper(board, fps, nets, nl, W, H):
    """Power pours and via fields from netlist.json (study/STAGE5.md). A field gets as many vias as fit: each
    clears every other net's pad (any copper layer) and via by 0.15 mm copper-to-copper and 0.25 mm from its hole
    (board hole clearance), holes by 0.25 mm hole-to-hole, the mounting-hole keepout, no-via rule areas and the edge; same-net vias sit 0.6 mm apart."""
    for layer, net, rects, prio in nl.get("power_zones", []):
        zone_rects(board, getattr(pcbnew, layer.replace(".", "_")), nets[net], rects, prio)
    pads = []
    for fp in fps.values():
        for pd in fp.Pads():
            hole = None
            if pd.HasHole():
                hole = (TO(pd.GetPosition().x) - OX, TO(pd.GetPosition().y) - OY, TO(min(pd.GetDrillSize().x, pd.GetDrillSize().y)) / 2)
            pads.append((pd.GetNetname(), pad_rect(pd), hole, pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD))
    holes = nl["board"].get("holes", [])
    HOLE_KO = nl["board"]["hole_keepout_r"]
    no_via = []
    for fp in fps.values():
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                bb = z.GetBoundingBox()
                no_via.append((TO(bb.GetX()) - OX, TO(bb.GetY()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY))
    vias = [(TO(v.GetPosition().x) - OX, TO(v.GetPosition().y) - OY, v.GetNetname(), TO(v.GetWidth(pcbnew.F_Cu)), TO(v.GetDrillValue()))
            for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    report = {}
    for net, x0, y0, x1, y1, drill, dia in nl.get("via_fields", []):
        made = 0
        g = 0.05
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cand = [(x0 + i * g, y0 + j * g) for j in range(int(round((y1 - y0) / g)) + 1) for i in range(int(round((x1 - x0) / g)) + 1)]
        if x1 - x0 < 1.0 and y1 - y0 < 1.0:
            cand.sort(key=lambda c: math.hypot(c[0] - cx, c[1] - cy))      # a single via: the centre first
        for x, y in cand:
            if not (0.3 + dia / 2 <= x <= W - 0.3 - dia / 2 and 0.3 + dia / 2 <= y <= H - 0.3 - dia / 2):
                continue
            if any(math.hypot(x - hx, y - hy) < HOLE_KO for hx, hy in holes):
                continue
            if any(rect_point_dist(r, x, y) < dia / 2 for r in no_via):
                continue
            bad = False
            for n, r, hole, smd in pads:
                if hole and math.hypot(x - hole[0], y - hole[1]) < drill / 2 + hole[2] + 0.25:
                    bad = True
                    break
                if n != net and rect_point_dist(r, x, y) < max(dia / 2 + 0.15, drill / 2 + 0.25):   # copper / hole clearance
                    bad = True
                    break
            if bad:
                continue
            if any(math.hypot(x - vx, y - vy) < ((0.6 if vn == net else max((dia + vd) / 2 + 0.15, drill / 2 + 0.25 + vd / 2, vdr / 2 + 0.25 + dia / 2))) or
                   math.hypot(x - vx, y - vy) < (drill + vdr) / 2 + 0.25 for vx, vy, vn, vd, vdr in vias):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(P(x, y))
            v.SetWidth(MM(dia))
            v.SetDrill(MM(drill))
            v.SetNet(nets[net])
            board.Add(v)
            vias.append((x, y, net, dia, drill))
            made += 1
        report.setdefault(net, []).append(made)
    short = {n: c for n, c in report.items() if min(c) == 0}
    print("power copper: %d pours, %d field vias; fields with no via: %s"
          % (len(nl.get("power_zones", [])), sum(sum(c) for c in report.values()), short or "none"))
    json.dump(report, open(os.path.join(OUT, "via_fields.json"), "w"), indent=0)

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
    # IC pins (parts with 16+ pads): a through via within ESCAPE_R of another net's IC pin, on either side, plugs
    # that pin's only way out (BC46: a GND via 0.86 mm off the G473's VDD pin 35 left 3V3 unroutable)
    ESCAPE_R = 0.8
    ic_pins = [(pad.GetNetname(), pad_rect(pad)) for fp in fps.values() if len(fp.Pads()) >= 16 for pad in fp.Pads()
               if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    holes = [(TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY) for r, fp in fps.items() if r.startswith("H")]
    HOLE_KO = json.load(open(os.path.join(OUT, "netlist.json")))["board"]["hole_keepout_r"]
    # footprint rule areas that forbid vias (e.g. the BMP581 body): a fan-out via must stay fully outside them
    no_via = []
    for fp in fps.values():
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                bb = z.GetBoundingBox()
                no_via.append((TO(bb.GetX()) - OX, TO(bb.GetY()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY))
    pth_holes = [(TO(q.GetPosition().x) - OX, TO(q.GetPosition().y) - OY, TO(q.GetDrillSize().x) / 2)
                 for f in fps.values() for q in f.Pads() if q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    vias = [(TO(v.GetPosition().x) - OX, TO(v.GetPosition().y) - OY, v.GetNetname())
            for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    stubs = []
    made = 0
    missed = []
    # QFN escapes first (BC46, STAGE5 section 17), before any other fan-out via can take their spots: every signal pin of the listed fine-pitch parts (the ESC MCUs, 0.5 mm
    # pitch) gets a stub straight out of its row to its own via, staggered by pin (near row 0.3 mm past the pad
    # end, far row 0.85 mm) so the vias clear each other and a far stub passes between two near vias. The router
    # then reaches each pin from any layer instead of fighting over the few cells beside the row. Pours fill
    # around these vias like any other net's.
    escape_vals = set(json.load(open(os.path.join(OUT, "netlist.json"))).get("qfn_escape") or [])
    (EV, ED), EW, EC = sig_via(), 0.15, 0.15
    allv = [(TO(v.GetPosition().x) - OX, TO(v.GetPosition().y) - OY, v.GetNetname(), TO(v.GetWidth(pcbnew.F_Cu)))
            for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    esc, esc_missed = 0, []
    # Escape list (BC46 Generation 2, 14 Dec 2026): single pads named "REF.PAD" in netlist.json "escape_pads" get the
    # same stub-and-via escape, e.g. the pads tools/escape_audit.py found stranded after a routing run.
    pad_list = set(json.load(open(os.path.join(OUT, "netlist.json"))).get("escape_pads") or [])
    for ref, fp in sorted(fps.items()):
        whole = fp.GetValue() in escape_vals
        if not whole and not any(e.split(".")[0] == ref for e in pad_list):
            continue
        cx, cy = TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY
        npads = len(fp.Pads())
        for pad in fp.Pads():
            net = pad.GetNetname()
            if not whole and "%s.%s" % (ref, pad.GetNumber()) not in pad_list:
                continue
            if not net or net.startswith("unconnected-") or net in want or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            pr = pad_rect(pad)
            pw, ph = pr[2] - pr[0], pr[3] - pr[1]
            if pw > 1.5 and ph > 1.5:
                continue                                   # exposed pad
            px, py = TO(pad.GetPosition().x) - OX, TO(pad.GetPosition().y) - OY
            if npads <= 3:                                  # two-pin part: away from the part centre, then sideways
                ux, uy = px - cx, py - cy
                if abs(ux) >= abs(uy):
                    first = ((1 if ux >= 0 else -1), 0, pw / 2)
                    side = [(0, 1, ph / 2), (0, -1, ph / 2)]
                else:
                    first = (0, (1 if uy >= 0 else -1), ph / 2)
                    side = [(1, 0, pw / 2), (-1, 0, pw / 2)]
                tries = [(d, e) for d in [first] + side for e in (0.3, 0.45, 0.6, 0.85, 1.1)]
            else:
                if pw > ph:
                    dx, dy, along, half = (1 if px > cx else -1), 0, py, pw / 2
                else:
                    dx, dy, along, half = 0, (1 if py > cy else -1), px, ph / 2
                near_first = int(round(along / 0.5)) % 2 == 0
                tries = [((dx, dy, half), e) for e in ((0.3, 0.85, 1.4, 1.95) if near_first else (0.85, 0.3, 1.4, 1.95))]
            sd = "F" if pad.IsOnLayer(pcbnew.F_Cu) else "B"
            ok = None
            for (dx, dy, half), extra in tries:
                vx, vy = px + dx * (half + extra), py + dy * (half + extra)
                if not (0.8 < vx < W - 0.8 and 0.8 < vy < H - 0.8):
                    continue
                if any(math.hypot(vx - hx, vy - hy) < HOLE_KO for hx, hy in holes):
                    continue
                if any(rect_point_dist(r, vx, vy) < EV / 2 + 0.05 for r in no_via):
                    continue
                if any(math.hypot(vx - hx, vy - hy) < ED / 2 + hr + 0.25 for hx, hy, hr in pth_holes):
                    continue
                if any(n != net and rect_point_dist(r, vx, vy) < EV / 2 + EC for n, r in both):
                    continue
                if any(an != net and math.hypot(vx - ax, vy - ay) < max((EV + ad) / 2 + EC, ad / 2 + ED / 2 + 0.3)
                       for ax, ay, an, ad in allv):
                    continue                        # copper 0.15, and hole to copper 0.25 (+0.05) either way
                if any(n != net and rect_point_dist(r, vx, vy) < ED / 2 + 0.3 for n, r in both):
                    continue
                if any(an == net and math.hypot(vx - ax, vy - ay) < ED + 0.25 for ax, ay, an, ad in allv):
                    continue
                if any(t[5] != net and seg_dist(vx, vy, t) < EV / 2 + t[4] / 2 + EC for t in stubs):
                    continue
                if any(an != net and seg_dist(ax, ay, (px, py, vx, vy)) < ad / 2 + EW / 2 + EC for ax, ay, an, ad in allv):
                    continue
                if not stub_clear(px, py, vx, vy, EW, net, side_pads[sd], [t for t in stubs if t[6] == sd], pr):
                    continue
                ok = (vx, vy)
                break
            if not ok:
                esc_missed.append("%s.%s" % (ref, pad.GetNumber()))
                continue
            vx, vy = ok
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(P(vx, vy))
            v.SetWidth(MM(EV))
            v.SetDrill(MM(ED))
            v.SetNet(nets[net])
            board.Add(v)
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(px, py))
            t.SetEnd(P(vx, vy))
            t.SetWidth(MM(EW))
            t.SetLayer(pcbnew.F_Cu if sd == "F" else pcbnew.B_Cu)
            t.SetNet(nets[net])
            board.Add(t)
            allv.append((vx, vy, net, EV))
            vias.append((vx, vy, net))                      # the plane / rail fan-out below steers clear of it
            stubs.append((px, py, vx, vy, EW, net, sd))
            esc += 1
    # Via in pad first (BC46, study/STAGE5.md section 12): a 0.45 / 0.25 mm via at the pad centre where it clears
    # every other net's pad by the hole clearance (0.25 mm from the hole) and copper rule, holes by 0.25 mm
    # hole-to-hole, other vias, no-via areas, mounting holes and the edge. Needs epoxy-filled and capped vias (VIPPO),
    # already on the fab order for the FET power vias. A dense board leaves no room beside the pad.
    vip = 0
    VD, VR = sig_via()
    for ref, fp in sorted(fps.items()):
        if ref.startswith(("H", "P")) or any(z.GetIsRuleArea() and z.GetDoNotAllowVias() for z in fp.Zones()):
            continue
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net not in want or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if any(n == net and rect_point_dist(pad_rect(pad), ax, ay) < 1e-6 for ax, ay, n in vias):
                continue
            vx, vy = TO(pad.GetPosition().x) - OX, TO(pad.GetPosition().y) - OY
            if not (0.3 + VD / 2 + 0.05 < vx < W - 0.3 - VD / 2 - 0.05 and 0.3 + VD / 2 + 0.05 < vy < H - 0.3 - VD / 2 - 0.05):
                continue
            if any(math.hypot(vx - hx, vy - hy) < HOLE_KO for hx, hy in holes):
                continue
            if any(rect_point_dist(r, vx, vy) < VD / 2 + 0.05 for r in no_via):
                continue
            if any(math.hypot(vx - hx, vy - hy) < VR / 2 + hr + 0.25 for hx, hy, hr in pth_holes):
                continue
            if any(n != net and rect_point_dist(r, vx, vy) < max(VD / 2 + 0.15, VR / 2 + 0.25) for n, r in both):
                continue
            if any(n != net and rect_point_dist(r, vx, vy) < ESCAPE_R for n, r in ic_pins):
                continue
            if any(math.hypot(vx - ax, vy - ay) < (VR + 0.25 if an == net else 0.6 + 0.05) for ax, ay, an in vias):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(P(vx, vy))
            v.SetWidth(MM(VD))
            v.SetDrill(MM(VR))
            v.SetNet(nets[net])
            board.Add(v)
            vias.append((vx, vy, net))
            vip += 1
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
            if any(n == net and rect_point_dist(pad_rect(pad), ax, ay) < 1e-6 for ax, ay, n in vias):
                continue                    # already has a via in the pad (power via field)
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
                    if any(math.hypot(vx - hx, vy - hy) < HOLE_KO for hx, hy in holes):
                        continue
                    if any(rect_point_dist(r, vx, vy) < 0.3 + 0.05 for r in no_via):
                        continue
                    if any(math.hypot(vx - hx, vy - hy) < 0.15 + hr + 0.35 for hx, hy, hr in pth_holes):
                        continue      # hole-to-hole (any net): via drill 0.3 + plated hole + 0.35 web
                    if any(n != net and rect_point_dist(r, vx, vy) < ESCAPE_R for n, r in ic_pins):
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
    print("fan-out: %d vias in pad, %d stub vias; pads left to the router: %d %s" % (vip, made, len(missed), missed[:12]))
    print("QFN escapes: %d pins; no legal spot: %d %s" % (esc, len(esc_missed), esc_missed))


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
    # The plane layers (In1 GND, and In4 VBAT on 6 layers) stay solid: no class may route on them. Freerouting
    # otherwise used In1 for ~150 signal segments (review of a2bae3d), cutting the return path under the gyro.
    planes = set(json.load(open(os.path.join(OUT, "netlist.json")))["plane_nets"])
    sig = [l for l in re.findall(r"\(layer ([A-Za-z0-9.]+)\s*\(type signal\)", s) if l not in planes]
    allowed = " ".join(sig)
    inner = [l for l in sig if l not in ("F.Cu", "B.Cu")]
    # Power and Rail: outer layers only on 4 layers (Board C, 1 oz inner). On 6 layers with 2 oz inner copper
    # (BC46, study/STAGE5.md) they may use the inner signal layers too: Rail at its 0.3 mm (IPC-2221 inner,
    # 2 oz, 20 C: 1.1 A; rails carry <= 0.5 A), Power at 1.0 mm inside (2.7 A; V5 worst case 2.5 A).
    for cname, inner_w in (("Power", 1000), ("Rail", None)):
        m = re.search(r"\(class %s[\s\S]*?\(circuit" % cname, s)
        if m and "use_layer" not in s[m.end():m.end() + 40]:
            lay = allowed if len(sig) > 3 else "F.Cu B.Cu"
            s = s[:m.end()] + "\n        (use_layer %s)" % lay + s[m.end():]
            found.append("%s: %s" % (cname, lay))
            if inner_w and len(sig) > 3:
                m2 = re.search(r"\(class %s[\s\S]*?\(rule[\s\S]*?\)\s*\)" % cname, s)
                lr = "".join("\n      (layer_rule %s (rule (width %d)))" % (l, inner_w) for l in inner)
                s = s[:m2.end()] + lr + s[m2.end():]
    m = re.search(r"\(class kicad_default[\s\S]*?\(circuit", s)
    if m and "use_layer" not in s[m.end():m.end() + 40]:
        s = s[:m.end()] + "\n        (use_layer %s)" % allowed + s[m.end():]
        found.append("kicad_default: " + allowed)
    # Inner rule for the signal and rail classes (KiCad's .kicad_dru inner rule, which the DSN export leaves out).
    ir = round(INNER_RULE * 1000)
    for cname in ("kicad_default", "Rail"):
        m2 = re.search(r"\(class %s [^(]*[\s\S]*?\(rule[\s\S]*?\)\s*\)" % cname, s)
        if m2 and inner:
            lr = "".join("\n      (layer_rule %s (rule (width %d) (clearance %d)))" % (l, ir, ir) for l in inner)
            s = s[:m2.end()] + lr + s[m2.end():]
            found.append("%s inner %d um" % (cname, ir))
    # Freerouting ignores KiCad's copper-to-edge clearance: add keepout strips along the outline.
    m = re.search(r"\(boundary\s*\(path pcb 0\s+([-\d.\s]+)\)", s)
    xs = [float(v) for v in m.group(1).split()[0::2]]
    ys = [float(v) for v in m.group(1).split()[1::2]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = 300.0                                   # um: KiCad's copper-to-edge rule (min_copper_edge_clearance 0.3)
    strips = [(x0, y0, x1, y0 + k), (x0, y1 - k, x1, y1), (x0, y0, x0 + k, y1), (x1 - k, y0, x1, y1)]
    layers = re.findall(r"\(layer ([A-Za-z0-9.]+)\s*\(type signal\)", s)
    ko = "".join('    (keepout "edge" (rect %s %.0f %.0f %.0f %.0f))\n' % ((ly,) + r) for ly in layers for r in strips)
    i = s.index("    (via ")
    s = s[:i] + ko + s[i:]
    # Freerouting keeps copper clearance only; KiCad also wants 0.25 mm from a drilled hole to other copper. A
    # 0.45 / 0.25 via at 0.10 copper clearance leaves 0.20 (199 hole_clearance errors, STAGE5 section 18). Route
    # with every via 0.10 mm larger (copper r + 0.05 covers the hole rule), and merge() shrinks them back.
    # Only the signal via (0.45 / 0.25: router's, escapes, via-in-pad) grows. The 0.45 / 0.30 power via fields sit
    # 0.6 mm apart and grown they clash with each other (run 2: 1034 fixed-item violations, 237 unrouted); the 0.6 /
    # 0.30 power via at the Power class's 0.15 clearance already keeps 0.30 to its hole.
    sd_, sh_ = sig_via()
    s = re.sub(r'(\(padstack "Via\[0-5\]_%d:%d_um"[\s\S]*?\(attach off\))' % (round(sd_ * 1000), round(sh_ * 1000)),
               lambda m: re.sub(r"\(circle (\S+) (\d+)\)", lambda c: "(circle %s %d)" % (c.group(1), int(c.group(2)) + sig_grow()),
                                m.group(1)), s)
    # The builder's copper (fan-out stubs and vias, QFN escapes, power via fields) is fixed: export it protected so
    # Freerouting routes around it instead of ripping it up or moving it (STAGE5 section 18).
    w = s.index("(wiring")
    s = s[:w] + s[w:].replace("(type route)", "(type protect)")
    open(path, "w").write(s)
    print("wrote", path, "| outer-only classes:", found, "| planes:", len(re.findall(r"\(plane ", s)))


def merge():
    board = pcbnew.LoadBoard(PCB)
    # KiCad's SES import gives every via on a net with its own netclass via size that size, builder vias included:
    # fc2-fc5's fan-out via in U5 pad 6 (V5, 0.35 / 0.20 on the placed board, DRC clean) came back 0.50 / 0.30 and
    # broke clearance to U5 pad 7 (16 Dec 2026, study/SPLIT.md). The session keeps the builder's padstack, so a via
    # at a builder via's exact spot and net gets the builder's size back.
    built = {(v.GetPosition().x, v.GetPosition().y, v.GetNetname()): (v.GetWidth(pcbnew.F_Cu), v.GetDrillValue())
             for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
    if not pcbnew.ImportSpecctraSES(board, os.path.join(OUT, "board.ses")):
        raise SystemExit("SES import failed")
    resized = collections.Counter()
    near = collections.defaultdict(list)       # the session rounds positions (0.1 um): match within 2 um
    for (x, y, net), size in built.items():
        near[(net, round(x / 2000), round(y / 2000))].append((x, y, size))
    for v in board.GetTracks():
        if v.GetClass() != "PCB_VIA":
            continue
        x, y, net = v.GetPosition().x, v.GetPosition().y, v.GetNetname()
        hit = [s for i in (-1, 0, 1) for j in (-1, 0, 1) for bx, by, s in near.get((net, round(x / 2000) + i,
               round(y / 2000) + j), []) if abs(bx - x) <= 2000 and abs(by - y) <= 2000]
        if hit and (v.GetWidth(pcbnew.F_Cu), v.GetDrillValue()) != hit[0]:
            resized[net] += 1
            v.SetWidth(hit[0][0])
            v.SetDrill(hit[0][1])
    print("builder vias given their size back after the SES import: %d %s" % (sum(resized.values()), dict(resized)))
    nl = json.load(open(os.path.join(OUT, "netlist.json")))
    W, H = nl["board"]["size"]
    # Freerouting may neck a segment below its class width. Keep neck-downs that still meet the floor
    # (0.3 mm for power/rail nets, the requirement; 0.1 mm for signals, JLC 0.09 + margin); restore the rest.
    # With rails routed as signals (outer_rules rail_as_signal, STAGE5 section 14) only the power nets keep 0.3.
    rail_sig = (nl.get("outer_rules") or {}).get("rail_as_signal")
    want_w = {n: 0.3 for n in nl["power_nets"] + ([] if rail_sig else nl.get("rail_nets", []))}
    fixed = []
    padpos = {}
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            padpos.setdefault(pd.GetNetname(), []).append(pd.GetPosition())

    def near_pad(pt, net):                      # requirement: neck-down allowed within 1.0 mm of a pad
        return any(math.hypot(TO(pt.x - q.x), TO(pt.y - q.y)) < 1.0 for q in padpos.get(net, []))

    # Locked copper is pre-routing copper (tools/esc_template.py's power stages): not Freerouting's, so not a
    # neck-down to undo. The template routes the phase links at signal width on purpose (gen/route_grid.py: the
    # motor current runs in the phase pours); widening them to 0.3 mm here broke clearance to the gate-drive and
    # VBAT vias beside them: all 27 DRC violations on esc2 (20 Dec 2026, study/SPLIT.md), 22 on esc1.
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK" and not t.IsLocked():
            floor = want_w.get(t.GetNetname(), 0.1)
            neck_ok = (floor >= 0.3 and t.GetWidth() >= MM(0.1) and TO(t.GetLength()) < 1.0
                       and near_pad(t.GetStart(), t.GetNetname()) and near_pad(t.GetEnd(), t.GetNetname()))
            if t.GetWidth() < MM(floor) - 1 and not neck_ok:
                fixed.append("%s %.3f" % (t.GetNetname(), TO(t.GetWidth())))
                t.SetWidth(MM(max(floor, DEFAULT["track"]) if floor < 0.3 else floor))
    print("restored class width on %d narrowed segments: %s" % (len(fixed), fixed))
    shrunk = 0                                  # vias were routed VIA_GROW um larger (dsn): back to their size
    for v in board.GetTracks():
        if v.GetClass() == "PCB_VIA" and round(TO(v.GetWidth(pcbnew.F_Cu)) * 1000) == round(sig_via()[0] * 1000) + sig_grow() \
                and round(TO(v.GetDrillValue()) * 1000) == round(sig_via()[1] * 1000):
            v.SetWidth(v.GetWidth(pcbnew.F_Cu) - MM(sig_grow() / 1000.0))
            shrunk += 1
    print("vias shrunk back to size: %d" % shrunk)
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
LAYERS = (("F.Cu", "F_Cu"), ("In1.Cu", "In1_Cu"), ("In2.Cu", "In2_Cu"), ("In3.Cu", "In3_Cu"), ("In4.Cu", "In4_Cu"), ("B.Cu", "B_Cu"))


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
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())      # filled here: LoadBoard has read the project's rules
    board.Save(PCB)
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
    # power pours (not the planes): fixed copper of their net, filled outline per layer
    pours = []
    planes = {(l, n) for l, n in nl["plane_nets"].items()}
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        for ly in z.GetLayerSet().Seq():
            lname = board.GetLayerName(ly)
            if (lname, z.GetNetname()) in planes or not z.HasFilledPolysForLayer(ly):
                continue
            fp_ = z.GetFilledPolysList(ly)
            if fp_.OutlineCount():
                pours.append({"net": z.GetNetname(), "layer": lname, "poly": _outline(fp_)})
    soft = (nl.get("rail_pours") or {})
    json.dump({"board": nl["board"], "power_nets": nl["power_nets"], "rail_nets": nl.get("rail_nets", []), "pours": pours,
               "soft_pours": {"layer": soft.get("layer"), "nets": soft.get("nets", [])},
               "plane_nets": nl["plane_nets"], "copper_layers": nl.get("copper_layers", 4), "outer_rules": nl.get("outer_rules"), "signal_via": list(sig_via()), "pads": pads, "tracks": tracks, "vias": vias, "areas": areas},
              open(os.path.join(OUT, "route_in.json"), "w"))
    print("extracted %d pads, %d fixed tracks, %d fixed vias, %d rule areas, %d pours" % (len(pads), len(tracks), len(vias), len(areas), len(pours)))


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
